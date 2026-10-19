"""Step 3: labeling with a decision model. Two interchangeable backends:

  --backend openai  OpenAI Decisions API (client.decisions.create, gpt-6-luna)
                    https://developers.openai.com/api/docs/guides/decisions
  --backend jev     TypeSafe Jev (TypeSafeClient.system_one, jev-latest)
                    https://docs.typesafe.ai/introduction

Both take shared input + typed questions and return a choice/score/probability
with per-option probabilities and confidence. Questions are written once below
and translated per backend, so labels from both are directly comparable.

For each candidate (article, release) pair:
  Request 1 (input = both texts, paragraphs numbered):
    - `relevance`     score, levels 0-3  -> qrels for BM25 linking (recall@k, mAP, nDCG)
    - `wire_reprint`  yes/no             -> article is the release republished
    - `para_<i>`      choice per article paragraph: copied / paraphrased / original
                                         -> ground truth for TF-IDF/BM25 overlap scores
  Request 2 (depends on 1, so a separate call):
    - `src_<i>`       choice over release paragraph indices, only for copied/paraphrased
                      paragraphs -> which release paragraph each one came from

Usage:
  OPENAI_API_KEY=...   python -m presstrace_data.label_llm --backend openai [--limit 10]
  TYPESAFE_API_KEY=... python -m presstrace_data.label_llm --backend jev    [--limit 10]
  both keys          python -m presstrace_data.label_llm   (default: both, for compare.py)
"""
import argparse
import re
import time
from concurrent.futures import ThreadPoolExecutor

from .common import (ARTICLES, CANDIDATES, PAIR_LABELS, PASSAGE_LABELS, RELEASES, STOP,
                     append_jsonl, paragraphs, read_jsonl)

PROMPT_VERSION = "decisions-v1"
MAX_PARAS = 60
PARA_MIN_RELEVANCE = 1.5  # label paragraphs only when relevance score >= this
WORKERS = 8

# Backend-neutral question specs: (name, kind, instructions, [(value, description), ...])
RELEVANCE = ("relevance", "score",
             "How much is the NEWS ARTICLE derived from this specific PRESS RELEASE?",
             [("unrelated", "Different company, topic and event."),
              ("same topic only", "Same company, topic or event, but the article does not use this release's content."),
              ("one significant source", "The article uses this release as one significant source among others."),
              ("mainly based on it", "The article is mainly a reprint or rewrite of this release.")])
REPRINT = ("wire_reprint", "yesno",
           "Is the NEWS ARTICLE essentially the PRESS RELEASE republished, with little or no added reporting?",
           None)
PASSAGE_CHOICES = [
    ("copied", "The paragraph's sentences appear in the press release verbatim or near-verbatim (small edits, trimming, reordering). Quotes taken from the release count as copied."),
    ("paraphrased", "Same facts, claims or quotes as specific press release paragraphs, in substantially different wording."),
    ("original", "Information, analysis, context, quotes or framing that is not in the press release, including bylines and site boilerplate."),
]


def plain(x):
    """SDK objects -> JSON-serializable values."""
    if hasattr(x, "model_dump"):
        return x.model_dump()
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    return x


class OpenAIDecisions:
    name, model = "openai-decisions", "gpt-6-luna"  # only model the API supports (beta)
    per_call = 25  # no documented question limit; chunk to be safe

    def __init__(self):
        from openai import OpenAI
        self.client = OpenAI()

    def _q(self, name, kind, instr, opts):
        if kind == "score":
            return {"type": "score", "name": name, "instructions": instr,
                    "levels": [{"label": v, "description": d} for v, d in opts]}
        if kind == "choice":
            return {"type": "choice", "name": name, "instructions": instr,
                    "choices": [{"value": v, "description": d} for v, d in opts]}
        return {"type": "predicate", "name": name, "instructions": instr}

    def ask(self, text, specs):
        out = {}
        qs = [self._q(*s) for s in specs]
        for k in range(0, len(qs), self.per_call):
            d = self.client.decisions.create(model=self.model, input=text,
                                             questions=qs[k:k + self.per_call])
            for a in d.answers:
                out[a.name] = {"type": a.type,
                               # pick by type: `or` would turn a real 0.0 into None
                               "value": {"choice": "choice", "score": "score",
                                         "predicate": "probability"}.get(a.type)
                                        and getattr(a, {"choice": "choice", "score": "score",
                                                        "predicate": "probability"}[a.type], None),
                               "probabilities": plain(getattr(a, "probabilities", None)),
                               "confidence": getattr(a, "confidence", None)}
        return out


