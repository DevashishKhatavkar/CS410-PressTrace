"""Write data/releases.jsonl and data/articles.jsonl from the verified pairs.

usage: python build_dataset.py
"""
import hashlib

from common import DATA_DIR, RAW_DIR, read_jsonl, write_jsonl


def make_id(prefix, url):
    return f"{prefix}_{hashlib.sha1(url.encode()).hexdigest()[:12]}"


def main():
    raw = {r["url"]: r for r in read_jsonl(RAW_DIR / "releases_raw.jsonl")}
    tags = {t["url"]: t for t in read_jsonl(RAW_DIR / "releases_tagged.jsonl")}
    texts = {t["url"]: t["text"] for t in read_jsonl(RAW_DIR / "texts.jsonl")}
    cands = {(c["release_url"], a["url"]): a
             for c in read_jsonl(RAW_DIR / "candidates.jsonl") for a in c["articles"]}

    articles, used = {}, {}
    for v in read_jsonl(RAW_DIR / "verified.jsonl"):
        a = cands.get((v["release_url"], v["article_url"]))  # gone if removed from candidates
        if not a or not v["same_event"]:
            continue
        key = a["url"].split("://", 1)[-1].rstrip("/")  # same page under http and https
        if key in articles:  # first match wins
            continue
        used[v["release_url"]] = None
        articles[key] = {
            "article_id": make_id("art", a["url"]),
            "release_id": make_id("rel", v["release_url"]),
            "url": a["url"],
            "outlet": a["outlet"],
            "title": a["title"],
            "text": texts[a["url"]],
            "published_at": a["published_at"],
        }

    releases = [{
        "release_id": make_id("rel", url),
        "url": url,
        "source": "prnewswire",
        "org": tags[url]["org"],
        "title": raw[url]["title"],
        "text": texts[url],
        "published_at": raw[url]["published_at"],
        "event_type": tags[url]["event_type"],
    } for url in used]

    write_jsonl(DATA_DIR / "releases.jsonl", releases)
    write_jsonl(DATA_DIR / "articles.jsonl", articles.values())
    print(f"{len(releases)} releases, {len(articles)} articles")


if __name__ == "__main__":
    main()
