"""Fetch PRNewswire releases from NewsAPI.

One request gets the latest 100 releases of a day. With --pages N it keeps going further
back in the day, starting from the oldest release already saved for that day.

usage: python fetch_releases.py --from 2026-09-13 --to 2026-10-12 [--pages 4] [--q "earnings OR FDA"]
"""
import argparse
from datetime import date, timedelta

from common import RAW_DIR, NewsAPIError, append_jsonl, read_jsonl, search_news

OUT = RAW_DIR / "releases_raw.jsonl"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="start", type=date.fromisoformat, required=True)
    parser.add_argument("--to", dest="end", type=date.fromisoformat, required=True)
    parser.add_argument("--pages", type=int, default=1, help="requests per day")
    parser.add_argument("--q", help="only fetch releases matching this query")
    args = parser.parse_args()

    rows = read_jsonl(OUT)
    seen = {r["url"] for r in rows}
    oldest = {}  # day -> earliest release saved so far
    for r in rows:
        d = r["published_at"][:10]
        oldest[d] = min(oldest.get(d, r["published_at"]), r["published_at"])

    day = args.start
    while day <= args.end:
        d = str(day)
        for _ in range(args.pages):
            try:
                results = search_news(domains="prnewswire.com", q=args.q, sortBy="publishedAt",
                                      **{"from": f"{d}T00:00:00", "to": oldest.get(d, f"{d}T23:59:59")})
            except NewsAPIError as e:
                if e.fatal:
                    print(f"stopped at {d}: {e}")
                    return
                print(f"{d}: {e}")
                break
            new = [a for a in results if a["url"] not in seen]
            for a in new:
                seen.add(a["url"])
                oldest[d] = min(oldest.get(d, a["publishedAt"]), a["publishedAt"])
                append_jsonl(OUT, {"url": a["url"], "title": a["title"],
                                   "description": a["description"], "published_at": a["publishedAt"]})
            print(f"{d}: {len(new)} new")
            if len(results) < 100 or not new:
                break  # reached the start of the day
        day += timedelta(days=1)


if __name__ == "__main__":
    main()
