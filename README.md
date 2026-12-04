# PressTrace

CS 410 Text Information Systems, University of Illinois Urbana-Champaign, Fall 2026.

## Link to Video Presentation
https://mediaspace.illinois.edu/media/t/1_mgpax2ln

## Link to TextData Post
https://textdata.org/submissions/6ac310b2a8567d79c2f6d979

## Overview - Devashish

PressTrace measures how much a news article depends on the press release it was written from. Given an article, it ranks candidate releases with **BM25** to find the likely source, scores each article paragraph against that release with **TF-IDF cosine similarity** to show what was copied, paraphrased or written independently, and shows the result in a **side-by-side highlighting interface**.

| Question | Technique | Code |
|---|---|---|
| Which release was this article written from? | BM25, article as the query | `score_releases` in [evaluate.py](labeling/presstrace_data/evaluate.py) |
| Which paragraphs came from it? | TF-IDF cosine, article vs. release paragraphs | `passage_similarities`, `score_passages` in [evaluate.py](labeling/presstrace_data/evaluate.py) |
| How do outlets and event types differ? | Aggregated labels and scores; log-odds terms | [ui/pages/2_Outlets.py](ui/pages/2_Outlets.py) |

Three parts run independently:

| Folder | Purpose | Needs keys/network |
|---|---|---|
| [`data/`](data/) | Collect releases and the articles written about them | Yes (NewsAPI, local Ollama) |
| [`labeling/`](labeling/) | Labeled evaluation set, scoring algorithms, metrics | Only to collect or label new data |
| [`ui/`](ui/) | Streamlit interface over committed data | No |

| Dataset at a glance | |
|---|---|
| Press releases | 258 (213 PR Newswire, 25 SEC, 20 FDA) |
| News articles | 620 from 230 outlets |
| Labeled article–release pairs | 5,766 (620 true sources, 5,146 look-alikes) |
| Labeled paragraphs | 11,390 (TypeSafe Jev), 10,942 (OpenAI Decisions) |
| Precomputed BM25 scores | 159,960 (every article × every release) in `data/scores.zip` |

## Installation - Devashish

Requires Python 3 (tested on 3.13) and `git`.

```bash
git clone https://github.com/DevashishKhatavkar/CS410-PressTrace.git
cd CS410-PressTrace
python3 -m venv .venv && source .venv/bin/activate
pip install -r ui/requirements.txt          # interface
pip install -r labeling/requirements.txt    # scoring and evaluation
pip install -r data/requirements.txt        # data collection
cp .env.example .env                        # only needed to collect or label data
```

| Variable | Used by | Purpose |
|---|---|---|
| `NEWSAPI_KEY` | `data/scripts/` | Release and article search (free tier) |
| `OLLAMA_MODEL` | `data/scripts/` | Local model for tagging and verification |
| `OPENAI_API_KEY` | `labeling/` | OpenAI Decisions labeler |
| `TYPESAFE_API_KEY` | `labeling/` | TypeSafe Jev labeler |

`.env` is gitignored; never commit it.

## Architecture - Vistrit

```mermaid
flowchart LR
    subgraph data["data/ (source dataset)"]
        A1[NewsAPI: PR Newswire] --> A2[Ollama: tag] --> A3[NewsAPI: coverage]
        A3 --> A4[trafilatura: text] --> A5[Ollama: verify] --> A6[(releases, articles)]
    end
    subgraph labeling["labeling/"]
        B1[PRN, SEC, FDA + Bing News] --> B2[(releases, articles, candidates)]
        A6 -->|import_github| B2
        B2 -->|pool_candidates| B3[look-alike pairs] -->|label_llm| B4[(pair + passage labels)]
        B2 --> P[preprocess.py] --> S[evaluate.py: BM25 + TF-IDF]
        B4 --> E[Recall, MAP, nDCG]
        S --> E
        S -->|scores| Z[(data/scores.zip)]
    end
    subgraph ui["ui/ (Streamlit)"]
        B2 --> U[data.py]
        B4 --> U
        Z --> U --> C[Compare]
        U --> O[Outlets]
    end
```

```
CS410-PressTrace/
├── data/        source dataset: releases.jsonl, articles.jsonl, scores.zip, scripts/
├── labeling/    presstrace_data/ package, data/ (corpus, candidates, labels, qrels), SAMPLE.md
└── ui/          app.py, data.py, live.py, pages/
```

