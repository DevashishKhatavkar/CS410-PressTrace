"""Run once the team's ranker is done: make sure every release it puts in the
top k has a label, so it is never penalised for finding a pair nobody judged.

  python -m presstrace_data.label_unjudged --k 10           # uses evaluate.score_releases
  python -m presstrace_data.label_unjudged --run run.txt    # or a TREC run file:
                                                             # article_id Q0 release_id rank score tag

Prints judged@k (share of the ranker's top-k pairs that already have a label),
adds the unjudged ones to candidates.jsonl, then run:
  python -m presstrace_data.label_llm
and re-run evaluate. Report judged@k next to the metrics in the write-up.
"""
import argparse
from collections import defaultdict

import numpy as np

from .common import ARTICLES, CANDIDATES, PAIR_LABELS, RELEASES, append_jsonl, read_jsonl
from .evaluate import score_releases


def top_k_from_scorer(k):
    rels = read_jsonl(RELEASES)
    ids = [r["id"] for r in rels]
    texts = [r["title"] + "\n" + r["text"] for r in rels]
    queries = {c["article_id"] for c in read_jsonl(CANDIDATES) if c["article_id"]}
    out = {}
    for a in read_jsonl(ARTICLES):
        if a["id"] in queries:
            s = score_releases(a["title"] + "\n" + a["text"], texts)
            out[a["id"]] = [ids[i] for i in np.argsort(-s)[:k]]
    return out


def top_k_from_run(path, k):
    rows = defaultdict(list)
    with open(path) as f:
        for line in f:
            aid, _, rid, rank, *_ = line.split()
            rows[aid].append((int(rank), rid))
    return {a: [r for _, r in sorted(v)[:k]] for a, v in rows.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--run", help="TREC run file; default: rank with evaluate.score_releases")
    args = ap.parse_args()

    top = top_k_from_run(args.run, args.k) if args.run else top_k_from_scorer(args.k)
    judged = {(l["article_id"], l["release_id"]) for l in read_jsonl(PAIR_LABELS)}
    queued = {(c["article_id"], c["release_id"]) for c in read_jsonl(CANDIDATES)}
    pairs = [(a, r) for a, rs in top.items() for r in rs]
    hit = sum(p in judged for p in pairs)
    print(f"judged@{args.k}: {hit}/{len(pairs)} = {hit / max(1, len(pairs)):.3f}")

    new = [{"article_id": a, "release_id": r, "retrieval": "unjudged_topk", "query": None, "rank": None}
           for a, r in pairs if (a, r) not in judged and (a, r) not in queued]
    append_jsonl(CANDIDATES, new)
    print(f"queued {len(new)} unjudged pairs -> run `python -m presstrace_data.label_llm`, then re-evaluate")


if __name__ == "__main__":
    main()
