"""Ask the local model whether each candidate article is really about its release.

Keyword search also pulls in stories about other announcements from the same company
(e.g. HCLTech's earnings when searching for its Anthropic deal). This drops them.

usage: python verify_pairs.py [--limit N]
"""
import argparse

from build_dataset import main as build
from common import MIN_TEXT_CHARS, RAW_DIR, append_jsonl, ollama_json, read_jsonl

CANDIDATES = RAW_DIR / "candidates.jsonl"
TEXTS = RAW_DIR / "texts.jsonl"
OUT = RAW_DIR / "verified.jsonl"

MAX_CHARS = 4000
REBUILD_EVERY = 10  # keeps the dataset current if a run gets cut off

SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "same_event": {"type": "boolean"},
    },
    "required": ["reason", "same_event"],
}

PROMPT = """Decide whether the news article reports on the same announcement as the press release.
It counts if the article's main subject is this announcement, even if it is heavily rewritten.
It does not count if the article covers a different announcement from the same organization,
or only mentions this one in passing. Give a one-sentence reason, then the decision.

PRESS RELEASE:
{release}

NEWS ARTICLE:
{article}"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    texts = {t["url"]: t["text"] for t in read_jsonl(TEXTS) if t["text"] and len(t["text"]) >= MIN_TEXT_CHARS}
    done = {(v["release_url"], v["article_url"]) for v in read_jsonl(OUT)}
    pairs = [(c["release_url"], a["url"]) for c in read_jsonl(CANDIDATES) for a in c["articles"]]
    todo = [p for p in pairs if p[0] in texts and p[1] in texts and p not in done][:args.limit]

    for i, (rel, art) in enumerate(todo, 1):
        prompt = PROMPT.format(release=texts[rel][:MAX_CHARS], article=texts[art][:MAX_CHARS])
        # reasoning is slow, but these verdicts are the ground truth for release_id
        verdict = ollama_json(prompt, SCHEMA, think=True)
        append_jsonl(OUT, {"release_url": rel, "article_url": art, **verdict})
        print(f"{i}/{len(todo)} {'match' if verdict['same_event'] else 'no'} {art[:90]}")
        if i % REBUILD_EVERY == 0:
            build()


if __name__ == "__main__":
    main()
