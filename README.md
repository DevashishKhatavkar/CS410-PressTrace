# CS410-PressTrace
UIUC CS 410: Text Information Systems course project. PressTrace measures how much news articles depend on the press releases they are based on, using BM25 source matching, TF-IDF similarity scoring, and a side-by-side highlighting interface.

## Data

- `data/releases.jsonl`: 61 press releases from PRNewswire (Sep 14 to Oct 8, 2026), full text
- `data/articles.jsonl`: 220 news articles about those releases from 101 outlets, full text
- Label: `release_id` on each article, the release it was written from (checked by a local LLM, not by hand)
- Tags: `org` and `event_type` on each release
- Not included: passage labels (copied, paraphrased, original), those go in `labels.jsonl`
- Field list and pipeline: [data/README.md](data/README.md)

### Data timeline

| Week | Task | Status |
|---|---|---|
| 1 (Oct 12 to 18) | Pick sources (NewsAPI, PRNewswire) | ✅ |
| | Collection scripts | ✅ |
| | Agree on field list | ✅ |
| | Commit sample data | ✅ |
| 2 (Oct 19 to 25) | Collect first batch | ✅ |
| | Merge script for per-person files (if needed) | ⬜ |
| 3 (Oct 26 to Nov 1) | Expand dataset (rerun every few days, add Oct 9 to 12 releases) | ⬜ |
| | Government releases for policy case studies | ⬜ |
| | Remove PR Newswire UK copies and http/https duplicates | ✅ |
| | Remove syndicated wire copies and twin releases | ⬜ |
| | Validate fields, spot-check releases with many articles | ⬜ |
| | Decoy releases for BM25 (if scoring wants them) | ⬜ |
| 4 (Nov 2 to 8) | Commit data to the repo | ✅ |
| | Finalize dataset | ⬜ |
| 5 (Nov 9 to 15) | Bugs, docs and tutorial | ⬜ |
