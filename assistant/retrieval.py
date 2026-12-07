"""Retrieval: BM25 keyword search over sections, plus a 'is the question really covered?' check.

Why BM25 and not embeddings: a handbook question is full of exact words and numbers (grade G2, notice period, hotel
limit). BM25 matches those exactly, needs no model or download, and I can print why a section won. A small synonym
list (textutil.SYN) covers the main wording gaps (RAM -> memory, resign -> notice period).
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .chunking import Section
from .textutil import groups, stems

K1, B = 1.4, 0.3
TITLE_BONUS = 3.0
OOV_CAP = 3.2


@dataclass
class Hit:
    section: Section
    score: float
    coverage: float      # share of the question's (idf-weighted) words that the section contains
    title_match: float   # share of the section title's words that the question contains


class Index:
    def __init__(self, sections: list[Section]):
        self.sections = [s for s in sections if not s.superseded]
        self.tokens: list[Counter] = []
        self.sets: list[set[str]] = []
        for s in self.sections:
            body = stems(s.body)
            title = stems(s.title)
            toks = body + title * 2 + stems(s.chapter)
            self.tokens.append(Counter(toks))
            self.sets.append(set(body) | set(title))
        self.n = len(self.sections)
        self.avg = sum(sum(c.values()) for c in self.tokens) / max(self.n, 1)
        self.df: Counter = Counter()
        for st in self.sets:
            self.df.update(st)
        self.title_stems = [set(stems(s.title)) for s in self.sections]

    # ---- weights -------------------------------------------------------
    def idf_of(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def group_idf(self, g: frozenset[str]) -> float:
        if all(t.replace(".", "").isdigit() for t in g):
            return 1.0                      # numbers come from the asker ("4 days", "300 km"): never decisive
        known = [self.idf_of(t) for t in g if self.df.get(t)]
        return max(known) if known else min(self.idf_of(""), OOV_CAP)   # word the handbook never uses: heavy weight

    def group_known(self, g: frozenset[str]) -> bool:
        return any(self.df.get(t) for t in g)

    # ---- scoring -------------------------------------------------------
    def bm25(self, i: int, gs: list[frozenset[str]]) -> float:
        tf, dl, total = self.tokens[i], sum(self.tokens[i].values()), 0.0
        for g in gs:
            best = 0.0
            for t in g:
                f = tf.get(t, 0)
                if f:
                    v = self.idf_of(t) * f * (K1 + 1) / (f + K1 * (1 - B + B * dl / self.avg))
                    best = max(best, v)
            total += best
        return total

    def coverage(self, i: int, gs: list[frozenset[str]]) -> float:
        if not gs:
            return 0.0
        w = [self.group_idf(g) for g in gs]
        got = sum(wi for wi, g in zip(w, gs) if g & self.sets[i])
        return got / sum(w)

    def search(self, question: str, k: int = 5) -> tuple[list[Hit], list[frozenset[str]]]:
        gs = groups(question)
        qstems = set().union(*gs) if gs else set()
        hits = []
        for i, s in enumerate(self.sections):
            ts = self.title_stems[i]
            tm = len(ts & qstems) / len(ts) if ts else 0.0
            score = self.bm25(i, gs) + TITLE_BONUS * tm
            cov = self.coverage(i, gs)
            hits.append(Hit(s, score * (0.5 + 0.5 * cov), cov, tm))
        hits.sort(key=lambda h: (-h.score, h.section.number))
        return hits[:k], gs
