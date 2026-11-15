"""Shared data loaders for the PressTrace UI. Every function is cached."""
import json
import re
import zipfile
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "labeling" / "data"
TOP_K = 10
LABELER = "typesafe-jev:jev-latest" # primary labeler


def _read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def norm(text):
    """Normalize text so paragraphs can be matched across labels and scores."""
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def paragraphs(text, min_chars=40):
    """Same splitter as labeling/presstrace_data/common.py, so release paragraph
    numbers line up with `release_paras` in the labels. Copied here because
    common.py imports scraping libraries the UI doesn't need."""
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    return [p for p in paras if len(p) >= min_chars]


@st.cache_data
def load_releases():
    df = pd.DataFrame(_read_jsonl(LAB / "releases.jsonl")).rename(columns={"id": "release_id"})
    tags = pd.DataFrame(_read_jsonl(ROOT / "data" / "releases.jsonl"))[["release_id", "event_type"]]
    df = df.merge(tags, on="release_id", how="left", suffixes=("", "_tag"))
    if "event_type" not in df:
        df["event_type"] = None
    df["event_type"] = df["event_type"].fillna(df["event_type_tag"]).fillna("unknown")
    return df.drop(columns=["event_type_tag"])


@st.cache_data
def load_articles():
    return pd.DataFrame(_read_jsonl(LAB / "articles.jsonl")).rename(columns={"id": "article_id"})


@st.cache_data
def load_pair_labels():
    df = pd.DataFrame(_read_jsonl(LAB / "labels" / "pair_labels.jsonl"))
    df = df[df["labeler"] == LABELER]
    df["relevance_score"] = df["relevance_score"].astype(float)
    df["relevance"] = df["relevance"].astype(int)
    return df.drop(columns=["relevance_probs"], errors="ignore")


@st.cache_data
def load_passage_labels():
    df = pd.DataFrame(_read_jsonl(LAB / "labels" / "passage_labels.jsonl"))
    df = df[df["labeler"] == LABELER]
    df["para_idx"] = df["para_idx"].astype(int)
    return df.drop(columns=["probs"], errors="ignore")


@st.cache_data
def load_scores():
    """BM25 rows, keeping only the top 10 releases per article (streamed from the zip)."""
    rows = []
    with zipfile.ZipFile(ROOT / "data" / "scores.zip") as z:
        with z.open("scores.jsonl") as f:
            for line in f:
                d = json.loads(line)
                if d["rank"] <= TOP_K:
                    rows.append(d)
    return pd.DataFrame(rows)


@st.cache_data
def load_article_summary():
    """One row per article: its best matching release (by label), labeled
    dependence 0-3, % copied/paraphrased/original, and BM25 rank for that release."""
    arts, rels = load_articles(), load_releases()
    pairs, psg, scores = load_pair_labels(), load_passage_labels(), load_scores()

    best = (pairs.sort_values(["article_id", "relevance_score", "relevance"], ascending=[True, False, False])
            .drop_duplicates("article_id")[["article_id", "release_id", "relevance_score"]]
            .rename(columns={"relevance_score": "dependence"}))

    counts = (psg.groupby(["article_id", "release_id"])["label"].value_counts(normalize=True)
              .unstack(fill_value=0).reset_index())
    for c in ("copied", "paraphrased", "original"):
        if c not in counts:
            counts[c] = 0.0
    counts = counts.rename(columns={c: f"pct_{c}" for c in ("copied", "paraphrased", "original")})

    ranks = scores[["article_id", "release_id", "rank", "score"]].rename(
        columns={"rank": "bm25_rank", "score": "bm25_score"})

    out = (best.merge(arts[["article_id", "outlet", "title"]], on="article_id", how="left")
           .merge(rels[["release_id", "event_type", "org"]], on="release_id", how="left")
           .merge(counts, on=["article_id", "release_id"], how="left")
           .merge(ranks, on=["article_id", "release_id"], how="left"))
    out["event_type"] = out["event_type"].fillna("unknown")
    return out


@st.cache_data
def paragraph_view(article_id, release_id):
    """Labeled paragraphs for one pair, with BM25 matches attached by TEXT (not index).
    Adds `score_release_paragraph`, `score_similarity` (TF-IDF cosine) and
    `score_overlap_terms` (None when the pair isn't in the top 10)."""
    psg = load_passage_labels()
    psg = psg[(psg.article_id == article_id) & (psg.release_id == release_id)].sort_values("para_idx")
    sc = load_scores()
    row = sc[(sc.article_id == article_id) & (sc.release_id == release_id)]
    by_text = {}
    if len(row):
        for m in row.iloc[0]["matches"]:
            by_text[norm(m["article_paragraph"])] = m
    out = psg.copy()
    out["score_release_paragraph"] = out["text"].map(
        lambda t: by_text.get(norm(t), {}).get("release_paragraph"))
    out["score_similarity"] = out["text"].map(
        lambda t: by_text.get(norm(t), {}).get("score"))
    out["score_overlap_terms"] = out["text"].map(
        lambda t: by_text.get(norm(t), {}).get("overlap_terms"))
    return out