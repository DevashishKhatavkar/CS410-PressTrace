# CS410-PressTrace
UIUC CS 410: Text Information Systems course project. PressTrace measures how much news articles depend on the press releases they are based on, using BM25 source matching, TF-IDF similarity scoring, and a side-by-side highlighting interface.

## Data

- `data/releases.jsonl`: 61 press releases from PRNewswire (Sep 14 to Oct 8, 2026), full text
- `data/articles.jsonl`: 220 news articles about those releases from 101 outlets, full text
- Label: `release_id` on each article, the release it was written from (checked by a local LLM, not by hand)
- Tags: `org` and `event_type` on each release
- Not included: passage labels (copied, paraphrased, original), those go in `labels.jsonl`
- Field list and pipeline: [data/README.md](data/README.md)
