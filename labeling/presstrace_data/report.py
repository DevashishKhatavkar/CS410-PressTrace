"""Write SAMPLE.md: N labeled pairs, so people can see what the labels look like.

Half true-source pairs, half look-alike pairs, spread over releases/articles and
both source datasets, with
both labelers' scores and, for true pairs, the paragraph labels.

Usage: python -m presstrace_data.report [--n 20]
"""
import argparse
from collections import defaultdict

from .common import (ARTICLES, CANDIDATES, PAIR_LABELS, PASSAGE_LABELS, RELEASES, ROOT,
                     read_jsonl)

JEV, OAI = "typesafe-jev:jev-latest", "openai-decisions:gpt-6-luna"
OUT = ROOT / "SAMPLE.md"


def cut(s, n):
    s = " ".join((s or "").split()).replace("|", "/")
    return s if len(s) <= n else s[:n - 1] + "…"


def fmt(x):
    return "—" if x is None else f"{x:.2f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    args = ap.parse_args()

    rels = {r["id"]: r for r in read_jsonl(RELEASES)}
    arts = {a["id"]: a for a in read_jsonl(ARTICLES)}
    pair = defaultdict(dict)
    for l in read_jsonl(PAIR_LABELS):
        pair[(l["article_id"], l["release_id"])][l["labeler"]] = l
    paras = defaultdict(lambda: defaultdict(dict))  # pair -> idx -> labeler -> row
    for p in read_jsonl(PASSAGE_LABELS):
        paras[(p["article_id"], p["release_id"])][p["para_idx"]][p["labeler"]] = p

    cands, seen = [], set()
    for c in read_jsonl(CANDIDATES):
        k = (c["article_id"], c["release_id"])
        if c["article_id"] and k not in seen and JEV in pair[k]:
            seen.add(k); cands.append(c)
    half = args.n // 2
    # spread the sample: one pair per release (true) / per article (look-alike),
    # alternating between the two source datasets, in file order
    def spread(rows, key, k):
        by_origin, used = defaultdict(list), set()
        for c in rows:
            if key(c) not in used:
                used.add(key(c)); by_origin[arts[c["article_id"]].get("origin", "ours")].append(c)
        queues = list(by_origin.values())
        mixed = [q[i] for i in range(max(map(len, queues), default=0)) for q in queues if i < len(q)]
        return mixed[:k]
    true = spread([c for c in cands if c["retrieval"] != "pool"], lambda c: c["release_id"], half)
    pool = spread([c for c in cands if c["retrieval"] == "pool"], lambda c: c["article_id"], args.n - half)

    lines = [
        f"# Sample of the labeled data ({args.n} pairs)",
        "",
        f"{len(true)} **true-source** pairs (one per release) and {len(pool)} **look-alike** pairs "
        "(one per article), taken in file order and alternating between Devashish's data and the "
        "data collected here. Regenerate with `python -m presstrace_data.report`.",
        "",
        "- **Score** = how much the article comes from the release, 0–3 "
        "(3 mainly based on it · 2 one significant source · 1 same topic only · 0 unrelated). "
        "Continuous: the probability-weighted average over the four levels.",
        "- **Grade** = Jev score rounded. Grade ≥ 2 counts as relevant for Recall/MAP.",
        "- **Found by** = how the pair got into the dataset. True sources come from the original "
        "search; look-alikes from same org / same type same week / TF-IDF / BM25 (`rank_bm25`).",
        "",
        "| # | Article (outlet) | Release | Found by | Jev | OpenAI | Grade |",
        "|---|---|---|---|---|---|---|",
    ]
    details = []
    for n, c in enumerate(true + pool, 1):
        k = (c["article_id"], c["release_id"])
        a, r = arts[c["article_id"]], rels[c["release_id"]]
        j, o = pair[k].get(JEV, {}), pair[k].get(OAI, {})
        found = "true source" if c["retrieval"] != "pool" else ", ".join(c.get("methods", []))
        lines.append(f"| {n} | {cut(a['title'], 70)} ({cut(a['outlet'], 25)}) | {cut(r['title'], 70)} "
                     f"| {found} | {fmt(j.get('relevance_score'))} | {fmt(o.get('relevance_score'))} "
                     f"| {j.get('relevance', '—')} |")
        if paras[k]:
            rows = sorted(paras[k].items())
            count = defaultdict(int)
            for _, by in rows:
                if JEV in by:
                    count[by[JEV]["label"]] += 1
            details += [
                "", f"<details><summary><b>#{n}</b> {cut(a['title'], 80)}: "
                f"{count['copied']} copied · {count['paraphrased']} paraphrased · {count['original']} original (Jev)"
                "</summary>", "",
                "| ¶ | Article paragraph | Jev | OpenAI |", "|---|---|---|---|"]
            for i, by in rows[:8]:
                text = (by.get(JEV) or by.get(OAI))["text"]
                details.append(f"| {i} | {cut(text, 160)} | {by.get(JEV, {}).get('label', '—')} "
                               f"| {by.get(OAI, {}).get('label', '—')} |")
            if len(rows) > 8:
                details.append(f"| … | {len(rows) - 8} more paragraphs | | |")
            details += ["", "</details>"]

    lines += ["", "## Paragraph labels for the true-source pairs", "",
              "First 8 paragraphs of each article. `copied` = verbatim or near-verbatim from the release, "
              "`paraphrased` = same facts reworded, `original` = not in the release.", *details, ""]
    OUT.write_text("\n".join(lines))
    print(f"{len(true) + len(pool)} pairs -> {OUT}")


if __name__ == "__main__":
    main()
