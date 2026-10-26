"""Shared text preprocessing for BM25 source-matching and TF-IDF passage scoring.

Article and release text must both go through tokenize() the same way, or
term matching between them silently breaks.
"""
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import scipy.sparse as sp
from nltk.stem import PorterStemmer

from .common import paragraphs  # re-exported: one import path for scoring code

_STEMMER = PorterStemmer()
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
_POSSESSIVE_RE = re.compile(r"'s$|'$")

# NLTK's stopword list, inlined to avoid a corpus download at runtime.
# Plus wire-service boilerplate that would otherwise look like false overlap.
_NLTK_ENGLISH_STOPWORDS = """
i me my myself we our ours ourselves you you're you've you'll you'd your yours
yourself yourselves he him his himself she she's her hers herself it it's its
itself they them their theirs themselves what which who whom this that
that'll these those am is are was were be been being have has had having do
does did doing a an the and but if or because as until while of at by for
with about against between into through during before after above below to
from up down in out on off over under again further then once here there
when where why how all any both each few more most other some such no nor
not only own same so than too very s t can can't will just don don't should
should've now d ll m o re ve y ain aren aren't couldn couldn't didn didn't
doesn doesn't hadn hadn't hasn hasn't haven haven't isn isn't ma mightn
mightn't mustn mustn't needn needn't shan shan't shouldn shouldn't wasn
wasn't weren weren't won won't wouldn wouldn't
""".split()

_WIRE_BOILERPLATE_STOPWORDS = """
said according inc llc ltd corp co company companies today announced
announces announce prnewswire globenewswire businesswire reuters ap
forward looking statements statement press release contact media investor
relations about
""".split()

STOP = frozenset(_NLTK_ENGLISH_STOPWORDS + _WIRE_BOILERPLATE_STOPWORDS)


def tokenize(text, stem=True, ngram_range=(1, 1)):
    """Raw text -> list of terms: lowercase, stopword-removed, [stemmed], [n-grammed]."""
    return list(_tokenize_cached(text, stem, ngram_range))


@lru_cache(maxsize=16384)
def _tokenize_cached(text, stem, ngram_range):
    raw = (_POSSESSIVE_RE.sub("", w) for w in _TOKEN_RE.findall(text.lower()))
    words = [w for w in raw if w not in STOP and len(w) > 1]
    if stem:
        words = [_STEMMER.stem(w) for w in words]

    lo, hi = ngram_range
    if (lo, hi) == (1, 1):
        return tuple(words)
    terms = []
    for n in range(lo, hi + 1):
        if n == 1:
            terms.extend(words)
        else:
            terms.extend(" ".join(words[i:i + n]) for i in range(len(words) - n + 1))
    return tuple(terms)


@dataclass
class Corpus:
    """Tokenized documents as a sparse term-document count matrix, plus doc stats."""
    doc_ids: list
    vocab: dict            # term -> column index
    matrix: sp.csr_matrix  # (n_docs, n_terms) term counts
    doc_lengths: np.ndarray  # tokens per document
    avg_doc_length: float
    stem: bool = True
    ngram_range: tuple = (1, 1)

    @property
    def doc_freq(self):
        """Number of documents each term appears in."""
        return np.asarray((self.matrix > 0).sum(axis=0)).ravel()

    @property
    def n_docs(self):
        return len(self.doc_ids)

    def vectorize(self, text_or_tokens):
        """Project a new document onto this corpus's vocabulary -> sparse 1 x n_terms row.

        Always uses this corpus's own stem/ngram_range, so a query can never
        drift out of sync with how the corpus itself was tokenized.
        """
        toks = (tokenize(text_or_tokens, stem=self.stem, ngram_range=self.ngram_range)
                if isinstance(text_or_tokens, str) else text_or_tokens)
        counts = Counter(t for t in toks if t in self.vocab)
        cols = [self.vocab[t] for t in counts]
        data = list(counts.values())
        rows = [0] * len(cols)
        return sp.csr_matrix((data, (rows, cols)), shape=(1, len(self.vocab)))


def build_corpus(doc_ids, texts, stem=True, ngram_range=(1, 1)):
    """Tokenize a list of documents into a Corpus (term-document matrix + stats)."""
    doc_ids = list(doc_ids)
    tokenized = [tokenize(t, stem=stem, ngram_range=ngram_range) for t in texts]
    vocab = {}
    rows, cols, data = [], [], []
    for i, toks in enumerate(tokenized):
        for term, c in Counter(toks).items():
            j = vocab.setdefault(term, len(vocab))
            rows.append(i)
            cols.append(j)
            data.append(c)
    matrix = sp.csr_matrix((data, (rows, cols)), shape=(len(texts), len(vocab)))
    doc_lengths = np.array([len(t) for t in tokenized], dtype=float)
    avg_doc_length = float(doc_lengths.mean()) if len(doc_lengths) else 0.0
    return Corpus(doc_ids=doc_ids, vocab=vocab, matrix=matrix,
                  doc_lengths=doc_lengths, avg_doc_length=avg_doc_length,
                  stem=stem, ngram_range=ngram_range)