Conventions shared by all parts:

- **Storage:** JSON Lines, UTF-8. Pipeline steps append and skip finished records, so every step is resumable.
- **IDs:** `rel_` / `art_` + first 12 hex chars of the SHA-1 of the URL, identical in `data/` and `labeling/`.
- **Paragraphs:** the unit of labeling and passage scoring. `paragraphs(text)` in [common.py](labeling/presstrace_data/common.py) splits on line breaks and drops fragments under 40 characters. `ui/data.py` keeps an identical copy; the two must stay in sync or highlighting won't line up with labels.

## Implementation: data collection - Vistrit

**`data/scripts/`** (NewsAPI + local LLM). Releases are collected first, then coverage is searched for each, so every article has a known source release.

| Script | What it does |
|---|---|
| `fetch_releases.py` | NewsAPI `/v2/everything` limited to prnewswire.com, 100 per request, one day at a time |
| `tag_releases.py` | Local model extracts `org`, `event_type`, a newsworthy flag and a search query (~10% newsworthy) |
| `find_coverage.py` | Searches from 1 day before to 3 days after each newsworthy release, batching same-day releases into one query; only releases at least 5 days old |
| `scrape_text.py` | Full text via trafilatura (NewsAPI returns ~200 chars) |
| `verify_pairs.py` | Local model checks the article covers that specific announcement |
| `build_dataset.py` | Writes `releases.jsonl` and `articles.jsonl` from confirmed pairs |

**`labeling/` collection** is a second, independent source so evaluation doesn't depend on one method:

- [collect_releases.py](labeling/presstrace_data/collect_releases.py): PR Newswire listing pages (public companies only) plus SEC and FDA RSS feeds.
- [find_articles.py](labeling/presstrace_data/find_articles.py): Bing News RSS by release title, 1 day before to 14 days after, wire domains skipped, reprint sites flagged `is_wire_reprint`.
- [import_github.py](labeling/presstrace_data/import_github.py): converts `data/` into the labeling schema.

Record schemas: releases have `release_id, url, source, org, title, text, published_at, event_type`; articles have `article_id, release_id, url, outlet, title, text, published_at`.

## Implementation: labeled evaluated set - Dimitri El-Choueiry

Scorers are evaluated against labels from two decision models (TypeSafe Jev and OpenAI Decisions), which return typed answers with probabilities.

**Candidate pooling** ([pool_candidates.py](labeling/presstrace_data/pool_candidates.py)). Labeling only the true source would make retrieval trivial, so each article is also paired with look-alike releases from four independent methods (TREC-style pooling), 5,146 pairs in total:

| Method | Selection | Pairs |
|---|---|---|
| `same_org` | up to 3 releases from the same organization | 382 |
| `same_type_week` | up to 3 of the same event type within ±3 days | 1,309 |
| `tfidf` | top 5 by scikit-learn TF-IDF | 3,100 |
| `bm25_lib` | top 5 by `rank_bm25` (not our code) | 3,101 |

46 look-alikes turned out to be real second sources. `label_unjudged.py` queues anything our BM25 ranks in its top 10 that nobody judged.

**Labels** ([label_llm.py](labeling/presstrace_data/label_llm.py)):

- *Pair:* a continuous 0–3 score (3 mainly based on the release, 2 one significant source, 1 same topic only, 0 unrelated) plus a `wire_reprint` yes/no.
- *Paragraph*, only when relevance ≥ 1.5: `copied`, `paraphrased` or `original`, plus `release_paras` (which release paragraph it came from).

**Quality** ([compare.py](labeling/presstrace_data/compare.py), [review.py](labeling/presstrace_data/review.py)): the labelers agree on 90% of relevance grades (weighted kappa 0.92) and 89% of paragraph labels (kappa 0.78). `review.py` exports a blind 100-paragraph sample for human review.

Output files in `labeling/data/`: `releases.jsonl`, `articles.jsonl`, `candidates.jsonl`, `qrels.txt` (TREC), `labels/pair_labels.jsonl`, `labels/passage_labels.jsonl`, `labels/disagreements.csv`.

## Implementation: preprocessing - Devashish

