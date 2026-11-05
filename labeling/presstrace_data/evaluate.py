"""Step 4: turn labels into evaluation files and score baselines against them.

  python -m presstrace_data.evaluate qrels     -> data/qrels.txt (TREC format)
  python -m presstrace_data.evaluate linking   -> BM25 article->release linking: Recall@k, MAP, MRR, nDCG@10
  (optional 2nd arg: labeler, e.g. openai-decisions:gpt-6-luna; default = all labels)
  python -m presstrace_data.evaluate passages  -> passage scores vs copied/paraphrased/original labels: AP, nDCG

This module also exports the full pair scores used by the interface. The ranking
and passage functions share the preprocessing code in `preprocess.py`, and the
evaluation metrics are kept separate from the output format.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import average_precision_score, ndcg_score

from .common import ARTICLES, DATA, PAIR_LABELS, PASSAGE_LABELS, RELEASES, read_jsonl, ROOT
from .preprocess import build_corpus, paragraphs, tokenize

QRELS = DATA / "qrels.txt"
RELEVANT = 2          # grade >= 2 counts as "derived from" for binary metrics
PASSAGE_GAIN = {"copied": 2, "paraphrased": 1, "original": 0}

# ---------- qrels ----------
LABELER = None  # set from argv: only use labels from this labeler (e.g. typesafe-jev:jev-latest)


def load_labels(path):
    return [l for l in read_jsonl(path) if LABELER is None or l["labeler"] == LABELER]


def load_qrels(continuous=False):
    """{article: {release: label}}. continuous=True gives the model's 0-3 score
    (probability-weighted over grades) instead of the rounded grade."""
    q = defaultdict(dict)
    for l in load_labels(PAIR_LABELS):
        if l["relevance"] is not None:
            q[l["article_id"]][l["release_id"]] = l["relevance_score"] if continuous else l["relevance"]
    return q


def write_qrels():
    q = load_qrels()
    with open(QRELS, "w") as f:
        for a, rels in q.items():
            for r, g in rels.items():
                f.write(f"{a} 0 {r} {g}\n")
    print(f"{sum(map(len, q.values()))} judgments for {len(q)} articles -> {QRELS}")


# ---------- linking ----------
def score_releases(article_text, release_texts, k1=1.5, b=0.75):
    """BM25 source ranking built from the shared preprocessing corpus."""
    corpus = build_corpus(range(len(release_texts)), release_texts, stem=True,
                          ngram_range=(1, 2))
    query = corpus.vectorize(article_text)
    if corpus.n_docs == 0:
        return np.zeros(0)

    term_counts = corpus.matrix
    lengths = corpus.doc_lengths
    avg_length = corpus.avg_doc_length or 1.0
    df = corpus.doc_freq
    idf = np.log1p((corpus.n_docs - df + 0.5) / (df + 0.5))
    tf = term_counts.toarray().astype(float)
    norm = k1 * (1 - b + b * lengths[:, None] / avg_length)
    bm25_tf = tf * (k1 + 1) / (tf + norm)
    query_counts = query.toarray().ravel()
    query_terms = np.flatnonzero(query_counts)
    return bm25_tf[:, query_terms].dot(idf[query_terms] * query_counts[query_terms])


def eval_linking(ks=(1, 3, 5, 10)):
    rels = read_jsonl(RELEASES)
    arts = {a["id"]: a for a in read_jsonl(ARTICLES)}
    qrels = load_qrels()
    soft = load_qrels(continuous=True)
    rel_ids = [r["id"] for r in rels]
    rel_texts = [r["title"] + "\n" + r["text"] for r in rels]
    recall, ap, rr, ndcg, ndcg_soft = defaultdict(list), [], [], [], []
    judged_bm25, judged_label, judged10 = [], [], []
    for aid, judged in qrels.items():
        gold = {r for r, g in judged.items() if g >= RELEVANT}
        if not gold or aid not in arts:
            continue  # article not derived from any release we hold
        s = score_releases(arts[aid]["title"] + "\n" + arts[aid]["text"], rel_texts)
        order = [rel_ids[i] for i in np.argsort(-s)]
        judged10.append(np.mean([r in soft[aid] for r in order[:10]]))
        for k in ks:
            recall[k].append(len(gold & set(order[:k])) / len(gold))
        y = np.array([1 if r in gold else 0 for r in rel_ids])
        ap.append(average_precision_score(y, s))
        rr.append(1 / (min(order.index(r) for r in gold) + 1))
        grades = np.array([[judged.get(r, 0) for r in rel_ids]])
        ndcg.append(ndcg_score(grades, s[None, :], k=10))
        # continuous gains: the model's 0-3 confidence-weighted score, no bucketing
        gains = np.array([[soft[aid].get(r, 0.0) for r in rel_ids]])
        ndcg_soft.append(ndcg_score(gains, s[None, :], k=10))
        for r, g in soft[aid].items():
            judged_bm25.append(s[rel_ids.index(r)]); judged_label.append(g)
    n = len(ap)
    print(f"linking over {n} articles, {len(rel_ids)} candidate releases")
    print(f"  judged@10 {np.mean(judged10):.3f}  (share of top-10 with a label; if low, run label_unjudged)")
    print("  binary (grade >= 2 relevant):")
    for k in ks:
        print(f"    Recall@{k:<3} {np.mean(recall[k]):.3f}")
    print(f"    MAP        {np.mean(ap):.3f}\n    MRR        {np.mean(rr):.3f}")
    print(f"  graded (0/1/2/3 buckets):        nDCG@10 {np.mean(ndcg):.3f}")
    print(f"  continuous (0-3 model score):    nDCG@10 {np.mean(ndcg_soft):.3f}")
    if len(set(judged_label)) > 1:
        print(f"  Spearman BM25 score vs label score over {len(judged_label)} judged pairs: "
              f"{spearmanr(judged_bm25, judged_label).statistic:.3f}")


# ---------- passages ----------
def passage_similarities(article_paras, release_paras):
    """Return a TF-IDF cosine matrix: article paragraphs by release paragraphs."""
    if not article_paras or not release_paras:
        return np.zeros((len(article_paras), len(release_paras)))

    texts = list(article_paras) + list(release_paras)
    corpus = build_corpus(range(len(texts)), texts, stem=True, ngram_range=(1, 2))
    counts = corpus.matrix.toarray().astype(float)

    df = corpus.doc_freq
    idf = np.log((corpus.n_docs + 1) / (df + 1)) + 1.0
    weighted = counts * idf

    norms = np.linalg.norm(weighted, axis=1)
    norms[norms == 0] = 1.0
    weighted /= norms[:, None]

    article_vectors = weighted[:len(article_paras)]
    release_vectors = weighted[len(article_paras):]
    return article_vectors.dot(release_vectors.T)


def score_passages(article_paras, release_paras):
    """Score each article paragraph by its closest release paragraph."""
    similarities = passage_similarities(article_paras, release_paras)
    if similarities.shape[1] == 0:
        return np.zeros(len(article_paras))
    return similarities.max(axis=1)


def _token_overlap(left, right):
    left_terms = set(tokenize(left, stem=True, ngram_range=(1, 1)))
    right_terms = set(tokenize(right, stem=True, ngram_range=(1, 1)))
    return sorted(left_terms & right_terms)


def _sentence_overlap(article_para, release_para):
    release_sentences = [s.strip() for s in re.split(r"[.!?]+", release_para) if len(s.strip()) >= 20]
    article_terms = set(tokenize(article_para, stem=True, ngram_range=(1, 1)))
    matches = []
    for sentence in release_sentences:
        terms = set(tokenize(sentence, stem=True, ngram_range=(1, 1)))
        overlap = sorted(article_terms & terms)
        if overlap:
            matches.append({"release_sentence": sentence, "overlap_terms": overlap})
    return matches


def _match_evidence(article_text, release_text):
    """Find the closest release paragraph for each article paragraph."""
    article_paras = paragraphs(article_text)
    release_paras = paragraphs(release_text)
    similarities = passage_similarities(article_paras, release_paras)

    evidence = []
    for article_idx, article_para in enumerate(article_paras):
        if similarities.shape[1] == 0:
            break

        release_idx = int(np.argmax(similarities[article_idx]))
        release_para = release_paras[release_idx]
        evidence.append({
            "article_paragraph_idx": article_idx,
            "article_paragraph": article_para,
            "release_paragraph_idx": release_idx,
            "release_paragraph": release_para,
            "score": float(similarities[article_idx, release_idx]),
            "overlap_terms": _token_overlap(article_para, release_para),
            "overlap_sentences": _sentence_overlap(article_para, release_para),
        })
    return evidence


def write_scores(output_path=None, top_evidence=10):
    """Score every article-release pair and export UI-ready match evidence."""
    releases = read_jsonl(RELEASES)
    articles = read_jsonl(ARTICLES)
    release_ids = [release["id"] for release in releases]
    release_texts = [release["title"] + "\n" + release["text"] for release in releases]
    output_path = ROOT.parent / "data" / "scores.jsonl" if output_path is None else Path(output_path)

    if not releases or not articles:
        raise ValueError("Article or release data is missing")

    with open(output_path, "w", encoding="utf-8") as output:
        for article in articles:
            article_text = article["title"] + "\n" + article["text"]
            scores = score_releases(article_text, release_texts)
            ranking = np.argsort(-scores, kind="stable")
            ranks = np.empty(len(scores), dtype=int)
            ranks[ranking] = np.arange(1, len(scores) + 1)

            for release_idx, score in enumerate(scores):
                row = {
                    "article_id": article["id"],
                    "release_id": release_ids[release_idx],
                    "score": float(score),
                    "rank": int(ranks[release_idx]),
                }
                if ranks[release_idx] <= top_evidence:
                    release = releases[release_idx]
                    row["matches"] = _match_evidence(article_text,
                                                     release["title"] + "\n" + release["text"])
                output.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"wrote {len(articles) * len(releases)} scores to {output_path}")


def eval_passages():
    rels = {r["id"]: r for r in read_jsonl(RELEASES)}
    by_pair = defaultdict(dict)
    for p in load_labels(PASSAGE_LABELS):
        if p["label"] in PASSAGE_GAIN:  # skip refusals
            by_pair[(p["article_id"], p["release_id"])][p["para_idx"]] = p["label"]
    arts = {a["id"]: a for a in read_jsonl(ARTICLES)}
    qrels = load_qrels()
    ap, ndcg, all_y, all_s = [], [], [], []
    for (aid, rid), labels in by_pair.items():
        if qrels[aid].get(rid, 0) < RELEVANT:
            continue
        art_p = paragraphs(arts[aid]["text"])
        idx = [i for i in sorted(labels) if i < len(art_p)]
        s = score_passages([art_p[i] for i in idx], paragraphs(rels[rid]["text"]))
        y = np.array([labels[i] != "original" for i in idx], dtype=int)
        g = np.array([PASSAGE_GAIN[labels[i]] for i in idx])
        all_y += list(y); all_s += list(s)
        if 0 < y.sum() < len(y):
            ap.append(average_precision_score(y, s))
        if len(idx) > 1 and g.sum() > 0:
            ndcg.append(ndcg_score(g[None, :], s[None, :]))
    c = Counter(l for d in by_pair.values() for l in d.values())
    print(f"passage labels: {dict(c)}")
    print(f"pairs scored: {len(ndcg)}")
    print(f"  per-article AP (derived vs original)  {np.mean(ap):.3f}")
    print(f"  per-article nDCG (copied>para>orig)   {np.mean(ndcg):.3f}")
    print(f"  pooled AP across all passages         {average_precision_score(all_y, all_s):.3f}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m presstrace_data.evaluate [qrels|linking|passages|scores] [labeler|output]")
        sys.exit(1)

    command = sys.argv[1]
    if command == "scores":
        output = Path(sys.argv[2]) if len(sys.argv) > 2 else None
        write_scores(output)
    else:
        LABELER = sys.argv[2] if len(sys.argv) > 2 else None
        commands = {
            "qrels": write_qrels,
            "linking": eval_linking,
            "passages": eval_passages,
        }
        if command not in commands:
            print(f"Unknown command: {command}")
            sys.exit(1)
        commands[command]()
