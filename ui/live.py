"""Live mode for the compare page."""
import html
import sys
from urllib.parse import urlparse

import numpy as np
import pandas as pd
import streamlit as st

from data import ROOT, load_releases, load_scores, paragraphs

sys.path.insert(0, str(ROOT / "labeling"))
from presstrace_data.evaluate import passage_similarities, score_releases

COLORS = {
    "copied": "rgba(230, 70, 70, 0.28)",
    "paraphrased": "rgba(240, 190, 40, 0.30)",
    "original": "rgba(0, 0, 0, 0)",
}
BORDERS = {"copied": "#d64545", "paraphrased": "#d9a400", "original": "#9aa0a6"}
STRENGTH = {"copied": 2, "paraphrased": 1, "original": 0}

def fetch_article(url):
    """Download a page and pull out the article text. Returns (title, text)."""
    import trafilatura
    from presstrace_data.common import extract_text, get

    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("The URL must start with http:// or https://")
    resp = get(url)
    resp.raise_for_status()
    text = extract_text(resp.text, url=url)
    meta = trafilatura.extract_metadata(resp.text)
    title = (meta.title or "") if meta else ""
    if len(text) < 200:
        raise ValueError("Couldn't extract an article from that page (paywall or JavaScript-only " \
        "site?). Paste the text instead.")

    return title, text

@st.cache_data(show_spinner="Running BM25 against every press release...")
def rank_releases(article_text, top_n=5):
    """BM25 over all releases (same function the offline scores used)."""
    rels = load_releases()
    texts = (rels["title"] + "\n" + rels["text"]).tolist()
    scores = score_releases(article_text, texts)
    order = np.argsort(-scores, kind="stable")[:top_n]
    return [(rels["release_id"].iloc[i], float(scores[i])) for i in order]



def box(text, label, tag):
    return (
        f'<div style="background:{COLORS[label]};'
        f'border-left:4px solid {BORDERS[label]};'
        f'padding:8px 12px; margin-bottom:8px; border-radius:4px">'
        f'<div style="font-size:0.75em; opacity:0.7; margin-bottom:2px">'
        f'{tag}</div>'
        f'{html.escape(text)}</div>'
    )


