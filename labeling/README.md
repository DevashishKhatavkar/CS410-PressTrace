# Labels and evaluation

The labeled dataset our BM25 and TF-IDF scorers are measured against, plus the
code that builds it and computes Recall@k, MAP, MRR and nDCG.

**Read [HANDOFF.md](HANDOFF.md) first.** For a preview of what the
labels look like, see [SAMPLE.md](SAMPLE.md) (20 labeled pairs).

Everything runs from this folder:

```bash
cd labeling
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
source .venv/bin/activate
```

## For the scoring team: measure your algorithm

Preprocessing is already built in [`presstrace_data/preprocess.py`](presstrace_data/preprocess.py),
shared so article and release text are always tokenized the same way (required -
stemming/stopwording one side differently from the other silently breaks term
matching):

- `tokenize(text, stem=True, ngram_range=(1, 1))` - lowercase, stopword-removed
  (NLTK's list plus wire-service boilerplate), Porter-stemmed, optional n-grams.
- `build_corpus(doc_ids, texts) -> Corpus` - tokenizes a document set once into
  a sparse term-document matrix, with the `doc_freq`, `doc_lengths` and
  `avg_doc_length` BM25's IDF and length normalization need.
- `Corpus.vectorize(text)` - projects a new document onto that corpus's
  vocabulary, so a query is always comparable to the corpus it was built from.
- `paragraphs` - re-exported from `common.py`; use this, not your own
  splitter, or paragraph indices won't line up with the labels.

1. Open `presstrace_data/evaluate.py` and replace the two placeholder functions
   with a from-scratch implementation built on `build_corpus()` / `Corpus.vectorize()`:
   - `score_releases(article_text, release_texts) -> np.array`, one score per release (BM25 source matching)
   - `score_passages(article_paras, release_paras) -> np.array`, one score per article paragraph (TF-IDF overlap)
2. Label whatever your ranker puts in its top 10 that nobody judged yet (needs the API keys, see below):
   ```bash
   python -m presstrace_data.label_unjudged --k 10
   python -m presstrace_data.label_llm
   ```
3. Run the metrics:
   ```bash
   python -m presstrace_data.evaluate linking  typesafe-jev:jev-latest
   python -m presstrace_data.evaluate passages typesafe-jev:jev-latest
   ```
   Swap in `openai-decisions:gpt-6-luna` to score against the other labeler.

Report `judged@10` next to the metrics: it is the share of your top 10 that has
a label. Unlabeled pairs count as non-relevant, so it should be close to 1.

Baseline to beat (the placeholder BM25/TF-IDF in `evaluate.py`, against Jev
labels): Recall@1 0.89, MAP 0.94, nDCG@10 0.93; passage overlap AP 0.86, nDCG 0.92.

## What's in the dataset

| | Count |
|---|---|
| Releases | 258: the 176 in `../data` + 82 PR Newswire, SEC and FDA releases collected here |
| Articles (queries) | 620: the 564 in `../data` + 56 collected here |
| Labeled article–release pairs | 5,766 (620 true sources + 5,146 look-alikes) |
| Paragraph labels | ~10,000 per labeler, for pairs scoring ≥ 1.5 |

Labelers: TypeSafe Jev (all 5,766 pairs) and OpenAI Decisions API (4,913 pairs;
the remaining 853 failed when the account ran out of credits; rerunning
`label_llm` finishes them).

Agreement between the two labelers: relevance grade 90% (weighted kappa 0.92),
paragraph labels 89% (kappa 0.79).

## The labels

### Pair level: how much does the article come from this release? (BM25 matching)

The model reads the whole article and the whole release and returns a score
from 0 to 3 (probability-weighted over the levels), plus the probability of each level.

| Grade | Meaning |
|---|---|
| 3 | Mainly based on this release (reprint or rewrite) |
| 2 | Uses this release as one significant source among others |
| 1 | Same company/topic/event, does not draw on this release |
| 0 | Unrelated |

Query = article, corpus = all 258 releases. The metrics in `evaluate.py linking`:

| Metric | Uses |
|---|---|
| Recall@1/3/5/10, MAP, MRR | binary: grade ≥ 2 = relevant |
| nDCG@10, graded | grades 0/1/2/3 |
| nDCG@10, continuous | the raw 0-3 score, no bucketing |
| Spearman | ranker score vs label score over judged pairs |

### Paragraph level: where did each paragraph come from? (TF-IDF overlap scoring)

Only for pairs scoring ≥ 1.5. Every article paragraph gets one label:

| Label | Meaning |
|---|---|
| `copied` | Verbatim or near-verbatim from the release (incl. quotes in the release) |
| `paraphrased` | Same facts/claims as the release, reworded |
| `original` | Info, analysis, quotes or framing not in the release |

The overlap score should rank copied > paraphrased > original. `evaluate.py
passages` reports per-article AP (derived vs original) and nDCG (gain
copied=2, paraphrased=1, original=0). Copied/paraphrased paragraphs also record
which release paragraph they came from (`release_paras`), for UI highlighting.

Paragraphs come from `common.paragraphs(text)`. Use the same function, or the
paragraph indices won't line up with the labels.

### Where the 5,146 look-alike pairs come from

Each article was paired with ~8 releases that look related but are probably not
its source, from four independent methods so the labels don't favour any one
implementation (including ours): same organisation (382), same event type
within ±3 days (1,309), TF-IDF top 5 (3,100), BM25 top 5 from the `rank_bm25`
library (3,101). 46 of them turned out to be real second sources (Jev grade ≥ 2).

## How labeling works

`label_llm.py` uses decision models: typed questions in, a choice/score plus
probabilities and confidence out. Same questions for both backends:

| Backend | API | Model | Key in `.env` | Price (input only) |
|---|---|---|---|---|
| `openai` | [OpenAI Decisions API](https://developers.openai.com/api/docs/guides/decisions) | `gpt-6-luna` (beta) | `OPENAI_API_KEY` | $0.10 / 1M tokens |
| `jev` | [TypeSafe Jev](https://docs.typesafe.ai/introduction) | `jev-latest` | `TYPESAFE_API_KEY` | $0.042 / 1M tokens |

Put the keys in `labeling/.env` or the repo-root `.env` (both gitignored; see `../.env.example`).

Per pair: (1) `relevance` score + `wire_reprint` yes/no; (2) if relevance ≥ 1.5,
one choice question per article paragraph; (3) for copied/paraphrased
paragraphs, which release paragraph it came from (best effort).

The labels are only trusted after a human check: `review.py export` writes 100
random paragraphs with the model labels hidden, a teammate fills `human_label`,
and `review.py agree` / `compare.py` report Cohen's kappa per labeler (target ≥ 0.6).
**Not done yet.**

## Full pipeline (to rebuild or extend the dataset)

```bash
python -m presstrace_data.collect_releases --prn-pages 30 45 --max 40  # releases: PRN + SEC + FDA
python -m presstrace_data.find_articles --target 50 --per-release 4     # articles via Bing News
python -m presstrace_data.import_github                                 # + ../data (releases.jsonl, articles.jsonl)
python -m presstrace_data.pool_candidates                               # + look-alike pairs
python -m presstrace_data.label_llm                                     # label with both backends
python -m presstrace_data.compare                                       # Jev vs OpenAI
python -m presstrace_data.evaluate qrels typesafe-jev:jev-latest        # data/qrels.txt (TREC format)
python -m presstrace_data.review export --n 100                         # human check
python -m presstrace_data.review agree
```

Every step appends and skips work already done, so reruns are cheap.

| Step | Source | Notes |
|---|---|---|
| Releases | PR Newswire list pages, SEC RSS, FDA RSS | PRN: public companies only (NYSE/Nasdaq ticker). Business Wire blocks scraping. |
| Articles | Bing News RSS, queried with the release title | Published 1 day before to 14 days after the release. Wire sites skipped; reprint sites kept but flagged. |
| Text | trafilatura | Raw HTML goes to `data/raw/` (not committed). |

## Data layout

```
labeling/data/
  releases.jsonl          id, source, org, ticker, url, title, published, text, [event_type, origin]
  articles.jsonl          id, outlet, url, title, published, is_wire_reprint, text, [origin]
  candidates.jsonl        article_id, release_id, retrieval (bing_news | newsapi+llm_verified | pool | unjudged_topk)
  qrels.txt               TREC qrels: article_id 0 release_id grade
  labels/
    pair_labels.jsonl     relevance, relevance_score (0-3), relevance_probs, confidence, wire_reprint_prob, labeler
    passage_labels.jsonl  para_idx, text, label, probs, confidence, release_paras, labeler
    disagreements.csv     paragraphs where Jev and OpenAI disagree
```

IDs match `../data`: `rel_`/`art_` + first 12 hex chars of SHA-1 of the URL.
