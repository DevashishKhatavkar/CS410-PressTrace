"""Human check of the model labels.

  python -m presstrace_data.review export --n 100   -> data/labels/human_review.csv
      Random passages with the release beside them. Model labels are NOT shown,
      so the human labels blind. Fill the `human_label` column
      (copied / paraphrased / original). When two labelers ran, only passages
      labeled by both are sampled, so both can be scored on the same set.
  python -m presstrace_data.review agree            -> Cohen's kappa + confusion matrix per labeler

Report kappa in the write-up: it is the evidence that the model labels are usable
as ground truth. Rule of thumb: >0.6 substantial, >0.8 near-perfect.
"""
import argparse
import csv
import random
from collections import defaultdict

from sklearn.metrics import cohen_kappa_score, confusion_matrix

from .common import LABELS, PASSAGE_LABELS, RELEASES, paragraphs, read_jsonl

REVIEW = LABELS / "human_review.csv"
CLASSES = ["copied", "paraphrased", "original"]


def by_labeler():
    """{labeler: {(article_id, release_id, para_idx): label}}"""
    out = defaultdict(dict)
    for p in read_jsonl(PASSAGE_LABELS):
        if p["label"] in CLASSES:
            out[p["labeler"]][(p["article_id"], p["release_id"], p["para_idx"])] = p["label"]
    return out


def export(n, seed):
    rels = {r["id"]: r for r in read_jsonl(RELEASES)}
    text = {(p["article_id"], p["release_id"], p["para_idx"]): p["text"]
            for p in read_jsonl(PASSAGE_LABELS) if p["text"]}
    labs = by_labeler()
    keys = set.intersection(*(set(d) for d in labs.values())) if labs else set()
    keys = sorted(k for k in keys if k in text)
    random.Random(seed).shuffle(keys)
    with open(REVIEW, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["article_id", "release_id", "para_idx", "article_passage",
                    "release_text", "human_label", "notes"])
        for a, r, i in keys[:n]:
            rel_text = "\n\n".join(f"[{j}] {t}" for j, t in enumerate(paragraphs(rels[r]["text"])))
            w.writerow([a, r, i, text[(a, r, i)], rel_text, "", ""])
    print(f"{min(n, len(keys))} passages (labeled by {len(labs)} labelers) -> {REVIEW}")


def read_human():
    h = {}
    with open(REVIEW) as f:
        for r in csv.DictReader(f):
            lab = r["human_label"].strip().lower()
            if lab in CLASSES:
                h[(r["article_id"], r["release_id"], int(r["para_idx"]))] = lab
    return h


def agree():
    human = read_human()
    print(f"{len(human)} human-labeled passages")
    for labeler, model in by_labeler().items():
        keys = [k for k in human if k in model]
        if not keys:
            continue
        h, m = [human[k] for k in keys], [model[k] for k in keys]
        print(f"\n{labeler}  (n={len(keys)})")
        print(f"  Cohen's kappa: {cohen_kappa_score(h, m):.3f}")
        print(f"  raw agreement: {sum(a == b for a, b in zip(h, m)) / len(h):.3f}")
        print("  confusion (rows=human, cols=model):", CLASSES)
        print(confusion_matrix(h, m, labels=CLASSES))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["export", "agree"])
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    export(a.n, a.seed) if a.cmd == "export" else agree()
