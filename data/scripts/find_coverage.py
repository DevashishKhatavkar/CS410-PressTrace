"""Search NewsAPI for news coverage of each newsworthy release.

Releases from the same day are OR'd into one query (500 char limit), so one request covers
about 10 releases. NewsAPI doesn't say which part of the query an article matched, so each
article goes to the release whose terms show up most in its title, description and snippet.

usage: python find_coverage.py [--max-requests 80]
"""
import argparse
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone

from common import RAW_DIR, NewsAPIError, append_jsonl, read_jsonl, search_news

RELEASES = RAW_DIR / "releases_raw.jsonl"
TAGS = RAW_DIR / "releases_tagged.jsonl"
OUT = RAW_DIR / "candidates.jsonl"

BEFORE = timedelta(days=1)
AFTER = timedelta(days=3)
# wait for the search window to close, plus a day for newsapi's indexing delay
MIN_AGE = timedelta(days=1) + AFTER + timedelta(days=1)
OLDEST = timedelta(days=30)  # free tier limit
MAX_QUERY_LEN = 500
EXCLUDE = "prnewswire.com,prnewswire.co.uk,biztoc.com"  # biztoc only has short stubs


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def or_query(batch):
    return " OR ".join(f"({r['search_query']})" for r in batch)


def query_terms(query):
    # each AND term is a list of OR alternatives, e.g. Skydance AND ("Ynon Kreiz" OR "Bobby Kotick")
    return [[alt.strip().strip('"').lower() for alt in t.strip().strip("()").split(" OR ")]
            for t in query.split(" AND ")]


def batches(releases):
    by_day = defaultdict(list)
    for r in releases:
        by_day[r["published"].date()].append(r)
    for day, group in sorted(by_day.items()):
        batch = []
        for r in group:
            if batch and len(or_query(batch + [r])) > MAX_QUERY_LEN:
                yield day, batch
                batch = []
            batch.append(r)
        yield day, batch


def assign(articles, batch):
    terms = {r["url"]: query_terms(r["search_query"]) for r in batch}
    found = defaultdict(list)
    for a in {a["url"]: a for a in articles}.values():  # newsapi can return the same url twice
        text = " ".join(filter(None, [a["title"], a["description"], a["content"]])).lower()
        scores = {url: sum(any(alt in text for alt in t) for t in ts) for url, ts in terms.items()}
        best = max(scores.values())
        for url, score in scores.items():
            if best and score == best:
                found[url].append(a)
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-requests", type=int, default=80)
    args = parser.parse_args()

    published = {r["url"]: parse_time(r["published_at"]) for r in read_jsonl(RELEASES)}
    done = {c["release_url"] for c in read_jsonl(OUT)}
    now = datetime.now(timezone.utc)
    todo = [{**t, "published": published[t["url"]]} for t in read_jsonl(TAGS)
            if t["newsworthy"] and t["url"] not in done and now - published[t["url"]] >= MIN_AGE]

    queue = list(batches(todo))
    for _ in range(args.max_requests):
        if not queue:
            break
        day, batch = queue.pop(0)
        start = datetime.combine(day, time.min, timezone.utc)
        window = {"from": max(start - BEFORE, now - OLDEST).isoformat(),
                  "to": (start + timedelta(days=1) + AFTER).isoformat()}
        try:
            articles = search_news(q=or_query(batch), excludeDomains=EXCLUDE, sortBy="relevancy", **window)
        except NewsAPIError as e:
            if e.fatal:
                print(f"stopped: {e}")
                break
            print(f"{day}: {e}")
            if len(batch) > 1:
                # one bad query fails the whole OR'd batch, so retry its releases one at a time
                queue[:0] = [(day, [r]) for r in batch]
                continue
            articles = []  # still saved below so a bad query isn't retried forever

        found = assign(articles, batch)
        for r in batch:
            append_jsonl(OUT, {"release_url": r["url"], "articles": [
                {"url": a["url"], "outlet": a["source"]["name"], "title": a["title"],
                 "published_at": a["publishedAt"]}
                for a in found[r["url"]]
            ]})
        capped = " (hit the 100 cap)" if len(articles) == 100 else ""
        print(f"{day}: {len(batch)} releases, {len(articles)} results{capped}")


if __name__ == "__main__":
    main()
