# PressTrace: Software Documentation

CS 410 Text Information Systems, University of Illinois Urbana-Champaign, Fall 2026.

PressTrace measures how much a news article depends on the press release it was written from. Given a news article, it ranks candidate press releases with **BM25** to find the likely source, scores each article paragraph against that release with **TF-IDF cosine similarity** to show which parts were copied, paraphrased or written independently, and presents the result in a **side-by-side highlighting interface**.

This document covers how to use the software (sections 2 to 4) and how it is implemented (sections 5 to 9). Field-level data formats and the labeling methodology are documented in more detail in [data/README.md](data/README.md), [labeling/README.md](labeling/README.md) and [labeling/HANDOFF.md](labeling/HANDOFF.md).

## Contents

1. [Overview](#1-overview)
2. [Installation](#2-installation)
3. [Usage: the interface](#3-usage-the-interface)
4. [Usage: scoring, evaluation and the data pipelines](#4-usage-scoring-evaluation-and-the-data-pipelines)
5. [Architecture](#5-architecture)
6. [Implementation: data collection](#6-implementation-data-collection)
7. [Implementation: labeled evaluation set](#7-implementation-labeled-evaluation-set)
8. [Implementation: preprocessing and scoring](#8-implementation-preprocessing-and-scoring)
9. [Implementation: evaluation](#9-implementation-evaluation)
10. [Implementation: the interface](#10-implementation-the-interface)
11. [Results](#11-results)
12. [Module reference](#12-module-reference)
13. [Limitations and known issues](#13-limitations-and-known-issues)

---

## 1. Overview

Many news stories are built from corporate and government press releases. PressTrace answers three questions for a given article:

| Question | Technique | Code |
|---|---|---|
| Which press release was this article written from? | BM25 ranking of all releases, with the article as the query | `score_releases` in [evaluate.py](labeling/presstrace_data/evaluate.py) |
| Which paragraphs came from the release? | TF-IDF cosine similarity between article and release paragraphs | `passage_similarities`, `score_passages` in [evaluate.py](labeling/presstrace_data/evaluate.py) |
| How do outlets and event types differ? | Aggregation of labels and scores; log-odds term comparison | [ui/pages/2_Outlets.py](ui/pages/2_Outlets.py) |

The repository contains three parts that run independently:

| Folder | Purpose | Needs network / API keys |
|---|---|---|
| [`data/`](data/) | Collects press releases and the news articles written about them | Yes (NewsAPI key, local Ollama model) |
| [`labeling/`](labeling/) | Builds the labeled evaluation set, implements the scoring algorithms, computes metrics | Only to collect or label new data |
| [`ui/`](ui/) | Streamlit interface over the committed data and scores | No |

All data needed to run the interface and the evaluation is committed to the repository, so neither requires API keys or network access.

### Dataset at a glance

| | Count |
|---|---|
| Press releases | 258 (213 PR Newswire, 25 SEC, 20 FDA) |
| News articles | 620, from 230 outlets |
| Labeled article–release pairs | 5,766 (620 true sources, 5,146 look-alike releases) |
| Labeled article paragraphs | 11,390 (TypeSafe Jev), 10,942 (OpenAI Decisions) |
| Precomputed BM25 scores | 159,960 (every article × every release), in `data/scores.zip` |

---

## 2. Installation

Requirements: Python 3 (tested with Python 3.13 on macOS) and `git`.

```bash
git clone https://github.com/DevashishKhatavkar/CS410-PressTrace.git
cd CS410-PressTrace
python3 -m venv .venv
source .venv/bin/activate
```

Install the dependencies for the part you want to run. Each part has its own requirements file:

| To run | Command |
|---|---|
| Interface | `pip install -r ui/requirements.txt` |
| Scoring and evaluation | `pip install -r labeling/requirements.txt` |
| Data collection | `pip install -r data/requirements.txt` |
| Everything | `pip install -r ui/requirements.txt -r labeling/requirements.txt -r data/requirements.txt` |

API keys are needed only to collect or label new data. Copy the template and fill in the keys you need:

```bash
cp .env.example .env
```

| Variable | Used by | Purpose |
|---|---|---|
| `NEWSAPI_KEY` | `data/scripts/` | Release and article search ([newsapi.org](https://newsapi.org), free tier) |
| `OLLAMA_MODEL` | `data/scripts/` | Local model for tagging and verification (default `qwen3.8:latest`) |
| `OPENAI_API_KEY` | `labeling/` | OpenAI Decisions API labeler |
| `TYPESAFE_API_KEY` | `labeling/` | TypeSafe Jev labeler |

`.env` is listed in `.gitignore` and must never be committed.

---

## 3. Usage: the interface

From the repository root:

```bash
streamlit run ui/app.py
```

The app opens at <http://localhost:8501>. The first load takes a few seconds while the data and `data/scores.zip` are read; after that the data is cached. Nothing needs to be unzipped or precomputed.

### Home

A short description of the project and the pages.

### Compare

Shows one press release and one news article side by side.

1. In the sidebar, choose an **event type** (or "All"), then a **press release**, then a **news article** written from it. Articles are sorted by dependence, highest first.
2. The score panel at the top shows:
   - **Dependence**: the labeled 0–3 score (3 = mainly based on the release, 0 = unrelated).
   - **BM25 rank**: where BM25 ranked this release among all 258 for this article. `#1` means BM25 found the correct source; `>10` means it was outside the top 10.
   - **Copied / Paraphrased / Original**: share of the article's paragraphs with each label.
3. Article paragraphs (right) are colored **red** for copied, **yellow** for paraphrased and uncolored for original. Each is tagged, for example `A2 · copied · from R5`. The release paragraphs they came from (left) are highlighted in the matching color and tagged `R5 · used in A2`.
4. Tick **Show algorithm details (TF-IDF)** to show, under each article paragraph, its TF-IDF similarity to the closest release paragraph and the stemmed terms they share.
5. The chart at the bottom plots the TF-IDF similarity of each article paragraph, colored by its label. If the scoring works, copied paragraphs should have the tallest bars and original paragraphs the shortest.

### Outlets

Patterns across the whole dataset. Use the sidebar to filter by event type and to set the minimum number of articles an outlet needs to be shown.

- Headline numbers: articles, outlets, average dependence.
- Average dependence by outlet (top 20) and by event type.
- Distribution of the 0–3 dependence scores.
- Leaderboards: outlets that copy the most, and outlets that add the most original reporting.
- A table comparing labels with BM25 by outlet (median BM25 rank of the labeled source, share ranked first).
- **Terms each outlet introduces**: pick an outlet to see which words appear much more often in its articles than in the releases they were based on, and which release words it drops (log-odds, section 10).

---

## 4. Usage: scoring, evaluation and the data pipelines

All `labeling/` commands run from the `labeling/` folder as Python modules:

```bash
cd labeling
```

### 4.1 Evaluate the scoring algorithms

No API keys needed.

```bash
python -m presstrace_data.evaluate linking  typesafe-jev:jev-latest   # BM25 source matching
python -m presstrace_data.evaluate passages typesafe-jev:jev-latest   # TF-IDF paragraph scoring
python -m presstrace_data.evaluate qrels    typesafe-jev:jev-latest   # writes data/qrels.txt (TREC format)
```

The second argument selects the labeler whose labels are treated as ground truth. Use `openai-decisions:gpt-6-luna` for the other labeler, or omit it to use all labels. `linking` takes under a minute on a laptop (it scores all 258 releases for every article); `passages` takes about 15 seconds.

### 4.2 Recompute the scores the interface reads

```bash
python -m presstrace_data.evaluate scores                # writes ../data/scores.jsonl (~170 MB)
cd ../data && zip scores.zip scores.jsonl && rm scores.jsonl
```

`scores.jsonl` is gitignored because of its size; the interface reads the zipped copy directly. Rerun this after changing `score_releases`, `passage_similarities` or the dataset.

### 4.3 Use the scorers from Python

```python
from presstrace_data.evaluate import score_releases, score_passages
from presstrace_data.preprocess import paragraphs

scores = score_releases(article_text, [release_a, release_b, release_c])  # one BM25 score per release
best = scores.argmax()

para_scores = score_passages(paragraphs(article_text), paragraphs(release_b))  # one score per article paragraph
```

Always split text with `paragraphs()`; the paragraph indices in the labels come from the same function.

### 4.4 Rebuild or extend the labeled set

Requires `OPENAI_API_KEY` and/or `TYPESAFE_API_KEY`. Each step appends to its output file and skips work already done, so any step can be stopped and rerun.

```bash
python -m presstrace_data.collect_releases --prn-pages 30 45 --max 40   # releases: PR Newswire + SEC + FDA
python -m presstrace_data.find_articles --target 50 --per-release 4     # articles via Bing News RSS
python -m presstrace_data.import_github                                 # merge in ../data
python -m presstrace_data.pool_candidates                               # add look-alike releases per article
python -m presstrace_data.label_llm                                     # label with both backends
python -m presstrace_data.compare                                       # agreement between the labelers
python -m presstrace_data.label_unjudged --k 10                         # queue unlabeled pairs in BM25's top 10
python -m presstrace_data.label_llm                                     # label those
python -m presstrace_data.review export --n 100                         # optional: blind human check
python -m presstrace_data.review agree
python -m presstrace_data.report --n 20                                 # regenerate SAMPLE.md
```

`label_llm` accepts `--backend openai|jev|both` (default `both`) and `--limit N` for a trial run.

### 4.5 Rebuild the source dataset in `data/`

Requires `NEWSAPI_KEY` and a local [Ollama](https://ollama.com) model with structured-output and thinking support (`ollama pull <model>`, then set `OLLAMA_MODEL`). Run from `data/scripts/`:

```bash
cd data/scripts
python fetch_releases.py --from 2026-09-13 --to 2026-10-12 --pages 4
python tag_releases.py
python find_coverage.py
python scrape_text.py
python verify_pairs.py
python build_dataset.py
```

NewsAPI's free tier allows 100 requests per day and only returns the last ~30 days, so a full run spans several days. See [data/README.md](data/README.md) for options and costs per step.

---

## 5. Architecture

```mermaid
flowchart LR
    subgraph data["data/ (source dataset)"]
        A1[NewsAPI: PR Newswire releases] --> A2[Ollama: tag org, event type, query]
        A2 --> A3[NewsAPI: coverage search]
        A3 --> A4[trafilatura: full text]
        A4 --> A5[Ollama: verify same event]
        A5 --> A6[(releases.jsonl<br/>articles.jsonl)]
    end
    subgraph labeling["labeling/ (evaluation set + scoring)"]
        B1[PR Newswire, SEC, FDA<br/>+ Bing News articles] --> B2[(releases, articles,<br/>candidates)]
        A6 -->|import_github| B2
        B2 -->|pool_candidates| B3[look-alike pairs]
        B3 -->|label_llm| B4[(pair_labels<br/>passage_labels)]
        B2 --> P[preprocess.py<br/>tokenize, Corpus]
        P --> S[evaluate.py<br/>BM25 + TF-IDF]
        B4 --> E[evaluate.py<br/>Recall, MAP, nDCG]
        S --> E
        S -->|scores| Z[(data/scores.zip)]
    end
    subgraph ui["ui/ (Streamlit)"]
        B2 --> U[data.py loaders]
        B4 --> U
        Z --> U
        U --> C[Compare page]
        U --> O[Outlets page]
    end
```

### Repository layout

```
CS410-PressTrace/
├── README.md                    project summary and quick start
├── DOCUMENTATION.md             this file
├── .env.example                 API key template
├── data/                        source dataset (NewsAPI + local LLM)
│   ├── releases.jsonl           176 releases
│   ├── articles.jsonl           564 articles, each with its source release_id
│   ├── scores.zip               BM25 + TF-IDF output for the interface
│   └── scripts/                 collection pipeline (section 6.1)
├── labeling/                    evaluation set, scoring and metrics
│   ├── presstrace_data/         Python package (sections 7 to 9)
│   ├── data/                    merged corpus, candidate pairs, labels, qrels
│   ├── README.md, HANDOFF.md    labeling methodology
│   └── SAMPLE.md                20 labeled pairs, generated by report.py
└── ui/                          Streamlit interface (section 10)
    ├── app.py                   entry point and navigation
    ├── data.py                  cached data loaders
    └── pages/                   Compare and Outlets pages
```

### Shared conventions

- **Storage**: every dataset is JSON Lines (one JSON object per line, UTF-8). Pipeline steps append and skip records already present, which makes every step resumable.
- **IDs**: `rel_` or `art_` followed by the first 12 hex characters of the SHA-1 of the URL. The same scheme is used in `data/` and `labeling/`, so records line up across folders and re-importing never creates duplicates.
- **Paragraphs**: the unit of labeling and passage scoring. `paragraphs(text)` in [common.py](labeling/presstrace_data/common.py) splits on line breaks and drops fragments shorter than 40 characters. The interface keeps an identical copy in [ui/data.py](ui/data.py); the two must stay the same or highlighting will not line up with the labels.

---

## 6. Implementation: data collection

### 6.1 `data/scripts/` (NewsAPI + local LLM)

Releases are collected first, then coverage is searched for each release, so every article arrives with a known source release.

| Step | Script | Implementation |
|---|---|---|
| 1 | `fetch_releases.py` | Queries NewsAPI `/v2/everything` restricted to `prnewswire.com`, 100 results per request, one day at a time. `--pages N` walks further back within a day by moving the `to` timestamp to the oldest release already saved. |
| 2 | `tag_releases.py` | Sends each title and summary to the local Ollama model with a JSON schema; returns `org`, `event_type` (13 categories), `newsworthy` and a NewsAPI `search_query`. About 10% of releases are tagged newsworthy. |
| 3 | `find_coverage.py` | Batches same-day releases into one OR query (500-character limit, ~10 releases per request) over a window from 1 day before to 3 days after the release. Each returned article is assigned to the release whose query terms appear most often in its title, description and snippet. Releases are only searched once they are at least 5 days old. |
| 4 | `scrape_text.py` | Downloads full text with trafilatura (NewsAPI returns only ~200 characters), 8 threads. |
| 5 | `verify_pairs.py` | Asks the local model, with reasoning enabled, whether the article reports on the same announcement as the release. This removes stories about other announcements from the same company. |
| 6 | `build_dataset.py` | Writes `releases.jsonl` and `articles.jsonl` from confirmed pairs. An article confirmed for several releases is kept only under the first; http and https copies of a page are merged. |

Shared helpers are in [data/scripts/common.py](data/scripts/common.py): JSONL I/O with atomic rewrites, the NewsAPI client (stops on quota or key errors), and an Ollama client that retries dropped requests.

### 6.2 `labeling/` collection (PR Newswire, SEC, FDA, Bing News)

A second, independent source of data, so that the evaluation does not depend on one collection method.

- [collect_releases.py](labeling/presstrace_data/collect_releases.py) scrapes PR Newswire listing pages and keeps only releases from public companies (a NYSE/Nasdaq ticker in the body), since those are the ones outlets cover. It also reads the SEC and FDA press-release RSS feeds. The organization is extracted from the PR Newswire dateline with a regular expression.
- [find_articles.py](labeling/presstrace_data/find_articles.py) searches Bing News RSS with the release title (falling back to organization + content words when there are fewer than 3 hits), keeps articles published from 1 day before to 14 days after the release, skips wire-service domains, and flags known reprint sites (`is_wire_reprint`).
- [import_github.py](labeling/presstrace_data/import_github.py) converts `data/releases.jsonl` and `data/articles.jsonl` into the labeling schema and adds each true pair to `candidates.jsonl`.

---

## 7. Implementation: labeled evaluation set

The scoring algorithms are evaluated against labels produced by two decision models. The full rationale is in [labeling/HANDOFF.md](labeling/HANDOFF.md); this section summarizes the implementation.

### 7.1 Candidate pooling ([pool_candidates.py](labeling/presstrace_data/pool_candidates.py))

Labeling only each article's true source would make retrieval trivially easy. Each article is therefore also paired with releases that look related, chosen by four independent methods so that the labels do not favour any one ranker, including ours (TREC-style pooling):

| Method | Selection | Pairs |
|---|---|---|
| `same_org` | Up to 3 other releases from the same organization, closest in date | 382 |
| `same_type_week` | Up to 3 releases of the same event type within ±3 days | 1,309 |
| `tfidf` | Top 5 by scikit-learn TF-IDF cosine | 3,100 |
| `bm25_lib` | Top 5 by the `rank_bm25` library (not our implementation) | 3,101 |

The union is 5,146 look-alike pairs, about 8 per article. [label_unjudged.py](labeling/presstrace_data/label_unjudged.py) later queues any release our BM25 ranks in its top 10 that no method surfaced, so the ranker is never penalised for an unlabeled pair.

### 7.2 Labeling ([label_llm.py](labeling/presstrace_data/label_llm.py))

Each pair is sent to a decision model that returns a typed answer with probabilities rather than free text. The input is the release and the article, both split into numbered paragraphs. Questions are defined once and translated to each backend:

| Backend class | API | Model |
|---|---|---|
| `OpenAIDecisions` | OpenAI Decisions API (`client.decisions.create`) | `gpt-6-luna` |
| `Jev` | TypeSafe (`TypeSafeClient.system_one`) | `jev-latest` |

For each pair:

1. **Pair label.** `relevance`, a score over four levels (0 unrelated, 1 same topic only, 2 one significant source, 3 mainly based on it). The model returns a continuous probability-weighted score (for example 2.16) and the probability of each level. A yes/no `wire_reprint` question is asked at the same time.
2. **Paragraph labels**, only when relevance ≥ 1.5: one choice question per article paragraph, `copied`, `paraphrased` or `original`. Articles are capped at 60 paragraphs.
3. **Source alignment**, best effort: for each copied or paraphrased paragraph, which release paragraph it came from (`release_paras`). The options are limited to the 20 release paragraphs with the most word overlap, because both APIs cap a choice at 255 options.

Requests run on 8 worker threads; all file writes happen on the main thread. Questions are sent in chunks (25 per request for OpenAI, 15 for Jev) to stay within request limits.

Outputs: `labeling/data/labels/pair_labels.jsonl` and `passage_labels.jsonl`, one row per labeler, so both labelers' labels sit side by side.

### 7.3 Label quality ([compare.py](labeling/presstrace_data/compare.py), [review.py](labeling/presstrace_data/review.py))

`compare.py` measures agreement between the two labelers on the pairs both labeled: relevance grade agreement 90% (quadratic weighted kappa 0.92) and paragraph label agreement 89% (Cohen's kappa 0.79). Disagreements are written to `labels/disagreements.csv`. `review.py` exports a blind sample for a human to label and reports each labeler's kappa against the human labels.

---

## 8. Implementation: preprocessing and scoring

### 8.1 Preprocessing ([preprocess.py](labeling/presstrace_data/preprocess.py))

Article and release text go through the same function, because stemming or stopwording one side differently from the other silently breaks term matching.

`tokenize(text, stem=True, ngram_range=(1, 1))`:

1. Lowercase and extract tokens with `[a-z0-9]+(?:'[a-z]+)?`; strip possessives (`'s`).
2. Remove stopwords: NLTK's English list (inlined, so no corpus download is needed) plus wire-service boilerplate such as `prnewswire`, `announced`, `forward`, `looking`, `statements`, `inc` and `said`, which would otherwise create false overlap between unrelated releases. Single-character tokens are dropped.
3. Porter-stem (NLTK `PorterStemmer`).
4. Optionally add n-grams (word n-grams joined by a space).

Results are memoised with `functools.lru_cache`, since the same release text is tokenized once per query.

`build_corpus(doc_ids, texts, stem, ngram_range)` returns a `Corpus`:

| Field | Content |
|---|---|
| `vocab` | term → column index |
| `matrix` | `scipy.sparse.csr_matrix` of raw term counts, documents × terms |
| `doc_lengths`, `avg_doc_length` | tokens per document and their mean (for BM25 length normalization) |
| `doc_freq` | number of documents containing each term (property) |

`Corpus.vectorize(text)` projects a new text onto the corpus vocabulary using the corpus's own `stem` and `ngram_range`, so a query can never be tokenized differently from the corpus it is scored against. Terms not in the vocabulary are ignored.

### 8.2 BM25 source matching (`score_releases`)

The query is the article (title + body); the documents are all releases (title + body). Both are stemmed and tokenized into unigrams and bigrams. For each release *d* and query *q*:

$$
\text{score}(q, d) = \sum_{t \in q} c(t, q) \cdot \text{IDF}(t) \cdot \frac{c(t, d)\,(k_1 + 1)}{c(t, d) + k_1\left(1 - b + b \cdot \frac{|d|}{\text{avgdl}}\right)}
$$

$$
\text{IDF}(t) = \ln\left(1 + \frac{N - \text{df}(t) + 0.5}{\text{df}(t) + 0.5}\right)
$$

- *c(t, q)*, *c(t, d)*: count of term *t* in the query and the release. Query term frequency is used linearly, so terms the article repeats weigh more.
- *N*: number of releases; df(*t*): releases containing *t*; |*d*|: release length in tokens; avgdl: mean release length.
- *k₁* = 1.5, *b* = 0.75 (keyword arguments of `score_releases`).
- The `1 +` inside the logarithm (the Lucene variant) keeps IDF positive for terms that occur in more than half of the releases.

The function returns one score per release in the input order; ranking is `np.argsort(-scores)`. It is implemented directly with NumPy over the `Corpus` term-count matrix rather than with a library, so that the evaluation set's `bm25_lib` pool (from `rank_bm25`) is an independent method.

### 8.3 TF-IDF passage scoring (`passage_similarities`, `score_passages`)

For one article–release pair, every article paragraph and every release paragraph is treated as a document in a small corpus (stemmed unigrams and bigrams). Each paragraph becomes a vector of

$$
w(t, p) = c(t, p) \cdot \left(\ln\frac{N + 1}{\text{df}(t) + 1} + 1\right)
$$

where *N* is the number of paragraphs in the pair, then L2-normalised. `passage_similarities` returns the cosine-similarity matrix (article paragraphs × release paragraphs). `score_passages` takes the row maximum: each article paragraph's similarity to its closest release paragraph. A score near 1 indicates copied text and a score near 0 indicates original content.

Computing IDF within the pair, rather than over the whole collection, makes terms that are common across this release and article (for example the company name) weigh less, so the score reflects shared wording more than shared topic.

### 8.4 Match evidence for the interface (`write_scores`)

`python -m presstrace_data.evaluate scores` scores every article against every release with BM25 and writes one row per pair to `data/scores.jsonl`:

```json
{"article_id": "art_…", "release_id": "rel_…", "score": 3314.2, "rank": 1,
 "matches": [{"article_paragraph_idx": 0, "article_paragraph": "…",
              "release_paragraph_idx": 0, "release_paragraph": "…",
              "score": 1.0, "overlap_terms": ["batteri", "drone", "…"],
              "overlap_sentences": [{"release_sentence": "…", "overlap_terms": ["…"]}]}]}
```

`matches` is computed only for the 10 highest-ranked releases per article, to keep the file manageable. For each article paragraph it records the closest release paragraph (by TF-IDF cosine), the similarity, the shared stemmed terms, and the release sentences that share terms with the paragraph. Note that here paragraphs are split from title + body, while the labels split the body only, so paragraph indices differ by one between the two files; the interface matches them by text instead (section 10).

---

## 9. Implementation: evaluation

[evaluate.py](labeling/presstrace_data/evaluate.py) compares the scorers against the labels of one labeler.

### 9.1 Source matching (`evaluate linking`)

For each article with at least one release graded ≥ 2, all 258 releases are ranked by `score_releases`. Releases without a label for that article count as grade 0.

| Metric | Relevance used | Implementation |
|---|---|---|
| Recall@1/3/5/10 | binary: grade ≥ 2 | share of relevant releases in the top *k* |
| MAP | binary | `sklearn.metrics.average_precision_score` per article, averaged |
| MRR | binary | 1 / rank of the first relevant release |
| nDCG@10, graded | grades 0/1/2/3 | `sklearn.metrics.ndcg_score` |
| nDCG@10, continuous | raw 0–3 model score | `ndcg_score` with continuous gains |
| Spearman | raw 0–3 model score | correlation between BM25 score and label score over all judged pairs |
| judged@10 | | share of the top 10 that has a label; should be close to 1 |

### 9.2 Passage scoring (`evaluate passages`)

For each pair graded ≥ 2 that has paragraph labels, the article paragraphs are scored with `score_passages` against the release paragraphs.

| Metric | Relevance used |
|---|---|
| Per-article AP | binary: copied or paraphrased vs original |
| Per-article nDCG | gains copied = 2, paraphrased = 1, original = 0 |
| Pooled AP | binary, all paragraphs of all pairs together |

### 9.3 TREC qrels (`evaluate qrels`)

Writes `labeling/data/qrels.txt` in TREC format (`article_id 0 release_id grade`) so the labels can be used with standard tools such as `trec_eval`.

---

## 10. Implementation: the interface

The interface is a [Streamlit](https://streamlit.io) app with [Plotly](https://plotly.com/python/) charts. It only reads committed files; it does not import the `labeling` package, so it runs without the scraping and labeling dependencies.

### 10.1 Navigation ([ui/app.py](ui/app.py))

`st.navigation` registers the Home page and the two page scripts with display names. A new page must be added to the `pages` list there.

### 10.2 Data loading ([ui/data.py](ui/data.py))

Every loader is wrapped in `st.cache_data`, so files are read once per session.

| Function | Returns |
|---|---|
| `load_releases()` | Releases from `labeling/data/releases.jsonl`, with `event_type` filled in from `data/releases.jsonl` (82 releases have none and show as "unknown") |
| `load_articles()` | Articles from `labeling/data/articles.jsonl` |
| `load_pair_labels()`, `load_passage_labels()` | Labels from the primary labeler only (`LABELER = "typesafe-jev:jev-latest"`), because Jev labeled every pair and mixing labelers would show each paragraph twice |
| `load_scores()` | Rows from `scores.jsonl`, streamed directly from `data/scores.zip`, keeping only ranks ≤ 10 |
| `load_article_summary()` | One row per article: the release with the highest labeled relevance score, its dependence score, the share of copied/paraphrased/original paragraphs, and that release's BM25 rank and score |
| `paragraph_view(article_id, release_id)` | The labeled paragraphs of one pair, with the TF-IDF match, similarity and shared terms attached |

`paragraph_view` joins labels and scores by normalised paragraph text (`norm()`: lowercase, non-alphanumerics collapsed), not by index, because of the one-paragraph offset described in section 8.4.

### 10.3 Compare page ([ui/pages/1_Compare.py](ui/pages/1_Compare.py))

- The sidebar filters `load_article_summary()` down to one event type, release and article.
- Each article paragraph is rendered as an HTML box colored by its label. Text is escaped with `html.escape`, so markup inside scraped articles cannot break the page. Colors are semi-transparent so they work in light and dark themes.
- The release side uses the labels' `release_paras` field: each release paragraph takes the strongest label of any article paragraph that points at it (copied > paraphrased > original) and lists those article paragraphs.
- The bar chart plots `score_similarity` per article paragraph colored by label. It is shown only when the release is in BM25's top 10 for the article, since evidence is not exported for lower ranks.

### 10.4 Outlets page ([ui/pages/2_Outlets.py](ui/pages/2_Outlets.py))

Aggregates `load_article_summary()` by outlet and event type with pandas. The "terms each outlet introduces" table compares word counts in an outlet's articles (*y*₁, total *n*₁) with word counts in the releases they were based on (*y*₂, total *n*₂), using the log-odds ratio with a uniform prior *α*₀ = 0.5 over the vocabulary *V*:

$$
\delta_w = \ln\frac{y_1 + \alpha_0}{n_1 + \alpha_0|V| - y_1 - \alpha_0} - \ln\frac{y_2 + \alpha_0}{n_2 + \alpha_0|V| - y_2 - \alpha_0},
\qquad
z_w = \frac{\delta_w}{\sqrt{\frac{1}{y_1 + \alpha_0} + \frac{1}{y_2 + \alpha_0}}}
$$

Words with the highest *z* are added by the outlet; words with the lowest *z* appear in the releases but are dropped by the outlet.

---

## 11. Results

Measured with the current implementation (section 8) using the commands in section 4.1. Each column treats one labeler's labels as ground truth.

### BM25 source matching

| Metric | Jev labels | OpenAI labels |
|---|---|---|
| Articles evaluated | 569 | 487 |
| Recall@1 | 0.946 | 0.967 |
| Recall@3 | 0.985 | 0.991 |
| Recall@5 | 0.999 | 0.999 |
| Recall@10 | 1.000 | 1.000 |
| MAP | 0.984 | 0.986 |
| MRR | 0.989 | 0.989 |
| nDCG@10, graded | 0.980 | 0.993 |
| nDCG@10, continuous | 0.978 | 0.992 |
| Spearman (BM25 score vs label score) | 0.578 | 0.558 |
| judged@10 | 0.654 | 0.579 |

Articles are evaluated only if at least one release is graded ≥ 2 for them, which is why fewer than 620 appear. For about 95% of articles, BM25 ranks a relevant release first among 258, and every relevant release is within the top 10. For comparison, the earlier placeholder BM25 (stemmed unigrams only, each query term counted once) was reported at Recall@1 0.89, MAP 0.94 and nDCG@10 0.93 on the Jev labels ([labeling/README.md](labeling/README.md)); adding bigrams and query term frequency accounts for the difference.

judged@10 is below 1 because `label_unjudged` has not been run for the final ranker. Unlabeled releases count as non-relevant, so the binary metrics above are, if anything, slightly pessimistic.

### TF-IDF passage scoring

| Metric | Jev labels | OpenAI labels |
|---|---|---|
| Pairs scored | 558 | 491 |
| Paragraphs (copied / paraphrased / original) | 1,390 / 2,276 / 7,724 | 1,731 / 1,846 / 7,365 |
| Per-article AP (derived vs original) | 0.860 | 0.881 |
| Per-article nDCG (copied > paraphrased > original) | 0.918 | 0.932 |
| Pooled AP | 0.888 | 0.908 |

Mean TF-IDF similarity per label (Jev, pairs graded ≥ 2): copied 0.75, paraphrased 0.22, original 0.07. Copied paragraphs separate cleanly from original ones (ROC AUC 0.995) and from paraphrased ones (0.954). Paraphrased versus original is the hardest distinction (0.887), since paraphrasing changes the wording that TF-IDF relies on.

### Across the dataset

Over all 620 articles, the average labeled dependence on the source release is 2.32 on the 0–3 scale (shown on the Outlets page). About 12% of labeled article paragraphs are copied, 20% paraphrased and 68% original (Jev labels).

---

## 12. Module reference

### `labeling/presstrace_data/`

| Module | Entry point | Key functions |
|---|---|---|
| `common.py` | (library) | `paragraphs`, `read_jsonl`, `append_jsonl`, `write_jsonl`, `doc_id`, `extract_text`, `is_english`, `get`, `RateLimiter`; file path constants; loads `.env` |
| `preprocess.py` | (library) | `tokenize`, `build_corpus`, `Corpus` (`vectorize`, `doc_freq`, `n_docs`), `STOP` |
| `evaluate.py` | `python -m presstrace_data.evaluate {qrels,linking,passages,scores}` | `score_releases`, `passage_similarities`, `score_passages`, `write_scores`, `eval_linking`, `eval_passages`, `write_qrels`, `load_qrels` |
| `collect_releases.py` | `--prn-pages A B --max N --no-gov` | `fetch_release`, `prn_listing` |
| `find_articles.py` | `--target N --per-release N` | `bing_search`, `title_query`, `short_query`, `parse_date` |
| `import_github.py` | `--repo PATH` | converts `data/` into the labeling schema |
| `pool_candidates.py` | `--k N` | adds look-alike pairs (section 7.1) |
| `label_llm.py` | `--backend {openai,jev,both} --limit N` | `label_pair`, `OpenAIDecisions`, `Jev`, `write_labels` |
| `label_unjudged.py` | `--k N` or `--run FILE` | `top_k_from_scorer`, `top_k_from_run` |
| `compare.py` | (no options) | labeler agreement, `disagreements.csv` |
| `review.py` | `{export,agree} --n N --seed S` | `export`, `agree`, `read_human` |
| `report.py` | `--n N` | writes `SAMPLE.md` |

### `data/scripts/`

| Script | Options |
|---|---|
| `fetch_releases.py` | `--from DATE --to DATE [--pages N] [--q QUERY]` |
| `tag_releases.py` | `[--limit N]` |
| `find_coverage.py` | `[--max-requests N]` |
| `scrape_text.py` | `[--workers N]` |
| `verify_pairs.py` | `[--limit N]` |
| `build_dataset.py` | (none) |

### `ui/`

| File | Content |
|---|---|
| `app.py` | page config, Home page, `st.navigation` |
| `data.py` | cached loaders (section 10.2), `paragraphs`, `norm` |
| `pages/1_Compare.py` | Compare page |
| `pages/2_Outlets.py` | Outlets page |

---

## 13. Limitations and known issues

- **Labels are model-generated.** Both labelers are language models and agree with each other closely, but the planned 100-paragraph human check (`review.py`) has not been completed, so the labels have not been validated against human judgment.
- **OpenAI labels are incomplete.** 853 pairs were not labeled by the OpenAI backend after the account ran out of credits. Jev covers all 5,766 pairs and is the default ground truth.
- **Source links in `data/` are model-verified.** Each article's `release_id` was confirmed by a local model, not by hand.
- **Coverage bias.** NewsAPI and Bing News favour large consumer brands and do not index every outlet. NewsAPI's free tier also limits searches to the last ~30 days.
- **Wire reprints.** 23 articles are flagged `is_wire_reprint` (sites that republish releases verbatim). They are kept in the data and will naturally score as fully copied.
- **`event_type` is missing for 82 releases** (those collected in `labeling/`) and shows as "unknown" in the interface. Model-assigned event types are sometimes wrong.
- **BM25 scoring is not optimised for scale.** `score_releases` rebuilds the release corpus and converts it to a dense matrix on every call. This is fast enough for 258 releases but would need a precomputed sparse index for a much larger collection.
- **Paragraph evidence only for the top 10.** The interface shows TF-IDF details only when the labeled release is among BM25's top 10 for the article.
- **Duplicate paragraph splitter.** `ui/data.py` copies `paragraphs()` from `labeling/presstrace_data/common.py`; the two must be changed together.
