"""Compare the two labelers (OpenAI Decisions vs TypeSafe Jev) on the same pairs.

  python -m presstrace_data.compare

Reports, on pairs/passages both labeled:
  - relevance: exact grade agreement, weighted kappa, Spearman on the continuous score
  - passage labels: Cohen's kappa, raw agreement, confusion matrix
  - agreement split by each model's confidence (does high confidence mean agreement?)
  - latency per pair
  - accuracy vs humans, if data/labels/human_review.csv is filled (see review.py)
Disagreements are written to data/labels/disagreements.csv for inspection.
"""
import csv
from collections import defaultdict

import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score, confusion_matrix

from .common import LABELS, PAIR_LABELS, PASSAGE_LABELS, read_jsonl
from .review import CLASSES, REVIEW, read_human

DISAGREE = LABELS / "disagreements.csv"


def main():
    pairs = defaultdict(dict)
    for l in read_jsonl(PAIR_LABELS):
        pairs[l["labeler"]][(l["article_id"], l["release_id"])] = l
    pas = defaultdict(dict)
    for p in read_jsonl(PASSAGE_LABELS):
        if p["label"] in CLASSES:
            pas[p["labeler"]][(p["article_id"], p["release_id"], p["para_idx"])] = p
    if len(pairs) < 2:
        print(f"need labels from 2 labelers, found: {list(pairs)}")
        return
    A, B = sorted(pairs)[:2]
    print(f"A = {A}\nB = {B}\n")

    # relevance
    keys = sorted(set(pairs[A]) & set(pairs[B]))
    ga = [pairs[A][k]["relevance"] for k in keys]
    gb = [pairs[B][k]["relevance"] for k in keys]
    sa = [pairs[A][k]["relevance_score"] for k in keys]
    sb = [pairs[B][k]["relevance_score"] for k in keys]
    print(f"RELEVANCE  ({len(keys)} pairs)")
    print(f"  exact grade agreement   {np.mean([x == y for x, y in zip(ga, gb)]):.3f}")
    print(f"  weighted kappa          {cohen_kappa_score(ga, gb, weights='quadratic'):.3f}")
    print(f"  Spearman (raw scores)   {spearmanr(sa, sb).statistic:.3f}")
    for L in (A, B):
        lat = [pairs[L][k].get("latency_s") for k in keys if pairs[L][k].get("latency_s")]
        if lat:
            print(f"  latency {L.split(':')[0]:17} median {np.median(lat):.1f}s/pair")

    # passages
    keys = sorted(set(pas[A]) & set(pas[B]))
    la = [pas[A][k]["label"] for k in keys]
    lb = [pas[B][k]["label"] for k in keys]
    print(f"\nPASSAGES  ({len(keys)} paragraphs)")
    print(f"  Cohen's kappa           {cohen_kappa_score(la, lb):.3f}")
    print(f"  raw agreement           {np.mean([x == y for x, y in zip(la, lb)]):.3f}")
    print(f"  confusion (rows=A, cols=B): {CLASSES}")
    print(confusion_matrix(la, lb, labels=CLASSES))
    for L, other in ((A, B), (B, A)):
        conf = np.array([pas[L][k]["confidence"] or 0 for k in keys])
        same = np.array([pas[L][k]["label"] == pas[other][k]["label"] for k in keys])
        hi = conf >= np.median(conf)
        print(f"  {L.split(':')[0]:17} agreement when its confidence is high {same[hi].mean():.3f}, low {same[~hi].mean():.3f}")

    with open(DISAGREE, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["article_id", "release_id", "para_idx", "label_A", "label_B",
                    "conf_A", "conf_B", "passage"])
        for k in keys:
            if pas[A][k]["label"] != pas[B][k]["label"]:
                w.writerow([*k, pas[A][k]["label"], pas[B][k]["label"],
                            pas[A][k]["confidence"], pas[B][k]["confidence"], pas[A][k]["text"]])
    print(f"  disagreements -> {DISAGREE}")

    # vs humans
    if REVIEW.exists():
        human = read_human()
        if human:
            print(f"\nVS HUMANS  ({len(human)} paragraphs)")
            for L in (A, B):
                ks = [k for k in human if k in pas[L]]
                h, m = [human[k] for k in ks], [pas[L][k]["label"] for k in ks]
                print(f"  {L.split(':')[0]:17} kappa {cohen_kappa_score(h, m):.3f}  "
                      f"accuracy {np.mean([x == y for x, y in zip(h, m)]):.3f}  (n={len(ks)})")


if __name__ == "__main__":
    main()
