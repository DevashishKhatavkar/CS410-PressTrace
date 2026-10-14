"""Tag each release with the local model: org, event type, whether it's worth searching, and a search query.

usage: python tag_releases.py [--limit N]
"""
import argparse

from common import RAW_DIR, append_jsonl, ollama_json, read_jsonl

IN = RAW_DIR / "releases_raw.jsonl"
OUT = RAW_DIR / "releases_tagged.jsonl"

EVENT_TYPES = [
    "earnings", "product_launch", "partnership", "acquisition", "funding", "executive_change",
    "regulatory", "legal", "research", "sports", "entertainment", "government", "other",
]

SCHEMA = {
    "type": "object",
    "properties": {
        "org": {"type": "string"},
        "event_type": {"type": "string", "enum": EVENT_TYPES},
        "newsworthy": {"type": "boolean"},
        "search_query": {"type": "string"},
    },
    "required": ["org", "event_type", "newsworthy", "search_query"],
}

PROMPT = """You are filtering press releases for a study of how news outlets reuse press releases.

Title: {title}
Summary: {description}

Return:
- org: the main organization issuing the release.
- event_type: the kind of announcement.
- newsworthy: true only if independent news outlets are likely to write their own stories about it \
(e.g. a well-known company's earnings, launch, deal, or a significant regulatory, sports or entertainment \
announcement). false for promotional content, small local businesses, self-published books, paid awards, \
law-firm "shareholder alert" or class-action solicitations, routine notices (earnings call dates, dividend \
declarations, conference appearances), and releases not written in English.
- search_query: a NewsAPI query that finds news coverage of this announcement: the org name AND one keyword \
a journalist would also use (a partner, product or person name, or a plain word like CEO or acquisition), \
e.g. HCLTech AND Anthropic. Keep it broad: unrelated results are filtered out later, but a query that is too \
narrow finds nothing. Put multi-word names in double quotes."""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    done = {r["url"] for r in read_jsonl(OUT)}
    todo = [r for r in read_jsonl(IN) if r["url"] not in done][:args.limit]
    for i, r in enumerate(todo, 1):
        tags = ollama_json(PROMPT.format(title=r["title"], description=r["description"]), SCHEMA)
        append_jsonl(OUT, {"url": r["url"], **tags})
        print(f"{i}/{len(todo)} {'keep' if tags['newsworthy'] else 'skip'} {r['title'][:70]}")


if __name__ == "__main__":
    main()
