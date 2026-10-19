"""Add hard-negative candidates so the linking test can tell good rankers from great ones.

Right now each article has one labeled release (its source). This adds, for every
article, releases that LOOK related but may not be the source, gathered from
several independent methods so the labels don't favour any one implementation
(including the team's BM25):

  same_org        up to 3 other releases from the same organisation, closest in date
  same_type_week  up to 3 releases of the same event type (or source) within ±3 days
  tfidf           top 5 by TF-IDF cosine (sklearn)
  bm25_lib        top 5 by BM25 from the rank_bm25 library (not the team's code)

The union goes to candidates.jsonl; label_llm.py then scores each pair 0-3.
This is standard TREC-style pooling. Pairs no method surfaced are assumed 0;
label_unjudged.py closes that gap for the team's final rankings.

Usage: python -m presstrace_data.pool_candidates [--k 5]
"""
import argparse
import re
from collections import defaultdict
from datetime import datetime, timedelta

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from .common import ARTICLES, CANDIDATES, RELEASES, STOP, append_jsonl, read_jsonl
from .find_articles import CORP_SUFFIX, parse_date


def when(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return parse_date(s)


def norm_org(o):
    return CORP_SUFFIX.sub("", (o or "").strip()).lower() or None


def tok(t):
    return [w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in STOP and len(w) > 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5, help="top-k per retrieval method")
    args = ap.parse_args()

    rels = read_jsonl(RELEASES)
    arts = {a["id"]: a for a in read_jsonl(ARTICLES)}
    rel_idx = {r["id"]: i for i, r in enumerate(rels)}
    cands = read_jsonl(CANDIDATES)
    have = {(c["article_id"], c["release_id"]) for c in cands if c["article_id"]}
    true_rel = defaultdict(set)
    for c in cands:
        if c["article_id"] and c["retrieval"] not in ("pool",):
            true_rel[c["article_id"]].add(c["release_id"])

    rel_texts = [r["title"] + "\n" + r["text"] for r in rels]
    rel_dates = [when(r.get("published")) for r in rels]
    rel_org = [norm_org(r.get("org")) for r in rels]
    rel_type = [r.get("event_type") or r["source"] for r in rels]

    vec = TfidfVectorizer(stop_words="english", sublinear_tf=True, min_df=1).fit(rel_texts)
    R = vec.transform(rel_texts)
    bm25 = BM25Okapi([tok(t) for t in rel_texts])

    new = []
    for aid, sources in true_rel.items():
        if aid not in arts:
            continue
        q = arts[aid]["title"] + "\n" + arts[aid]["text"]
        tf = linear_kernel(vec.transform([q]), R).ravel()
        bm = bm25.get_scores(tok(q))
        picks = defaultdict(list)  # release index -> methods

        for name, scores in (("tfidf", tf), ("bm25_lib", bm)):
            for j in np.argsort(-scores)[:args.k + len(sources)]:
                picks[j].append(name)

        for s in sources:
            si = rel_idx.get(s)
            if si is None:
                continue
            d0 = rel_dates[si]
            if rel_org[si]:
                same = [j for j in range(len(rels)) if j != si and rel_org[j] == rel_org[si]]
                same.sort(key=lambda j: abs((rel_dates[j] - d0).total_seconds())
                          if d0 and rel_dates[j] else 1e12)
                for j in same[:3]:
                    picks[j].append("same_org")
            if d0:
                week = [j for j in range(len(rels)) if j != si and rel_type[j] == rel_type[si]
                        and rel_dates[j] and abs(rel_dates[j] - d0) <= timedelta(days=3)]
                week.sort(key=lambda j: -tf[j])
                for j in week[:3]:
                    picks[j].append("same_type_week")

        for j, methods in picks.items():
            rid = rels[j]["id"]
            if rid in sources or (aid, rid) in have:
                continue
            new.append({"article_id": aid, "release_id": rid, "retrieval": "pool",
                        "methods": sorted(set(methods)), "query": None, "rank": None})
            have.add((aid, rid))

    append_jsonl(CANDIDATES, new)
    by = defaultdict(int)
    for c in new:
        for m in c["methods"]:
            by[m] += 1
    print(f"added {len(new)} pooled candidates for {len(true_rel)} articles "
          f"(~{len(new) / max(1, len(true_rel)):.1f} each); by method: {dict(by)}")


if __name__ == "__main__":
    main()
