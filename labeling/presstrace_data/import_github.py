"""Import the team dataset from github.com/DevashishKhatavkar/CS410-PressTrace
into this pipeline's format, so it gets labeled, compared and evaluated
exactly like the data we collect ourselves.

Their schema -> ours:
  releases: release_id -> id, published_at -> published, source prnewswire -> PRNewswire
  articles: article_id -> id, published_at -> published, + is_wire_reprint
  each article's release_id -> one row in candidates.jsonl (the pair to label)
IDs use the same scheme on both sides (prefix + sha1(url)[:12]), so they line up
and re-importing never duplicates.

Usage (from labeling/): python -m presstrace_data.import_github [--repo ..]
"""
import argparse
from pathlib import Path
from urllib.parse import urlparse

from .common import (ARTICLES, CANDIDATES, RELEASES, ROOT, append_jsonl, read_jsonl)
from .find_articles import REPRINT_DOMAINS, SKIP_DOMAINS

ORIGIN = "CS410-PressTrace"


def domain(url):
    d = urlparse(url).netloc.lower()
    return d[4:] if d.startswith("www.") else d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(ROOT.parent),
                    help="CS410-PressTrace checkout; default: the repo this folder lives in")
    args = ap.parse_args()
    data = Path(args.repo) / "data"

    have_rel = {r["id"] for r in read_jsonl(RELEASES)}
    have_art = {a["id"] for a in read_jsonl(ARTICLES)}
    have_pair = {(c["article_id"], c["release_id"]) for c in read_jsonl(CANDIDATES)}

    rels = [{"id": r["release_id"], "type": "release",
             "source": {"prnewswire": "PRNewswire"}.get(r["source"], r["source"]),
             "org": r.get("org"), "ticker": None, "url": r["url"], "title": r["title"],
             "published": r.get("published_at"), "text": r["text"],
             "event_type": r.get("event_type"), "origin": ORIGIN}
            for r in read_jsonl(data / "releases.jsonl") if r["release_id"] not in have_rel]

    arts, pairs = [], []
    for a in read_jsonl(data / "articles.jsonl"):
        dom = domain(a["url"])
        if a["article_id"] not in have_art:
            arts.append({"id": a["article_id"], "type": "article", "outlet": a.get("outlet") or dom,
                         "url": a["url"], "title": a["title"], "published": a.get("published_at"),
                         "is_wire_reprint": any(dom.endswith(s) for s in REPRINT_DOMAINS | SKIP_DOMAINS)
                                            or "/globe-newswire/" in a["url"],
                         "text": a["text"], "origin": ORIGIN})
            have_art.add(a["article_id"])
        key = (a["article_id"], a["release_id"])
        if key not in have_pair:
            pairs.append({"article_id": a["article_id"], "release_id": a["release_id"],
                          "retrieval": "newsapi+llm_verified", "query": None, "rank": None,
                          "origin": ORIGIN})
            have_pair.add(key)

    append_jsonl(RELEASES, rels)
    append_jsonl(ARTICLES, arts)
    append_jsonl(CANDIDATES, pairs)
    print(f"imported {len(rels)} releases, {len(arts)} articles, {len(pairs)} pairs from {data}")
    print(f"  flagged as wire reprints: {sum(a['is_wire_reprint'] for a in arts)}")


if __name__ == "__main__":
    main()
