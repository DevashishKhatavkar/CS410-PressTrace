# Data

Press releases and the news articles written about them. This is the shared input for scoring, the UI and evaluation.

The dataset is `releases.jsonl` and `articles.jsonl`. Each article points to its release through `release_id`. `raw/` holds intermediate pipeline files and is not committed.

Loading both as one table:

```python
import pandas as pd

releases = pd.read_json("data/releases.jsonl", lines=True)
articles = pd.read_json("data/articles.jsonl", lines=True)
pairs = articles.merge(releases, on="release_id", suffixes=("_article", "_release"))
```

## Fields

Text is UTF-8. Timestamps are ISO 8601 in UTC, e.g. `2026-10-08T13:00:00Z`.

`releases.jsonl`

| Field | Type | Description |
|---|---|---|
| `release_id` | string | `rel_` + first 12 hex chars of the SHA-1 of the URL |
| `url` | string | Release URL |
| `source` | string | Wire service, currently always `prnewswire` |
| `org` | string | Organization that issued the release (LLM-extracted) |
| `title` | string | Headline |
| `text` | string | Full text |
| `published_at` | string | Publication time |
| `event_type` | string | `earnings`, `product_launch`, `partnership`, `acquisition`, `funding`, `executive_change`, `regulatory`, `legal`, `research`, `sports`, `entertainment`, `government` or `other` (LLM-assigned) |

`articles.jsonl`

| Field | Type | Description |
|---|---|---|
| `article_id` | string | `art_` + first 12 hex chars of the SHA-1 of the URL |
| `release_id` | string | The release this article covers |
| `url` | string | Article URL |
| `outlet` | string | Publisher name from NewsAPI |
| `title` | string | Headline |
| `text` | string | Full text |
| `published_at` | string | Publication time |

## Pipeline

Releases are collected first and then we search for coverage of each one, so every article comes with a known source release. That link is also the ground truth for evaluating BM25 source matching.

| Script | What it does | Cost |
|---|---|---|
| `fetch_releases.py` | Pulls PRNewswire releases from NewsAPI, 100 per request, going back through each day | 1 request per 100 releases |
| `tag_releases.py` | Local model extracts `org`, `event_type`, a newsworthy flag and a search query | ~3 s per release |
| `find_coverage.py` | Searches NewsAPI for articles from 1 day before to 3 days after each newsworthy release, batching same-day releases into one query | 1 request per ~10 releases |
| `scrape_text.py` | Downloads full text with trafilatura, since NewsAPI only returns ~200 characters | network only |
| `verify_pairs.py` | Local model (reasoning on) checks each article is about that specific announcement | ~30 s per pair |
| `build_dataset.py` | Writes `releases.jsonl` and `articles.jsonl` from the confirmed pairs | |

Each script appends to a file in `raw/` and skips work that's already done, so you can stop any step and rerun it.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r data/requirements.txt
cp .env.example .env   # add a NewsAPI key (free at newsapi.org)
ollama pull <model>    # needs structured output and thinking support, set OLLAMA_MODEL in .env
```

Run from `data/scripts/`:

```bash
cd data/scripts
../../.venv/bin/python fetch_releases.py --from 2026-09-13 --to 2026-10-12 --pages 4
for s in tag_releases find_coverage scrape_text verify_pairs build_dataset; do
  ../../.venv/bin/python $s.py || break
done
```

`fetch_releases.py` needs `--from` and `--to` dates. `--pages` is how many requests to spend per day (a weekday has about 400 releases), and `--q "earnings OR FDA"` limits it to a topic.

## Known issues

- NewsAPI free tier: 100 requests a day, 100 results per query, and nothing older than about 30 days. Releases are only searched once they're 5 days old so late coverage has time to show up.
- One request returns the latest 100 releases of a day, so a full weekday takes about 4. About 10% of releases get tagged newsworthy.
- Coverage leans toward big consumer brands. Some clearly newsworthy releases get no results because NewsAPI doesn't index every outlet.
- Batched search assigns articles using only NewsAPI's title, description and snippet. In a test it kept 10 of 11 matches found by searching each release on its own.
- Some sites republish wire releases word for word (e.g. `financialpost.com/globe-newswire/...`). These aren't independent articles and should be removed during cleaning.
- An article confirmed for more than one release is kept only under the first one, so it has a single `release_id`.
- `event_type` is sometimes wrong, and `release_id` links are only checked by the model. Spot-check a sample by hand before using them as evaluation ground truth.
