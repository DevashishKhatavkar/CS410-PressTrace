"""Fetch PRNewswire releases from NewsAPI, one request per day.

usage: python fetch_releases.py --from 2026-09-13 --to 2026-10-12 [--q "earnings OR FDA"]
"""
import argparse
from datetime import date, timedelta

from common import RAW_DIR, NewsAPIError, append_jsonl, read_jsonl, search_news

OUT = RAW_DIR / "releases_raw.jsonl"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="start", type=date.fromisoformat, required=True)
    parser.add_argument("--to", dest="end", type=date.fromisoformat, required=True)
    parser.add_argument("--q", help="only fetch releases matching this query")
    args = parser.parse_args()

    seen = {r["url"] for r in read_jsonl(OUT)}
    day = args.start
    while day <= args.end:
        try:
            results = search_news(domains="prnewswire.com", q=args.q, sortBy="publishedAt",
                                  **{"from": f"{day}T00:00:00", "to": f"{day}T23:59:59"})
        except NewsAPIError as e:
            if e.fatal:
                print(f"stopped at {day}: {e}")
                break
            print(f"{day}: {e}")
            results = []
        new = [a for a in results if a["url"] not in seen]
        for a in new:
            seen.add(a["url"])
            append_jsonl(OUT, {"url": a["url"], "title": a["title"],
                               "description": a["description"], "published_at": a["publishedAt"]})
        print(f"{day}: {len(new)} new")
        day += timedelta(days=1)


if __name__ == "__main__":
    main()