def render_live():
    st.sidebar.header("Thresholds")

    copied_at = st.sidebar.slider(
        "Copied if TF-IDF similarity ≥", 0.0, 1.0, 0.50, 0.05
    )
    para_at = st.sidebar.slider(
        "Paraphrased if similarity ≥", 0.0, 1.0, 0.15, 0.05
    )

    st.sidebar.caption(
        "Defaults come from the labeled data: copied paragraphs have a median "
        "similarity of about 0.83, paraphrased about 0.20, original about 0.06."
    )

    st.write(
        "Paste an article or give a URL. BM25 ranks every release in the dataset, "
        "then TF-IDF matches each article paragraph to its closest paragraph "
        "in the release you choose. All of it runs now, nothing is looked up."
    )

    tab_paste, tab_url = st.tabs(["Paste text", "From URL"])

    with tab_paste:
        with st.form("paste_form"):
            title = st.text_input("Title (optional)")
            text = st.text_area("Article text", height=240)
            go_paste = st.form_submit_button("Find source release")

    with tab_url:
        with st.form("url_form"):
            url = st.text_input("Article URL")
            go_url = st.form_submit_button("Fetch and analyze")

    if go_paste:
        st.session_state["live_article"] = (title.strip(), text.strip())
        st.session_state["live_article_url"] = None

    if go_url:
        try:
            with st.spinner("Fetching..."):
                st.session_state["live_article"] = fetch_article(url.strip())
                st.session_state["live_article_url"] = url.strip()
        except Exception as e:
            st.session_state.pop("live_article", None)
            st.session_state["live_article_url"] = None
            st.error(f"Could not fetch that URL: {e}")

    article = st.session_state.get("live_article")

    if not article:
        st.info("Add an article above to get started.")
        return

    title, text = article
    art_paras = paragraphs(text)

    if not art_paras:
        st.error(
            "No paragraphs found. Paragraphs must be at least 40 characters "
            "and separated by a line break."
        )
        return

    # ---- 1. Which release is it based on? (BM25)
    full_text = f"{title}\n{text}" if title else text
    top = rank_releases(full_text)
    releases = load_releases().set_index("release_id")

    if top[0][1] <= 0:
        st.warning("No release shares any terms with this article.")
        return

    st.subheader("Most likely source releases (BM25)")

    st.dataframe(
        pd.DataFrame({
            "Rank": range(1, len(top) + 1),
            "Press release": [releases.loc[r, "title"] for r, _ in top],
            "Org": [releases.loc[r, "org"] for r, _ in top],
            "BM25 score": [round(s, 1) for _, s in top],
        }),
        hide_index=True,
        width="stretch",
    )

    typical = load_scores().query("rank == 1")["score"].median()

    st.caption(
        f"For scale: the median top-1 BM25 score for articles in the dataset "
        f"is {typical:.1f}. A much lower top score usually means the real source "
        "isn't among the 258 releases."
    )

    release_id = st.selectbox(
        "Compare against",
        [r for r, _ in top],
        format_func=lambda r: (
            f"#{[x for x, _ in top].index(r) + 1}  "
            f"{releases.loc[r, 'title'][:90]}"
        ),
    )

    rel = releases.loc[release_id]
    rel_paras = paragraphs(rel["text"])

    # ---- 2. Which paragraphs came from it? (TF-IDF cosine)
    sim = passage_similarities(art_paras, rel_paras)

    best = sim.argmax(axis=1) if sim.shape[1] else np.zeros(len(art_paras), dtype=int)
    best_sim = sim.max(axis=1) if sim.shape[1] else np.zeros(len(art_paras))

    labels = [
        "copied" if s >= copied_at
        else "paraphrased" if s >= para_at
        else "original"
        for s in best_sim
    ]

    c1, c2, c3 = st.columns(3)

    for col, name in zip(
        (c1, c2, c3),
        ("copied", "paraphrased", "original"),
    ):
        col.metric(name.capitalize(), f"{labels.count(name) / len(labels):.0%}")

    # color key, same as the Browse dataset tab
    st.markdown(
        "".join(
            f'<span style="background:{COLORS[k]};border-left:4px solid {BORDERS[k]};'
            f'padding:2px 8px;margin-right:10px;border-radius:3px">{k}</span>'
            for k in ("copied", "paraphrased", "original")
        ),
        unsafe_allow_html=True,
    )
    st.write("")

    rel_links = {}  # release paragraph -> (strongest label, article paragraph numbers)

    for i, (j, lab) in enumerate(zip(best, labels)):
        if lab == "original":
            continue

        cur, used = rel_links.get(int(j), ("original", []))

        rel_links[int(j)] = (
            lab if STRENGTH[lab] > STRENGTH[cur] else cur,
            used + [i + 1],
        )

    left, right = st.columns(2)

    with left:
        st.markdown(
            f'#### Press release  \n[{html.escape(rel["title"])}]({rel["url"]})'
        )

        for r, p in enumerate(rel_paras):
            lab, used = rel_links.get(r, ("original", []))

            tag = f"R{r + 1}" + (
                f" · used in {', '.join(f'A{a}' for a in used)}"
                if used else ""
            )

            st.markdown(box(p, lab, tag), unsafe_allow_html=True)

    with right:
        article_url = st.session_state.get("live_article_url")
        if article_url:
            link_text = html.escape(title) if title else html.escape(article_url)
            st.markdown(f"#### Your article  \n[{link_text}]({article_url})")
        else:
            st.markdown(
                f"#### Your article  \n{html.escape(title) if title else ''}"
            )

        for i, p in enumerate(art_paras):
            src = (
                f" · from R{int(best[i]) + 1}"
                if labels[i] != "original"
                else ""
            )

            tag = (
                f"A{i + 1} · {labels[i]} · "
                f"similarity {best_sim[i]:.2f}{src}"
            )

            st.markdown(
                box(p, labels[i], tag),
                unsafe_allow_html=True,
            )