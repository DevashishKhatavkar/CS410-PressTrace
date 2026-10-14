import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

DATA_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = DATA_DIR / "raw"
RAW_DIR.mkdir(exist_ok=True)

load_dotenv(DATA_DIR.parent / ".env")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.8:latest")

MIN_TEXT_CHARS = 300  # shorter pages are usually paywall stubs


def read_jsonl(path):
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass  # blank or half-written line from a killed run
    return rows


def append_jsonl(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_jsonl(path, rows):
    # temp file + swap so a killed run can't leave half a file
    tmp = RAW_DIR / f"{Path(path).name}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    os.replace(tmp, path)


class NewsAPIError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code or ""

    @property
    def fatal(self):
        # out of quota or bad key, every later request fails too
        return self.code == "rateLimited" or self.code.startswith("apiKey")


def search_news(**params):
    params = {"apiKey": os.environ["NEWSAPI_KEY"], "language": "en", "pageSize": 100, **params}
    body = requests.get("https://newsapi.org/v2/everything", params=params, timeout=30).json()
    if body["status"] != "ok":
        raise NewsAPIError(body.get("code"), body.get("message"))
    return body["articles"]


def ollama_json(prompt, schema, think=False, retries=3):
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "format": schema,
        "think": think,
        "stream": False,
        # greedy decoding can loop when qwen is thinking
        "options": {"temperature": 0.6 if think else 0},
    }
    for attempt in range(retries):
        try:
            resp = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=900)
            resp.raise_for_status()
            return json.loads(resp.json()["message"]["content"])
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError, ValueError):
            # ollama can drop a request or return junk while reloading the model
            if attempt == retries - 1:
                raise
            time.sleep(10)