class Jev:
    name, model = "typesafe-jev", "jev-latest"
    # per-request limit (64k tokens) covers state + ALL questions, so chunk
    per_call = 15

    def __init__(self):
        from typesafe_sdk import TypeSafeClient
        self.client = TypeSafeClient(model=self.model)  # reads TYPESAFE_API_KEY

    def ask(self, text, specs):
        out = {}
        for k in range(0, len(specs), self.per_call):
            out.update(self._ask(text, specs[k:k + self.per_call]))
        return out

    def _ask(self, text, specs):
        from typesafe_sdk import Choice, Noul, Score
        qs = {}
        for name, kind, instr, opts in specs:
            if kind == "score":   # levels ordered low -> high; score = weighted level index
                qs[name] = Score(instructions=instr, criteria=[f"{v}: {d}" for v, d in opts])
            elif kind == "choice":
                qs[name] = Choice(instructions=instr, criteria={v: d for v, d in opts})
            else:
                qs[name] = Noul(instructions=instr)
        r = self.client.system_one(text, qs)
        out = {}
        for name, a in r.choices.items():
            out[name] = {"type": "choice", "value": a.choice,
                         "probabilities": plain(a.probabilities), "confidence": a.confidence}
        for name, a in r.scores.items():
            out[name] = {"type": "score", "value": a.score,
                         "probabilities": plain(a.probabilities), "confidence": a.confidence}
        for name, a in r.nouls.items():
            out[name] = {"type": "predicate", "value": a.noul, "probabilities": None, "confidence": None}
        return out


BACKENDS = {"openai": OpenAIDecisions, "jev": Jev}


def numbered(paras):
    return "\n".join(f"[{i}] {p}" for i, p in enumerate(paras))


SRC_CANDIDATES = 20  # both APIs cap a choice at 255 options; long releases have 400+ paragraphs


def src_candidates(art_para, rel_p, k=SRC_CANDIDATES):
    """Release paragraphs most likely to be the source (word overlap), original indices kept."""
    words = set(tokenize(art_para))
    ranked = sorted(range(len(rel_p)), key=lambda j: -len(words & set(tokenize(rel_p[j]))))
    return [(str(j), rel_p[j][:200]) for j in sorted(ranked[:k])]


def tokenize(t):
    return [w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in STOP]


def label_pair(backend, rel, art):
    rel_p = paragraphs(rel["text"])
    art_p = paragraphs(art["text"])
    truncated = len(art_p) > MAX_PARAS
    art_p = art_p[:MAX_PARAS]
    text = (f"PRESS RELEASE ({rel['source']}): {rel['title']}\n{numbered(rel_p)}\n\n"
            f"NEWS ARTICLE ({art['outlet']}): {art['title']}\n{numbered(art_p)}")

    ans = backend.ask(text, [RELEVANCE, REPRINT])
    # paragraph labels only matter when the article actually draws on this release;
    # skipping them for unrelated candidates keeps pooled negatives cheap
    if ans.get("relevance", {}).get("value") is None or ans["relevance"]["value"] < PARA_MIN_RELEVANCE:
        return ans, {}, [], truncated

    para_q = [(f"para_{i}", "choice",
               f"Where does NEWS ARTICLE paragraph [{i}] come from, compared with the "
               f"PRESS RELEASE? Paragraph [{i}]: {p}", PASSAGE_CHOICES)
              for i, p in enumerate(art_p)]
    ans.update(backend.ask(text, para_q))

    derived = [i for i in range(len(art_p))
               if ans.get(f"para_{i}", {}).get("value") in ("copied", "paraphrased")]
    src = {}
    if derived and rel_p:
        try:  # best effort: a failure here must not lose the labels above
            src = backend.ask(text, [
                (f"src_{i}", "choice", f"Which PRESS RELEASE paragraph is NEWS ARTICLE paragraph "
                                       f"[{i}] mainly taken from? Paragraph [{i}]: {art_p[i]}",
                 src_candidates(art_p[i], rel_p))
                for i in derived])
        except Exception as e:
            print(f"   source alignment skipped: {str(e)[:120]}")
    return ans, src, art_p, truncated


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=[*BACKENDS, "both"], default="both")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    for name in (BACKENDS if args.backend == "both" else [args.backend]):
        run(BACKENDS[name](), args.limit)


