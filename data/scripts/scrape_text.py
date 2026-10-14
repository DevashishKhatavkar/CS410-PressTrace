"""Download full text for every release that has candidates, and for the candidate articles.

usage: python scrape_text.py [--workers 8]
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

import trafilatura

from common import RAW_DIR, append_jsonl, read_jsonl

CANDIDATES = RAW_DIR / "candidates.jsonl"
OUT = RAW_DIR / "texts.jsonl"


def extract(url):
    try:
        html = trafilatura.fetch_url(url)
        return trafilatura.extract(html) if html else None
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    urls = {}
    for c in read_jsonl(CANDIDATES):
        if c["articles"]:
            urls[c["release_url"]] = None
            urls.update(dict.fromkeys(a["url"] for a in c["articles"]))
    done = {t["url"] for t in read_jsonl(OUT) if t["text"]}  # failed fetches are retried
    todo = [u for u in urls if u not in done]

    with ThreadPoolExecutor(args.workers) as pool:
        jobs = {pool.submit(extract, u): u for u in todo}
        for i, job in enumerate(as_completed(jobs), 1):
            text = job.result()
            append_jsonl(OUT, {"url": jobs[job], "text": text})
            print(f"{i}/{len(todo)} {len(text or '')} {jobs[job][:90]}")


if __name__ == "__main__":
    main()
