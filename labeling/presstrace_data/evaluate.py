"""Step 4: turn labels into evaluation files and score baselines against them.

  python -m presstrace_data.evaluate qrels     -> data/qrels.txt (TREC format)
  python -m presstrace_data.evaluate linking   -> BM25 article->release linking: Recall@k, MAP, MRR, nDCG@10
  (optional 2nd arg: labeler, e.g. openai-decisions:gpt-6-luna; default = all labels)
  python -m presstrace_data.evaluate passages  -> passage scores vs copied/paraphrased/original labels: AP, nDCG

The baselines here (a minimal BM25, sklearn TF-IDF) are placeholders. The scoring
team swaps in their from-scratch implementations via `score_releases` and
`score_passages`; the metric code and the labels stay the same.
"""
import re
import sys
from collections import Counter, defaultdict

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from scipy.stats import spearmanr
from sklearn.metrics import average_precision_score, ndcg_score
from sklearn.metrics.pairwise import cosine_similarity

from .common import (ARTICLES, DATA, PAIR_LABELS, PASSAGE_LABELS, RELEASES, STOP,
                     paragraphs, read_jsonl)

QRELS = DATA / "qrels.txt"
RELEVANT = 2          # grade >= 2 counts as "derived from" for binary metrics
PASSAGE_GAIN = {"copied": 2, "paraphrased": 1, "original": 0}


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1]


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
    """Baseline BM25: article = query, releases = corpus. Replace with the team's version."""
    docs = [Counter(tokens(t)) for t in release_texts]
    lens = np.array([sum(d.values()) for d in docs])
    avg = lens.mean()
    df = Counter(w for d in docs for w in d)
    N = len(docs)
    q = set(tokens(article_text))
    scores = np.zeros(N)
    for w in q:
        if w not in df:
            continue
        idf = np.log(1 + (N - df[w] + 0.5) / (df[w] + 0.5))
        tf = np.array([d.get(w, 0) for d in docs])
        scores += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lens / avg))
    return scores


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
def score_passages(article_paras, release_paras):
    """Baseline: max TF-IDF cosine of each article paragraph to any release paragraph."""
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit(article_paras + release_paras)
    sim = cosine_similarity(vec.transform(article_paras), vec.transform(release_paras))
    return sim.max(axis=1)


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
    # python -m presstrace_data.evaluate linking [labeler]
    LABELER = sys.argv[2] if len(sys.argv) > 2 else None
    {"qrels": write_qrels, "linking": eval_linking, "passages": eval_passages}[sys.argv[1]]()
