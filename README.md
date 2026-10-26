# CS410-PressTrace
UIUC CS 410: Text Information Systems course project. PressTrace measures how much news articles depend on the press releases they are based on, using BM25 source matching, TF-IDF similarity scoring, and a side-by-side highlighting interface.

## Data

- `data/releases.jsonl`: 176 press releases from PRNewswire (Sep 14 to Oct 11, 2026), full text
- `data/articles.jsonl`: 564 news articles about those releases from 195 outlets, full text
- Label: `release_id` on each article, the release it was written from (checked by a local LLM, not by hand)
- Tags: `org` and `event_type` on each release
- Not included: passage labels (copied, paraphrased, original), those go in `labels.jsonl`
- Field list and pipeline: [data/README.md](data/README.md)
- Labeled evaluation set (Jev + OpenAI Decisions) and Recall/MAP/nDCG code: [labeling/HANDOFF.md](labeling/HANDOFF.md)

## Scoring

- Preprocessing (tokenize, stopword removal, stemming, n-grams, and the
  term-document matrix BM25/TF-IDF need) is built: [labeling/presstrace_data/preprocess.py](labeling/presstrace_data/preprocess.py)
- `score_releases` (BM25 source matching) and `score_passages` (TF-IDF
  paragraph overlap) are still placeholders in `evaluate.py` - in progress
- How to implement and measure them: [labeling/README.md](labeling/README.md#for-the-scoring-team-measure-your-algorithm)

### Data timeline

| Week | Task | Status |
|---|---|---|
| 1 (Oct 12 to 18) | Pick sources | ✅ |
| | Scraper and API scripts | ✅ |
| | Agree on JSONL field list | ✅ |
| | Commit sample JSONL | ✅ |
| 2 (Oct 19 to 25) | Collect first batch | ✅ |
| | Merge script for per-person files | ⬜ |
| 3 (Oct 26 to Nov 1) | Expand dataset | ⬜ |
| | Clean and dedupe | 🟡 |
| | Validate fields | ⬜ |
| 4 (Nov 2 to 8) | Finalize dataset | ⬜ |
| | Commit sample set to the repo | ✅ |
| 5 (Nov 9 to 15) | Help with bugs, docs and tutorial | ⬜ |
