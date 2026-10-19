"""Step 2: for each release, find candidate news articles via Bing News RSS search,
then fetch and extract their text.

Every (article, release-it-was-found-for) pair goes to candidates.jsonl; the
labeler later decides whether the article really derives from that release.
Candidates that turn out unrelated are useful hard negatives for BM25 linking.

(GDELT's DOC API was tried first: strict rate limits and almost no hits for
recent releases. Bing News RSS returns direct publisher URLs and dates.)
Usage: python -m presstrace_data.find_articles --target 50 --per-release 4
"""
import argparse
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qs, urlparse

import feedparser

from .common import (ARTICLES, CANDIDATES, RAW, RELEASES, STOP, RateLimiter,
                     append_jsonl, doc_id, extract_text, get, is_english, read_jsonl)

BING_NEWS = "https://www.bing.com/news/search"
# wires: the release itself, not journalism
SKIP_DOMAINS = {"prnewswire.com", "businesswire.com", "globenewswire.com",
                "accesswire.com", "newswire.ca", "sec.gov", "fda.gov"}
# sites that mostly republish wire copy verbatim; kept but flagged, max 1 per release
REPRINT_DOMAINS = {"finance.yahoo.com", "morningstar.com", "marketscreener.com",
                   "streetinsider.com", "benzinga.com", "stocktitan.net",
                   "marketwatch.com", "investing.com", "tmcnet.com", "kalkinemedia.com",
                   "tradingview.com", "webwire.com"}
CORP_SUFFIX = re.compile(r",?\s+(Inc|Corp|Corporation|Co|Ltd|LLC|plc|PLC|Holdings|Group|N\.V|S\.A|SE|AG)\.?$")
search_limit = RateLimiter(2)


def parse_date(s):
    for fn in (parsedate_to_datetime,
               lambda x: datetime.strptime(x.replace(" ET", ""), "%b %d, %Y, %H:%M")):
        try:
            d = fn(s)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except Exception:
            pass
    return None


def title_query(rel, max_words=12):
    t = re.sub(r"[™®©\"“”]", "", rel["title"])
    words = t.split()[:max_words]
    if rel["source"] in {"SEC", "FDA"} and not words[0].upper().startswith(rel["source"]):
        words.insert(0, rel["source"])
    return " ".join(words)


def short_query(rel):
    """Fallback: organisation + the title's content words."""
    org = CORP_SUFFIX.sub("", rel["org"] or rel["source"]).strip()
    org = " ".join(org.split()[:3])
    content = [w for w in re.findall(r"[A-Za-z][A-Za-z\-]{3,}", rel["title"])
               if w.lower() not in STOP and w.lower() not in org.lower()][:4]
    return " ".join([org] + content)


def bing_search(query):
    search_limit.wait()
    r = get(BING_NEWS, params={"q": query, "format": "rss"})
    hits = []
    for e in feedparser.parse(r.content).entries:
        url = parse_qs(urlparse(e.link).query).get("url", [e.link])[0]
        hits.append({"url": url, "title": e.get("title"),
                     "published": parse_date(e.get("published", ""))})
    return hits


def domain(url):
    d = urlparse(url).netloc.lower()
    return d[4:] if d.startswith("www.") else d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=50, help="stop after this many articles")
    ap.add_argument("--per-release", type=int, default=4)
    args = ap.parse_args()

    # round-robin across sources so a small run still covers corporate + government
    by_src = {}
    for r in read_jsonl(RELEASES):
        by_src.setdefault(r["source"], []).append(r)
    queues = list(by_src.values())
    releases = [q[i] for i in range(max(map(len, queues))) for q in queues if i < len(q)]
    done_rel = {c["release_id"] for c in read_jsonl(CANDIDATES)}
    have = {a["url"]: a for a in read_jsonl(ARTICLES)}
    total = len(have)
    now = datetime.now(timezone.utc)

    for rel in releases:
        if total >= args.target:
            break
        if rel["id"] in done_rel:
            continue
        pub = parse_date(rel["published"])
        start = (pub - timedelta(days=1)) if pub else None
        end = min(now, pub + timedelta(days=14)) if pub else None
        q = title_query(rel)
        hits = bing_search(q)
        if len(hits) < 3:
            q = short_query(rel)
            hits += bing_search(q)
        # keep articles published from 1 day before to 14 days after the release
        if pub:
            hits = [h for h in hits if h["published"] and start <= h["published"] <= end]
        print(f"[{rel['id']}] {q!r}: {len(hits)} hits")

        new_articles, cands, reprints, titles = [], [], 0, set()
        for rank, h in enumerate(hits):
            if len(cands) >= args.per_release:
                break
            url, dom = h["url"], domain(h["url"])
            if any(dom.endswith(s) for s in SKIP_DOMAINS):
                continue
            norm_title = re.sub(r"\W+", " ", (h["title"] or "").lower()).strip()
            if norm_title in titles:  # same story syndicated under another URL
                continue
            titles.add(norm_title)
            is_reprint = any(dom.endswith(s) for s in REPRINT_DOMAINS)
            if is_reprint and reprints >= 1:
                continue
            art = have.get(url)
            if not art:
                try:
                    r = get(url, timeout=20)
                except Exception:
                    continue
                if r.status_code != 200:
                    continue
                text = extract_text(r.text, url)
                if not is_english(text) or len(text) < 600:
                    continue
                aid = doc_id("art", url)
                (RAW / f"{aid}.html").write_text(r.text)
                art = {"id": aid, "type": "article", "outlet": dom, "url": url,
                       "title": h.get("title"),
                       "published": h["published"].isoformat() if h["published"] else None,
                       "is_wire_reprint": is_reprint, "text": text,
                       "collected_at": now.isoformat()}
                have[url] = art
                new_articles.append(art)
            reprints += is_reprint
            cands.append({"article_id": art["id"], "release_id": rel["id"],
                          "retrieval": "bing_news", "query": q, "rank": rank})
            print(f"   + {dom}: {(h.get('title') or '')[:70]}")

        append_jsonl(ARTICLES, new_articles)
        # write an empty marker row so reruns skip releases with no hits
        append_jsonl(CANDIDATES, cands or [{"article_id": None, "release_id": rel["id"],
                                            "retrieval": "bing_news", "query": q, "rank": None}])
        total += len(new_articles)

    print(f"{total} articles total -> {ARTICLES}")


if __name__ == "__main__":
    main()
