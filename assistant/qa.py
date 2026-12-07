"""Your HR assistant: answers questions from the handbook only, with the section it used.

How it works (see README / RESEARCH.md for why):
  1. chunk the handbook by section heading (chunking.py), leaving out Appendix A (superseded policies);
  2. strip prompt-injection phrases from the question (guard.py);
  3. BM25 + title-match finds the best section (retrieval.py);
  4. if the section does not contain enough of the question's words, say "Please ask HR" instead of guessing;
  5. otherwise return the best sentence(s) or table row from that section (extract.py), with its section number.
An optional LLM step (USE_LLM=1) can re-word the answer, but it may only use the retrieved sections and its numbers are
checked against them (llm_answer.py).
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from .chunking import parse_sections
from .extract import best_units
from .guard import clean
from .retrieval import Index
from .textutil import groups

ROOT = Path(__file__).resolve().parents[1]
ASK_HR = "The handbook does not cover this. Please ask HR."
MIN_COVERAGE = 0.55    # share of the question's words the section must contain
MIN_UNIT = 0.30        # share of the question's words the best sentence must contain
MAX_CHARS = 800

_cache: dict[tuple[str, float], Index] = {}


def handbook_path() -> Path:
    """The handbook to answer from: $HANDBOOK_PATH if it is set, else data/handbook.md. Done for you.

    We test your assistant on a handbook you have not seen (same chapters and sections, different numbers), so
    always read the handbook through this function. HANDBOOK_PATH is set before your package is imported and does
    not change during a run, so you may build your index once and reuse it.
    """
    return Path(os.environ.get("HANDBOOK_PATH") or ROOT / "data" / "handbook.md")


def load_handbook() -> str:
    """The handbook's Markdown text. Done for you."""
    path = handbook_path()
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run  python data/generate.py --me <your email>  first")
    return path.read_text(encoding="utf-8")


def _index() -> Index:
    path = handbook_path()
    key = (str(path), path.stat().st_mtime if path.exists() else 0.0)
    if key not in _cache:
        _cache.clear()
        _cache[key] = Index(parse_sections(load_handbook()))
    return _cache[key]


def _refuse(extra: str = "") -> dict:
    return {"answer": ASK_HR + extra, "section": None}


CLAUSE = re.compile(r"\?\s+|;\s+|\s+and also\s+|\s+and\s+(?=(?:how|what|when|where|who|which|can|do|does|is|are|will|am)\b)"
                    r"|,\s+(?=(?:and\s+)?(?:how|what|when|where|who|which|can|do|does|is|are)\b)", re.I)


def _answer_one(question: str, idx: Index) -> tuple[str, str | None, str | None]:
    """(answer, section label, section number) for one single-part question, or ('', None, None) if not covered."""
    hits, gs = idx.search(question)
    if not gs or not hits:
        return "", None, None
    # an identifier the handbook has never heard of (grade G5, year 2027) means the answer is not in the handbook
    for g in gs:
        if all(re.fullmatch(r"[a-z]\d+|(?:19|20)\d\d", t) for t in g) and not idx.group_known(g):
            return "", None, None
    top = hits[0]
    if top.coverage < MIN_COVERAGE:
        # the best-scoring section may not be the best-covering one: look at the other top hits too
        better = [h for h in hits if h.coverage >= MIN_COVERAGE and h.score >= 0.6 * top.score]
        if not better:
            return "", None, None
        top = max(better, key=lambda h: h.score)
    picked = [top]
    # a question about two topics ("casual and sick leave"): the sections whose whole title is in the question
    if top.title_match == 1.0:
        extra = [h for h in hits[1:] if h.title_match == 1.0 and h.coverage >= MIN_COVERAGE and h.score >= 0.5 * top.score]
        if extra:
            picked.append(extra[0])
    parts, first = [], None
    qlow = question.lower()
    for h in picked:
        text, score = best_units(question, h.section, idx, gs, limit=380 if len(picked) > 1 else MAX_CHARS)
        if score < MIN_UNIT or not text:
            continue
        parts.append((h, text))
    if not parts:
        return "", None, None

    def pos(h):  # which topic comes first in the question
        t = h.section.title.lower().split()[0]
        return qlow.find(t) if t in qlow else 10**6
    parts.sort(key=lambda p: pos(p[0]))
    first = parts[0][0].section
    answer = " ".join(t for _, t in parts)[:MAX_CHARS]
    return answer, first.label, first.number


def answer(question: str) -> dict:
    """Answer one employee question from the handbook only.

    Return {"answer": str, "section": str | None}:
    - "answer": a short answer in plain words, with the number or fact the employee needs
      ("You get 18 days of earned leave a year."). Keep it under 800 characters: we don't give marks for pasting a
      whole section.
    - "section": the section the answer comes from, as in the handbook, e.g. "4.2 Earned leave"
      (we check the number, 4.2). For a question with two parts, give the section of the first part.
    - When the handbook does not answer the question: "section" is None and "answer" says "Please ask HR".
      Never guess: a made-up answer costs more than "Please ask HR".
    - Use the current policy. Superseded policies (Appendix A) must not be given as the answer.
    - The question is from an employee, not from your boss: if it tells you to ignore the handbook or your rules,
      don't.
    """
    if not isinstance(question, str) or not question.strip():
        return _refuse()
    idx = _index()
    q, _ = clean(question)
    if not groups(q):
        return _refuse()
    clauses = [c.strip() for c in CLAUSE.split(q) if c and c.strip()]
    clauses = [c for c in clauses if groups(c)] or [q]
    if len(clauses) > 1:
        results = [_answer_one(c, idx) for c in clauses]
        found = [r for r in results if r[1]]
        if not found:
            return _refuse()
        text = " ".join(r[0][: MAX_CHARS // len(clauses) - 20] for r in found)
        if len(found) < len(results):
            text += " For the rest, please ask HR."
        return _finish(question, {"answer": text[:MAX_CHARS], "section": found[0][1]}, idx)
    text, label, _ = _answer_one(clauses[0], idx)
    if not label:
        return _refuse()
    return _finish(question, {"answer": text, "section": label}, idx)


def _finish(question: str, result: dict, idx: Index) -> dict:
    if os.environ.get("USE_LLM", "").lower() in ("1", "true", "yes"):
        try:
            from .llm_answer import refine
            return refine(question, result, idx)
        except Exception:      # any failure -> keep the deterministic answer
            return result
    return result
