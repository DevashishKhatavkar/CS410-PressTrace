# Handoff: labeled dataset + evaluation

**Short version:** we have a labeled ground-truth set. Write your BM25 / TF-IDF
as one Python function, paste it into `evaluate.py`, run one command, and you
get Recall@k, MAP, MRR and nDCG.

Code and data: `labeling/` in this repo. Technical reference: [`README.md`](README.md).
See 20 labeled examples: [`SAMPLE.md`](SAMPLE.md).

---

## 1. What we did

1. **Collected data.** 258 press releases and 620 news articles.
   - 176 releases + 564 articles: Devashish's set in `../data`.
   - 82 releases + 56 articles collected here (PR Newswire, SEC, FDA; articles via Bing News).
2. **Made pairs to label.** Each article was paired with:
   - its true source release (620 pairs), and
   - ~8 releases that look related but probably aren't its source (5,146 pairs; see section 4).
   - Total: **5,766 article–release pairs.**
3. **Labeled every pair with two models**, TypeSafe Jev and the OpenAI Decisions API, and compared them.

## 2. How we labeled

Both models read the **whole article and the whole release** and answer typed
questions. They return a value plus probabilities, not free text.

**Pair label: how much does this article come from this release?** A score from 0 to 3:

| Score | Meaning |
|---|---|
| 3 | Mainly based on this release (reprint or rewrite) |
| 2 | Uses this release as one significant source |
| 1 | Same company or topic, but doesn't use this release |
| 0 | Unrelated |

The score is continuous (e.g. 2.16), with the probability of each level stored next to it.

**Paragraph labels**, only for pairs scoring ≥ 1.5: every article paragraph is
`copied`, `paraphrased` or `original` compared with the release.

**How much the two models agree:** relevance grade 90% (weighted kappa 0.92); paragraph labels 89% (kappa 0.79).
Jev labeled all 5,766 pairs. OpenAI labeled 4,913; the other 853 failed when the account ran out of credits.

## 3. Using it as ground truth for BM25

For every article:

```
BM25(article, all 258 releases) -> 258 scores -> ranked list
                                                  compared against the 0-3 labels
```

Releases with no label for that article count as 0 (unrelated).

### Your output format (required)

Your BM25 must be a Python function with this signature:

```python
def score_releases(article_text: str, release_texts: list[str]) -> np.ndarray:
    """One score per release, same order as release_texts. Higher = more likely the source."""
```

TF-IDF overlap scoring works the same way:

```python
def score_passages(article_paras: list[str], release_paras: list[str]) -> np.ndarray:
    """One score per article paragraph. Higher = more overlap with the release."""
```

Split text into paragraphs with `common.paragraphs(text)`, or the indices won't match the labels.

### Run it

```bash
cd labeling
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
source .venv/bin/activate

# 1. paste your function over the placeholder in presstrace_data/evaluate.py
# 2. label anything in your top 10 nobody labeled yet (needs API keys in .env)
python -m presstrace_data.label_unjudged --k 10
python -m presstrace_data.label_llm
# 3. metrics
python -m presstrace_data.evaluate linking  typesafe-jev:jev-latest
python -m presstrace_data.evaluate passages typesafe-jev:jev-latest
```

Swap `typesafe-jev:jev-latest` for `openai-decisions:gpt-6-luna` to score against the other labeler.
Reading labels and computing metrics needs no API keys. Only step 2 does.

### What the metrics mean

**`evaluate linking`** (BM25 source matching):

| Metric | Question |
|---|---|
| Recall@1/3/5/10 | Is the true release (score ≥ 2) in the top 1/3/5/10? |
| MRR | On average, how high is the true release ranked? |
| MAP | Are all relevant releases near the top? |
| nDCG@10, graded | Does the ranking follow the 0/1/2/3 grades? |
| nDCG@10, continuous | Does the ranking follow the raw 0–3 confidence scores? |
| Spearman | Do higher BM25 scores go with higher label scores? |
| judged@10 | Share of your top 10 that has a label. Should be close to 1; if not, rerun step 2. |

**`evaluate passages`** (TF-IDF overlap): per-article AP (copied/paraphrased vs
original) and nDCG (copied > paraphrased > original).

**Baseline to beat** (the placeholder BM25 in `evaluate.py`, against Jev labels):
Recall@1 0.89, MAP 0.94, nDCG@10 0.93. Placeholder TF-IDF overlap: per-article AP 0.86, nDCG 0.92.

## 4. How the ~8 look-alike releases were chosen

Labeling only the true source would make the test too easy: any ranker finds
one obvious match among unrelated releases. So each article also got releases
that look related, which the models then scored (most came back 0–1).

They come from **four independent methods**, so the labels don't favour any one
implementation (including yours):

| Method | Picks | Pairs |
|---|---|---|
| Same organisation | up to 3 other releases from the same company, closest in date | 382 |
| Same event type, same week | up to 3 releases of the same type (e.g. product launch) within ±3 days | 1,309 |
| TF-IDF top 5 | releases with the most similar wording (sklearn) | 3,100 |
| BM25 top 5 | releases with the most keyword overlap (`rank_bm25` library, not our code) | 3,101 |

Methods overlap, so the union is 5,146 (~8 per article). 46 of them turned out
to be real second sources (Jev score ≥ 2), so they count as correct answers too.
Anything your BM25 finds that none of these methods picked gets labeled by
`label_unjudged.py` before scoring, so you're never penalised for an unlabeled pair.

## 5. Next steps by role

| Role | Start here |
|---|---|
| **Scoring (BM25 / TF-IDF)** | Implement `score_releases` and `score_passages` from scratch (NumPy / scipy.sparse), paste them into `evaluate.py`, run section 3. Try variants (k1/b, unigrams vs bigrams, stemming) and compare with the baseline numbers. |
| **Data collection** | Grow the set: more releases per company and more earnings, policy and product stories (the proposal's case studies). New data goes through `import_github` → `pool_candidates` → `label_llm`. Remove the 14 flagged wire reprints if needed (`is_wire_reprint`). |
| **Interface** | Paragraph labels and `release_paras` (which release paragraph each copied/paraphrased paragraph came from) are in `data/labels/passage_labels.jsonl`, ready for side-by-side highlighting. |
| **Evaluation** | (1) Human check: `python -m presstrace_data.review export --n 100`, label the CSV, then `review agree` (target kappa ≥ 0.6). (2) Case studies by outlet and event type using `outlet` and `event_type`. |

## 6. Open items

- [ ] Human check of 100 paragraphs (evaluation role). Until then the labels are model-only.
- [ ] 853 OpenAI pairs unlabeled (out of credits). Jev covers everything; rerun `label_llm` once OpenAI has credits.
- [ ] Each person who labels new pairs needs `OPENAI_API_KEY` and/or `TYPESAFE_API_KEY` in `labeling/.env` (see `../.env.example`).

## 7. Files

| File | What it is |
|---|---|
| `data/releases.jsonl`, `data/articles.jsonl` | the corpus (our schema; IDs match `../data`) |
| `data/candidates.jsonl` | every labeled pair, and how it was found |
| `data/labels/pair_labels.jsonl` | 0–3 relevance per pair, per labeler |
| `data/labels/passage_labels.jsonl` | copied/paraphrased/original per paragraph |
| `data/qrels.txt` | TREC qrels (`article_id 0 release_id grade`), Jev labels |
| `data/labels/disagreements.csv` | paragraphs where Jev and OpenAI disagree |
| `presstrace_data/evaluate.py` | **the metrics; your functions go here** |
