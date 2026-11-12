import re
from collections import Counter
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from data import load_article_summary, load_articles, load_releases

st.set_page_config(page_title="Outlets", layout="wide")
st.title("Outlets: dependency patterns across the dataset")

df = load_article_summary()

# ---- sidebar filters
types = sorted(df.event_type.unique())
chosen = st.sidebar.multiselect("Event types", types, default=types)
min_n = st.sidebar.slider("Min articles per outlet", 1, 20, 3)
df = df[df.event_type.isin(chosen)]

c1, c2, c3 = st.columns(3)
c1.metric("Articles", len(df))
c2.metric("Outlets", df.outlet.nunique())
c3.metric("Avg dependence (0-3)", f"{df.dependence.mean():.2f}")

# ---- outlet table
g = df.groupby("outlet").agg(
    articles=("article_id", "count"),
    avg_dependence=("dependence", "mean"),
    pct_copied=("pct_copied", "mean"),
    pct_paraphrased=("pct_paraphrased", "mean"),
    pct_original=("pct_original", "mean"),
    median_bm25_rank=("bm25_rank", "median"),
    bm25_top1=("bm25_rank", lambda s: (s == 1).mean()),
).reset_index()
g = g[g.articles >= min_n]

# ---- charts
left, right = st.columns(2)
top = g.sort_values("avg_dependence", ascending=False).head(20)
left.plotly_chart(
    px.bar(
        top, 
        x="avg_dependence", 
        y="outlet", 
        orientation="h",
        title="Average dependence by outlet (top 20)",
        labels={"avg_dependence": "Avg 0-3 score"})
.update_yaxes(autorange="reversed"), use_container_width=True)

by_type = df.groupby("event_type").dependence.mean().reset_index().sort_values("dependence")

right.plotly_chart(
    px.bar(
        by_type,
        x="dependence",
        y="event_type",
        orientation="h",
        title="Average dependence by event type"
    ),
    use_container_width=True
)

# Distribution of dependence scores
dist = (
    df.dependence.round()
    .astype(int)
    .value_counts()
    .sort_index()
    .reset_index()
)

dist.columns = ["score", "articles"]

st.plotly_chart(
    px.bar(
        dist,
        x="score",
        y="articles",
        title="Distribution of 0-3 dependence scores"
    ),
    use_container_width=True
)

# ---- Outlet leaderboard
st.subheader("Outlet leaderboard")

a, b = st.columns(2)

a.caption("Copy the most (highest % copied paragraphs)")
a.dataframe(
    g.sort_values("pct_copied", ascending=False)
     .head(15)[["outlet", "articles", "pct_copied", "avg_dependence"]],
    hide_index=True
)

b.caption("Add the most of their own reporting (highest % original)")
b.dataframe(
    g.sort_values("pct_original", ascending=False)
     .head(15)[["outlet", "articles", "pct_original", "avg_dependence"]],
    hide_index=True
)


# ---- Labels vs. algorithm
st.subheader("Labels vs algorithm, by outlet")

st.caption(
    "Labeled = 0-3 score and paragraph labels. "
    "Algorithm = BM25 rank of the labeled release "
    "(1 = BM25 agrees it is the source; blank = outside top 10)."
)

st.dataframe(
    g.sort_values("avg_dependence", ascending=False),
    hide_index=True
)


# ---- Log-odds: words an outlet adds vs. the release it came from
st.subheader("Terms each outlet introduces (log-odds)")

outlet = st.selectbox(
    "Outlet",
    g.sort_values("articles", ascending=False).outlet
)

arts = load_articles().set_index("article_id")
rels = load_releases().set_index("release_id")

def counts(texts):
    return Counter(
        word
        for text in texts
        for word in re.findall(r"[a-z]{3,}", text.lower())
    )


# Get articles and press releases for the selected outlet
sub = df[df.outlet == outlet]
art_c = counts(arts.loc[sub.article_id, "text"])
rel_c = counts(rels.loc[sub.release_id, "text"])

# Compare word frequencies across both sources
vocab = set(art_c) | set(rel_c)
n1, n2, a0 = sum(art_c.values()), sum(rel_c.values()), 0.5

rows = []
for word in vocab:
    y1, y2 = art_c[word], rel_c[word]

    lo1 = np.log((y1 + a0) / (n1 + a0 * len(vocab) - y1 - a0))
    lo2 = np.log((y2 + a0) / (n2 + a0 * len(vocab) - y2 - a0))

    var = 1 / (y1 + a0) + 1 / (y2 + a0)
    z = (lo1 - lo2) / np.sqrt(var)

    rows.append((word, y1, y2, z))

# Rank words by their relative frequency differences
lo = (
    pd.DataFrame(rows, columns=["word", "in_articles", "in_release", "z"])
    .sort_values("z")
)

# Display words added or removed by the outlet
l2, r2 = st.columns(2)

l2.caption("Added by the outlet")
l2.dataframe(lo.tail(15).iloc[::-1], hide_index=True)

r2.caption("Kept from the release (dropped by the outlet)")
r2.dataframe(lo.head(15), hide_index=True)