def run(backend, limit):
    rels = {r["id"]: r for r in read_jsonl(RELEASES)}
    arts = {a["id"]: a for a in read_jsonl(ARTICLES)}
    labeler = f"{backend.name}:{backend.model}"
    # labels from different backends live side by side, so they can be compared
    done = {(l["article_id"], l["release_id"]) for l in read_jsonl(PAIR_LABELS)
            if l["labeler"] == labeler}
    todo = []
    for c in read_jsonl(CANDIDATES):
        key = (c["article_id"], c["release_id"])
        if c["article_id"] and key not in done:
            todo.append(c); done.add(key)
    if limit:
        todo = todo[:limit]
    print(f"== {labeler}: {len(todo)} pairs")

    meta = {"labeler": labeler, "prompt_version": PROMPT_VERSION}

    def work(c):
        t0 = time.time()
        try:
            return c, label_pair(backend, rels[c["release_id"]], arts[c["article_id"]]), time.time() - t0, None
        except Exception as e:
            return c, None, 0, e

    # API calls run in parallel; all file writes happen here, in one thread
    with ThreadPoolExecutor(WORKERS) as pool:
        results = pool.map(work, todo)
        for n, (c, res, dt, err) in enumerate(results, 1):
            rel, art = rels[c["release_id"]], arts[c["article_id"]]
            if err:
                print(f"[{n}/{len(todo)}] FAILED {art['id']}: {str(err)[:200]}")
                continue
            write_labels(n, len(todo), rel, art, *res, dt, meta)


def write_labels(n, total, rel, art, ans, src, art_p, truncated, dt, meta):
    r, w = ans.get("relevance", {}), ans.get("wire_reprint", {})
    refused = [k for k, a in ans.items() if a["type"] == "refusal"]
    append_jsonl(PAIR_LABELS, [{
        "article_id": art["id"], "release_id": rel["id"],
        "relevance": round(r["value"]) if r.get("type") == "score" else None,
        "relevance_score": r.get("value"),          # continuous 0-3
        "relevance_probs": r.get("probabilities"),
        "relevance_confidence": r.get("confidence"),
        "wire_reprint_prob": w.get("value"),
        "n_article_paras": len(art_p), "truncated": truncated,
        "paras_labeled": bool(art_p),
        "refused": refused, "latency_s": round(dt, 2), **meta}])
    rows = []
    for i, p in enumerate(art_p):
        a, s = ans.get(f"para_{i}", {}), src.get(f"src_{i}", {})
        label = a.get("value") if a.get("type") == "choice" else None
        rows.append({
            "article_id": art["id"], "release_id": rel["id"], "para_idx": i, "text": p,
            "label": label, "probs": a.get("probabilities"), "confidence": a.get("confidence"),
            "release_paras": [int(s["value"])] if s.get("type") == "choice" else [],
            **meta})
    append_jsonl(PASSAGE_LABELS, rows)
    n_derived = sum(x["label"] in ("copied", "paraphrased") for x in rows)
    print(f"[{n}/{total}] rel={r.get('value')} {art['outlet']:25} "
          f"{n_derived}/{len(rows)} derived paras" + (f" refused={refused}" if refused else ""))


if __name__ == "__main__":
    main()