[preprocess.py](labeling/presstrace_data/preprocess.py) runs article and release text through the same function; tokenizing the two differently silently breaks term matching.

`tokenize(text, stem=True, ngram_range=(1, 1))`: lowercase, regex tokens, strip possessives, remove stopwords (NLTK's list plus wire boilerplate like `prnewswire`, `announced`, `said`), Porter-stem, optional n-grams. Results are memoised.

`build_corpus(doc_ids, texts)` returns a `Corpus` holding `vocab`, a sparse term-count `matrix`, `doc_lengths`, `avg_doc_length` and `doc_freq`. `Corpus.vectorize(text)` projects new text onto the corpus vocabulary with the corpus's own settings.

## Implementation: scoring - Sreenidhi

**BM25 source matching** (`score_releases`). Query = article, documents = all releases (stemmed unigrams + bigrams). Implemented directly in NumPy so the `rank_bm25` pool stays independent.

$$\text{score}(q,d)=\sum_{t\in q} c(t,q)\,\text{IDF}(t)\,\frac{c(t,d)(k_1+1)}{c(t,d)+k_1\left(1-b+b\frac{|d|}{\text{avgdl}}\right)},\quad \text{IDF}(t)=\ln\!\left(1+\frac{N-\text{df}+0.5}{\text{df}+0.5}\right)$$

with *k₁* = 1.5 and *b* = 0.75.

**TF-IDF passage scoring** (`passage_similarities`, `score_passages`). For one pair, every paragraph is a document in a small corpus with weight $w(t,p)=c(t,p)\left(\ln\frac{N+1}{\text{df}(t)+1}+1\right)$, L2-normalised. `passage_similarities` returns the article × release cosine matrix; `score_passages` takes each row's maximum. Computing IDF within the pair down-weights terms shared by both texts (e.g. the company name), so the score reflects wording more than topic.

**Match evidence** (`write_scores`). `evaluate scores` writes one row per article–release pair (BM25 score, rank) to `data/scores.jsonl`. For each article's top-10 releases it also stores the closest release paragraph, similarity, shared terms and sentences.

## Implementation: evaluation - Dimitri El-Choueiry

[evaluate.py](labeling/presstrace_data/evaluate.py) compares the scorers to one labeler's labels. Unlabeled releases count as grade 0.

| Command | Metrics |
|---|---|
| `linking` (BM25) | Recall@1/3/5/10, MAP, MRR (grade ≥ 2 relevant); nDCG@10 graded and continuous; Spearman; judged@10 (share of top 10 with a label) |
| `passages` (TF-IDF) | per-article AP (derived vs. original), per-article nDCG (copied 2, paraphrased 1, original 0), pooled AP |
| `qrels` | writes `labeling/data/qrels.txt` for `trec_eval` |

## Implementation: the interface - Arleen + Sumedh

A [Streamlit](https://streamlit.io) + Plotly app that reads committed files. Dataset views don't import the `labeling` package; only live mode does.

- **`app.py`:** Home page and `st.navigation`; new pages must be added to its list.
- **`data.py`:** `st.cache_data` loaders. Uses Jev labels only (`LABELER`), since Jev labeled every pair. `paragraph_view` joins labels to scores by normalised paragraph text, not index, because `scores.jsonl` splits title + body while labels split the body only.
- **Compare page:** each paragraph is an HTML box colored by label (escaped with `html.escape`; semi-transparent colors work in light and dark themes). Each release paragraph takes the strongest label of any article paragraph pointing at it (copied > paraphrased > original). The bar chart needs the release to be in BM25's top 10.
- **Live mode (`live.py`):** the Compare sidebar's *Analyze your own article* runs BM25 and TF-IDF on pasted text or a URL (fetched with trafilatura). Copied/paraphrased cutoffs are sidebar sliders, defaulting to 0.50 and 0.15. If the article came from a URL, its title links back to it.
- **Outlets page:** pandas aggregation by outlet and event type. The "terms each outlet introduces" table uses log-odds with a uniform prior (α₀ = 0.5) and a z-score; high z = added by the outlet, low z = dropped from the release.

## Results - Sreenidhi

Measured with the current implementation; each column treats one labeler as ground truth.

| BM25 source matching | Jev | OpenAI |
|---|---|---|
| Articles evaluated | 569 | 487 |
| Recall@1 | 0.946 | 0.967 |
| Recall@3 | 0.985 | 0.991 |
| Recall@10 | 1.000 | 1.000 |
| MAP | 0.984 | 0.986 |
| MRR | 0.989 | 0.989 |
| nDCG@10 (graded) | 0.980 | 0.993 |
| Spearman | 0.578 | 0.558 |
| judged@10 | 0.654 | 0.579 |

| TF-IDF passage scoring | Jev | OpenAI |
|---|---|---|
| Pairs scored | 558 | 491 |
| Per-article AP | 0.860 | 0.881 |
| Per-article nDCG | 0.918 | 0.932 |
| Pooled AP | 0.888 | 0.908 |

- Only articles with at least one release graded ≥ 2 are evaluated, so fewer than 620 appear. judged@10 is below 1 because unlabeled releases count as non-relevant, so binary metrics are slightly pessimistic.
- Mean TF-IDF similarity (Jev): copied 0.75, paraphrased 0.22, original 0.07. ROC AUC: copied vs. original 0.995, copied vs. paraphrased 0.954, paraphrased vs. original 0.887 (hardest, since paraphrasing changes the wording TF-IDF relies on).
- The earlier placeholder BM25 (unigrams, each query term counted once) scored Recall@1 0.89 and MAP 0.94; bigrams and query term frequency explain the gain.
- Across all 620 articles, average dependence is 2.32 of 3; about 12% of paragraphs are copied, 20% paraphrased, 68% original (Jev).

## Usage: scoring, evaluation and the data pipelines - Arleen

`labeling/` commands run from that folder (`cd labeling`).

**Evaluate** (no keys needed; use `openai-decisions:gpt-6-luna` for the other labeler):

```bash
python -m presstrace_data.evaluate linking  typesafe-jev:jev-latest
python -m presstrace_data.evaluate passages typesafe-jev:jev-latest
python -m presstrace_data.evaluate qrels    typesafe-jev:jev-latest
```

**Recompute the scores the interface reads** (rerun after changing a scorer or the dataset):

```bash
python -m presstrace_data.evaluate scores            # writes ../data/scores.jsonl (~170 MB, gitignored)
cd ../data && zip scores.zip scores.jsonl && rm scores.jsonl
```

**Use the scorers from Python** (always split with `paragraphs()` so indices match the labels):

```python
from presstrace_data.evaluate import score_releases, score_passages
from presstrace_data.preprocess import paragraphs

scores = score_releases(article_text, [release_a, release_b])      # one BM25 score per release
para_scores = score_passages(paragraphs(article_text), paragraphs(release_b))
```

**Rebuild or extend the labeled set** (needs OpenAI and/or TypeSafe keys; every step is resumable):

```bash
python -m presstrace_data.collect_releases --prn-pages 30 45 --max 40
python -m presstrace_data.find_articles --target 50 --per-release 4
python -m presstrace_data.import_github
python -m presstrace_data.pool_candidates
python -m presstrace_data.label_llm            # --backend openai|jev|both, --limit N
python -m presstrace_data.compare
python -m presstrace_data.label_unjudged --k 10 && python -m presstrace_data.label_llm
python -m presstrace_data.review export --n 100 && python -m presstrace_data.review agree
python -m presstrace_data.report --n 20        # regenerates SAMPLE.md
```

**Rebuild `data/`** (needs `NEWSAPI_KEY` and an Ollama model with structured-output and thinking support):

```bash
cd data/scripts
python fetch_releases.py --from 2026-09-13 --to 2026-10-12 --pages 4   # --q "earnings OR FDA" limits topic
for s in tag_releases find_coverage scrape_text verify_pairs build_dataset; do python $s.py || break; done
```

NewsAPI's free tier allows 100 requests a day and only the last ~30 days, so a full run spans several days.

## Usage: the interface - Arleen

From the repo root:

```bash
streamlit run ui/app.py     # opens http://localhost:8501
```

- **Home:** what PressTrace does.
- **Compare, Browse dataset:** pick an event type, release and article in the sidebar. The score panel shows dependence (labeled 0–3), the BM25 rank of the release (`#1` = BM25 found the source), and % copied / paraphrased / original. Article paragraphs are red (copied), yellow (paraphrased) or uncolored (original), tagged like `A2 · copied · from R5`; the release paragraphs they came from are highlighted and tagged `R5 · used in A2`. *Show algorithm details* adds TF-IDF similarity and shared terms, and a chart compares similarity with the labels.
- **Compare, Analyze your own article:** paste text or give a URL. BM25 ranks every release and shows the top 5; pick one and TF-IDF labels each paragraph, with the same color key and highlighting. Sliders set the cutoffs. If the real source isn't in the dataset, the top match is a best guess; a top BM25 score far below the dataset's median top-1 score usually means the source is missing.
- **Outlets:** headline numbers, dependence by outlet and event type, score distribution, copy-heavy vs. original-heavy outlet leaderboards, BM25-vs-label table, and terms each outlet introduces.

## Module reference - Sumedh

**`labeling/presstrace_data/`**

| Module | Entry point | Key functions |
|---|---|---|
| `common.py` | library | `paragraphs`, `read_jsonl`, `append_jsonl`, `doc_id`, `extract_text`, `get`; loads `.env` |
| `preprocess.py` | library | `tokenize`, `build_corpus`, `Corpus`, `STOP` |
| `evaluate.py` | `evaluate {qrels,linking,passages,scores}` | `score_releases`, `passage_similarities`, `score_passages`, `write_scores`, `eval_linking`, `eval_passages` |
| `collect_releases.py` | `--prn-pages A B --max N --no-gov` | `fetch_release`, `prn_listing` |
| `find_articles.py` | `--target N --per-release N` | `bing_search`, `title_query` |
| `import_github.py` | `--repo PATH` | converts `data/` to the labeling schema |
| `pool_candidates.py` | `--k N` | adds look-alike pairs |
| `label_llm.py` | `--backend --limit` | `label_pair`, `OpenAIDecisions`, `Jev` |
| `label_unjudged.py` | `--k N` or `--run FILE` | `top_k_from_scorer`, `top_k_from_run` |
| `compare.py`, `review.py`, `report.py` | see usage | labeler agreement, human check, `SAMPLE.md` |

**`data/scripts/`:** `fetch_releases.py` (`--from --to [--pages] [--q]`), `tag_releases.py` (`[--limit]`), `find_coverage.py` (`[--max-requests]`), `scrape_text.py` (`[--workers]`), `verify_pairs.py` (`[--limit]`), `build_dataset.py`.

**`ui/`:** `app.py` (navigation), `data.py` (cached loaders, `paragraphs`, `norm`), `live.py` (live mode), `pages/1_Compare.py`, `pages/2_Outlets.py`.

## Limitations and known issues - Sumedh

- **Labels are model-generated** by two decision models, TypeSafe Jev and the OpenAI Decisions API, so they may contain errors a human reviewer would catch.
- **OpenAI labels are incomplete:** 853 pairs failed when credits ran out. Jev covers all 5,766 and is the default ground truth.
- **Source links in `data/` are model-verified,** not checked by hand. `event_type` is sometimes wrong and missing for 82 releases (shown as "unknown").
- **Coverage bias.** NewsAPI and Bing favor large consumer brands; NewsAPI's free tier is limited to ~30 days and 100 requests a day.
- **Wire reprints.** 23 articles are flagged `is_wire_reprint` and naturally score as fully copied. Some sites republish releases word for word and should be removed during cleaning.
- **Single `release_id` per article:** an article confirmed for several releases is kept only under the first.
- **Only 258 releases:** BM25 can only rank releases in the dataset.
- **Live mode vs. labels:** live mode labels paragraphs by similarity cutoffs, the dataset view uses LLM labels, so they won't always agree, especially on paraphrases. URL fetching fails on paywalled or JavaScript-only pages; paste the text instead.
- **BM25 isn't built for scale:** `score_releases` rebuilds the corpus on every call, fine for 258 releases but it needs a precomputed index for much more.
- **Paragraph evidence only for the top 10** releases per article in the interface's dataset view.
- **Duplicate paragraph splitter** in `ui/data.py` and `common.py` must be changed together.
- **Import side effect:** live mode imports `presstrace_data`, whose `common.py` creates an empty `labeling/data/raw/` folder (harmless).
