"""Compare page: one press release and one news article side by side, with each
article paragraph highlighted as copied / paraphrased / original and linked to
the release paragraphs it came from."""
import html

import pandas as pd
import plotly.express as px
import streamlit as st

from data import load_article_summary, load_articles, load_releases, paragraph_view, paragraphs

st.set_page_config(page_title="Compare", layout="wide")
st.title("Compare: press release vs. news article")

# ---- mode: browse the labeled dataset, or run the algorithm live on your own article
mode = st.sidebar.radio("Mode", ["Browse dataset", "Analyze your own article"])
if mode == "Analyze your own article":
    from live import render_live
    render_live()
    st.stop()

# ---- colors (semi-transparent so they work in light and dark mode)
COLORS = {
    "copied": "rgba(230, 70, 70, 0.28)",
    "paraphrased": "rgba(240, 190, 40, 0.30)",
    "original": "rgba(0, 0, 0, 0)",
}
BORDERS = {"copied": "#d64545", "paraphrased": "#d9a400", "original": "#9aa0a6"}
CHART_COLORS = {"copied": "#d64545", "paraphrased": "#e0b000", "original": "#9aa0a6"}
STRENGTH = {"copied": 2, "paraphrased": 1, "original": 0}

# ---- data
summary = load_article_summary()
summary = summary[summary.pct_copied.notna()]  # only articles with paragraph labels
articles = load_articles().set_index("article_id")
releases = load_releases().set_index("release_id")

# ---- sidebar: event type -> release -> article
st.sidebar.header("Pick an article")
types = ["All"] + sorted(summary.event_type.unique())
event_type = st.sidebar.selectbox("Event type", types)
if event_type != "All":
    summary = summary[summary.event_type == event_type]

release_ids = summary.groupby("release_id").size().sort_values(ascending=False).index.tolist()
release_id = st.sidebar.selectbox(
    f"Press release ({len(release_ids)})", release_ids,
    format_func=lambda r: releases.loc[r, "title"][:90])

article_ids = (summary[summary.release_id == release_id]
               .sort_values("dependence", ascending=False).article_id.tolist())
article_id = st.sidebar.selectbox(
    f"News article ({len(article_ids)})", article_ids,
    format_func=lambda a: f'{articles.loc[a, "outlet"]}: {articles.loc[a, "title"][:70]}')

show_scores = st.sidebar.checkbox("Show algorithm details (TF-IDF)", value=False)

rel = releases.loc[release_id]
art = articles.loc[article_id]
row = summary[summary.article_id == article_id].iloc[0]
view = paragraph_view(article_id, release_id).reset_index(drop=True)
rel_paras = paragraphs(rel["text"])

# ---- score panel
st.subheader(art["title"])
st.caption(f'{art["outlet"]} · based on a release from {rel["org"]} · event type: {row.event_type}')

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Dependence", f"{row.dependence:.2f}",
          help="Labeled score from 0 to 3: 3 = mainly based on the release, 0 = unrelated")
rank = ">10" if pd.isna(row.bm25_rank) else f"#{int(row.bm25_rank)}"
m2.metric("BM25 rank", rank,
          help=f"Where BM25 ranked this release among all {len(releases)} releases for this article. "
               "#1 = BM25 found the right source.")
m3.metric("Copied", f"{row.pct_copied:.0%}")
m4.metric("Paraphrased", f"{row.pct_paraphrased:.0%}")
m5.metric("Original", f"{row.pct_original:.0%}")

st.markdown(
    "".join(f'<span style="background:{COLORS[k]};border-left:4px solid {BORDERS[k]};'
            f'padding:2px 8px;margin-right:10px;border-radius:3px">{k}</span>'
            for k in ("copied", "paraphrased", "original")),
    unsafe_allow_html=True)
st.write("")

def as_list(x):
    """Label fields can be a list or missing (NaN); always give back a list."""
    return list(x) if isinstance(x, (list, tuple)) else []


# ---- link article paragraphs to the release paragraphs they came from
# release paragraph index -> (strongest label pointing at it, article paragraph numbers)
rel_links = {}
for i, p in view.iterrows():
    for r in as_list(p.release_paras):
        if 0 <= r < len(rel_paras):
            label, arts_ = rel_links.get(r, ("original", []))
            if STRENGTH[p.label] > STRENGTH[label]:
                label = p.label
            rel_links[r] = (label, arts_ + [i + 1])


def box(text, label, tag, note=""):
    """One paragraph as a colored box. Text is escaped so article HTML can't break the page."""
    return (f'<div style="background:{COLORS[label]};border-left:4px solid {BORDERS[label]};'
            f'padding:8px 12px;margin-bottom:8px;border-radius:4px">'
            f'<div style="font-size:0.75em;opacity:0.7;margin-bottom:2px">{tag}</div>'
            f'{html.escape(text)}{note}</div>')


left, right = st.columns(2)

with left:
    st.markdown(f'#### Press release  \n[{html.escape(rel["title"])}]({rel["url"]})')
    for r, text in enumerate(rel_paras):
        label, used_by = rel_links.get(r, ("original", []))
        tag = f"R{r + 1}" + (f" · used in {', '.join(f'A{a}' for a in used_by)}" if used_by else "")
        st.markdown(box(text, label, tag), unsafe_allow_html=True)

with right:
    st.markdown(f'#### News article  \n[{html.escape(art["title"])}]({art["url"]})')
    for i, p in view.iterrows():
        src = [r for r in as_list(p.release_paras) if 0 <= r < len(rel_paras)]
        tag = f"A{i + 1} · {p.label}" + (f" · from {', '.join(f'R{r + 1}' for r in src)}" if src else "")
        note = ""
        if show_scores and pd.notna(p.score_similarity):
            terms = ", ".join(as_list(p.score_overlap_terms)[:12])
            note = (f'<div style="font-size:0.75em;opacity:0.7;margin-top:4px">'
                    f'TF-IDF similarity {p.score_similarity:.2f} · shared terms: {html.escape(terms)}</div>')
        st.markdown(box(p.text, p.label, tag, note), unsafe_allow_html=True)

# ---- chart: does the algorithm agree with the labels?
st.subheader("Labels vs. algorithm, paragraph by paragraph")
if view.score_similarity.notna().any():
    chart = pd.DataFrame({
        "paragraph": [f"A{i + 1}" for i in range(len(view))],
        "TF-IDF similarity": view.score_similarity,
        "label": view.label,
    })
    fig = px.bar(chart, x="paragraph", y="TF-IDF similarity", color="label",
                 color_discrete_map=CHART_COLORS,
                 category_orders={"label": ["copied", "paraphrased", "original"],
                                  "paragraph": chart.paragraph.tolist()})
    fig.update_layout(yaxis_range=[0, 1], xaxis_title="Article paragraph", height=320)
    st.plotly_chart(fig, width="stretch")
    st.caption("Each bar is how similar the article paragraph is to its closest release paragraph "
               "(TF-IDF cosine). If the scoring works, copied bars should be tallest and original the shortest.")
else:
    st.info("This release isn't in BM25's top 10 for this article, so there are no paragraph scores to show.")
