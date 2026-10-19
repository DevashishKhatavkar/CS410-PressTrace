"""Step 1: collect press releases.

Sources:
  - PR Newswire listing pages (paginated, so we can go back several days and
    give news coverage time to appear). Public companies only (NYSE/Nasdaq
    ticker in body) because they are the ones outlets actually cover.
  - SEC and FDA press-release RSS feeds (government releases).

Usage: python -m presstrace_data.collect_releases --prn-pages 30 40 --max 60
"""
import argparse
import re
from datetime import datetime, timezone

import feedparser
from bs4 import BeautifulSoup

from .common import (RELEASES, SEC_UA, RAW, append_jsonl, doc_id, extract_text,
                     get, is_english, read_jsonl)

PRN_LIST = "https://www.prnewswire.com/news-releases/news-releases-list/?page={}&pagesize=100"
GOV_FEEDS = {
    "SEC": ("https://www.sec.gov/news/pressreleases.rss", SEC_UA),
    "FDA": ("https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml", None),
}
TICKER = re.compile(r"\((?:NYSE|NASDAQ|Nasdaq|NYSE American)\s*:\s*([A-Z.]{1,6})\)")
# "CITY, Oct. 12, 2026 /PRNewswire/ -- Acme Corp (NYSE: ACME), ..."
PRN_ORG = re.compile(r"/PRNewswire/\s*--\s*([A-Z][^,(]{2,80}?)\s*(?:\(|,)")


def fetch_release(url, source, title, published, ua=None):
    r = get(url, ua=ua) if ua else get(url)
    if r.status_code != 200:
        return None
    text = extract_text(r.text, url)
    if not is_english(text):
        return None
    rid = doc_id("rel", url)
    (RAW / f"{rid}.html").write_text(r.text)
    org = None
    if source == "PRNewswire":
        m = PRN_ORG.search(text)
        org = m.group(1).strip() if m else None
    else:
        org = source
    tick = TICKER.search(text)
    return {"id": rid, "type": "release", "source": source, "org": org,
            "ticker": tick.group(1) if tick else None, "url": url, "title": title,
            "published": published, "text": text,
            "collected_at": datetime.now(timezone.utc).isoformat()}


def prn_listing(page):
    r = get(PRN_LIST.format(page))
    soup = BeautifulSoup(r.text, "html.parser")
    for a in soup.select("a.newsreleaseconsolidatelink"):
        h3 = a.find("h3")
        small = h3.find("small") if h3 else None
        date = small.get_text(strip=True) if small else ""
        if small:
            small.extract()
        title = (h3 or a).get_text(" ", strip=True)
        yield "https://www.prnewswire.com" + a["href"], title, date


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prn-pages", nargs=2, type=int, default=[30, 40],
                    help="page range on the PRN list (≈100 releases/page, newest first)")
    ap.add_argument("--max", type=int, default=60, help="max PRN releases to keep")
    ap.add_argument("--no-gov", action="store_true")
    args = ap.parse_args()

    existing = read_jsonl(RELEASES)
    seen = {r["url"] for r in existing} | {r["title"].lower() for r in existing}
    kept = []
    for page in range(*args.prn_pages):
        for url, title, date in prn_listing(page):
            if len(kept) >= args.max:
                break
            if url in seen or title.lower() in seen:
                continue
            rel = fetch_release(url, "PRNewswire", title, date)
            # public companies only: these are the releases that get covered
            if rel and rel["ticker"] and rel["org"]:
                kept.append(rel); seen |= {url, title.lower()}
                print(f"[PRN] {rel['ticker']:6} {title[:80]}")
        if len(kept) >= args.max:
            break

    if not args.no_gov:
        for org, (feed, ua) in GOV_FEEDS.items():
            f = feedparser.parse(get(feed, ua=ua or SEC_UA).content)
            for e in f.entries:
                if e.link in seen:
                    continue
                rel = fetch_release(e.link, org, e.title, e.get("published", ""), ua=ua)
                if rel:
                    kept.append(rel); seen.add(e.link)
                    print(f"[{org}] {e.title[:80]}")

    append_jsonl(RELEASES, kept)
    print(f"added {len(kept)} releases -> {RELEASES}")


if __name__ == "__main__":
    main()
