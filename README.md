# CS410-PressTrace
UIUC CS 410: Text Information Systems course project. PressTrace measures how much news articles depend on the press releases they are based on, using BM25 source matching, TF-IDF similarity scoring, and a side-by-side highlighting interface.

**Full documentation (installation, usage, implementation, results): [DOCUMENTATION.md](DOCUMENTATION.md)**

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
  term-document matrix BM25/TF-IDF need): [labeling/presstrace_data/preprocess.py](labeling/presstrace_data/preprocess.py)
- `score_releases` (BM25 source matching) and `score_passages` (TF-IDF
  paragraph overlap): [labeling/presstrace_data/evaluate.py](labeling/presstrace_data/evaluate.py)
- Against the Jev labels, BM25 ranks a relevant release first for 94.6% of articles (MAP 0.984), and TF-IDF
  paragraph scoring reaches per-article AP 0.860. Formulas and full results: [DOCUMENTATION.md](DOCUMENTATION.md#8-implementation-preprocessing-and-scoring)
- Run the evaluation: `cd labeling && python -m presstrace_data.evaluate linking typesafe-jev:jev-latest`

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

## Interface

A Streamlit + Plotly app in [`ui/`](ui/) that shows which parts of a news article came from its press release. It reads the labeled data and `data/scores.zip` directly, so there's nothing to unzip or precompute.

### Run it

From the repo root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r ui/requirements.txt
.venv/bin/streamlit run ui/app.py
```

It opens at http://localhost:8501. The first load takes a few seconds while it reads the data, then it's cached.

### Pages

| Page | What it shows |
|---|---|
| **Home** | What PressTrace does and how to use the app |
| **Compare** | One press release and one news article side by side. Pick an event type, release and article in the sidebar. Article paragraphs are colored **copied** (red), **paraphrased** (yellow) or **original** (no color), and the release paragraphs they came from are highlighted to match (tags like `A2 · from R5`). A score panel shows the 0–3 dependence score, the BM25 rank of the release, and % copied/paraphrased/original. "Show algorithm details" adds the TF-IDF similarity and shared terms under each paragraph, and a chart compares TF-IDF similarity with the labels paragraph by paragraph. A **Mode** switch in the sidebar adds *Analyze your own article*, which runs BM25 and TF-IDF live on pasted text or a URL (see below).|
| **Outlets** | Patterns across the whole dataset: average dependence by outlet and by event type, the distribution of 0–3 scores, which outlets copy the most and which add the most original reporting, labels vs. BM25 by outlet, and the terms each outlet introduces (log-odds). |

### Analyze your own article

On the Compare page, switch **Mode** to *Analyze your own article*. Nothing is precomputed. The scoring in `labeling/presstrace_data/evaluate.py` runs when you submit.

1. **Add an article:** paste the text (with an optional title) in the *Paste text* tab, or put a link in the *From URL* tab.
2. **Source matching:** BM25 (`score_releases`) ranks all 176 releases and shows the top 5 with scores. The first run takes about 4 seconds, and the same article is cached after that.
3. **Pick a release:** (the top match is selected by default). TF-IDF cosine (`passage_similarities`) matches each article paragraph to its closest release paragraph.
4. **Read the result:** article paragraphs are highlighted **copied** (red), **paraphrased** (yellow), or **original**, with a similarity score and a `from R#` tag. The release paragraphs they came from are highlighted to match, and the top-line metrics show the share of each type.

The sidebar sliders set the similarity cutoffs for *copied* (default 0.50) and *paraphrased* (default 0.15). The defaults come from the labeled data, where copied paragraphs have a median similarity of about 0.74, paraphrased about 0.18 and original about 0.06.

### Files

| File | What it does |
|---|---|
| `ui/app.py` | Entry point. Home page and the sidebar menu (`st.navigation`). New pages must be added to the list here. |
| `ui/data.py` | Shared, cached data loaders used by every page |
| `ui/pages/1_Compare.py` | Compare page |
| `ui/pages/2_Outlets.py` | Outlets page |
| `ui/live.py` | Live mode for the Compare page: URL fetch, BM25 ranking, TF-IDF paragraph matching |
| `ui/requirements.txt` | streamlit, plotly, pandas, numpy, scikit-learn, scipy, nltk, requests, trafilatura (live mode) |

### Data it reads

| File | Used for |
|---|---|
| `labeling/data/releases.jsonl`, `labeling/data/articles.jsonl` | Text, outlet, org; `event_type` filled in from `data/releases.jsonl` (82 releases without one show as "unknown") |
| `labeling/data/labels/pair_labels.jsonl` | 0–3 dependence score per article–release pair |
| `labeling/data/labels/passage_labels.jsonl` | copied/paraphrased/original per paragraph, and `release_paras` for highlighting |
| `data/scores.zip` | BM25 score and rank per pair; TF-IDF paragraph matches for each article's top 10 releases |

### Notes

- **One labeler:** the UI uses the TypeSafe Jev labels only (`LABELER` in `data.py`), since Jev labeled every pair. Using both labelers would show each paragraph twice.
- **Paragraphs are matched by text, not number:** `scores.jsonl` splits the headline + body, while the labels split the body only, so paragraph numbers are usually off by one between the two. `data.py` matches them by their text instead.
- **Release paragraph numbers** come from `paragraphs()` in `data.py`, a copy of the splitter in `labeling/presstrace_data/common.py`. Keep the two the same, or the highlighting won't line up with the labels.
- **Live mode vs. labels:** the dataset view uses LLM labels, while live mode labels paragraphs with TF-IDF similarity cutoffs. The two won't always agree, especially on paraphrased paragraphs.
- **Only 176 releases:** BM25 can only rank releases in the dataset. If an article's real source isn't there, the top match is a best guess. The page shows the dataset's median top-1 BM25 score for scale, and a much lower score usually means the source is missing.
- **URL fetching:** it uses `trafilatura` and fails on paywalled or JavaScript-only pages. Paste the text instead.
- **Import side effect:** live mode imports `presstrace_data`, and `labeling/presstrace_data/common.py` creates an empty `labeling/data/raw/` folder when it loads. It is harmless, and git ignores empty folders.
- **Release paragraph numbers in live mode** use the release body only, so the `R#` tags match the dataset view. The offline `scores.zip` also counted the title as a paragraph.
