"""Shared helpers: paths, HTTP, text extraction, JSONL I/O, ids."""
import hashlib
import json
import re
import time
from pathlib import Path

import requests
import trafilatura

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
LABELS = DATA / "labels"
for d in (DATA, RAW, LABELS):
    d.mkdir(parents=True, exist_ok=True)

# load KEY=value lines from .env (gitignored) without overriding the shell;
# labeling/.env first, then the repo-root .env
import os
for env in (ROOT / ".env", ROOT.parent / ".env"):
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"\''))

RELEASES = DATA / "releases.jsonl"
ARTICLES = DATA / "articles.jsonl"
CANDIDATES = DATA / "candidates.jsonl"   # (article, release) pairs to label
PAIR_LABELS = LABELS / "pair_labels.jsonl"
PASSAGE_LABELS = LABELS / "passage_labels.jsonl"

BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36")
# SEC asks for a contact in the UA: https://www.sec.gov/os/accessing-edgar-data
SEC_UA = "PressTrace CS410 research project de22@illinois.edu"

STOP = set("the a an and or of to in on for with by at from as is are was were be "
           "this that its it has have will not but their our we you they".split())


def get(url, ua=BROWSER_UA, timeout=25, **kw):
    return requests.get(url, headers={"User-Agent": ua}, timeout=timeout, **kw)


def extract_text(html, url=None):
    """Main-body text, paragraphs separated by blank lines."""
    return trafilatura.extract(html, url=url, include_comments=False,
                               include_tables=False, favor_precision=True) or ""


def doc_id(prefix, url):
    return f"{prefix}_{hashlib.sha1(url.encode()).hexdigest()[:12]}"


def is_english(text):
    words = re.findall(r"[a-zA-Z']+", text.lower())[:300]
    return len(words) > 50 and sum(w in STOP for w in words) / len(words) > 0.15


def paragraphs(text, min_chars=40):
    """Split extracted text into passages (the unit we label)."""
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    return [p for p in paras if len(p) >= min_chars]


def read_jsonl(path):
    if not Path(path).exists():
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def append_jsonl(path, rows):
    with open(path, "a") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_jsonl(path, rows):
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


class RateLimiter:
    def __init__(self, seconds):
        self.seconds, self.last = seconds, 0.0

    def wait(self):
        dt = time.time() - self.last
        if dt < self.seconds:
            time.sleep(self.seconds - dt)
        self.last = time.time()
