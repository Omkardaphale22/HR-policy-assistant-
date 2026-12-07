"""Pull the sentence(s) that answer the question out of the chosen section (no model needed).

A section is cut into 'units': sentences, bullet items, and table rows (a row is rendered together with its column
names, so "G2 - Daily allowance: 800; Hotel limit per night: 5000"). Each unit is scored by how many of the question's
words it contains; the best one or two are returned, in handbook order. Worked examples and step-by-step lists are
skipped unless the person asked how to do something.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .chunking import Section
from .retrieval import Index
from .textutil import stems

MAX_ROWS = 800
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\u20b9\"(])")
NUMBER_Q = re.compile(r"\bhow (many|much|long|often|soon|early|old)\b|\bwithin\b|\bwhen\b|\blimit\b|\bamount\b|\bbonus\b|"
                      r"\ballowance\b|\bnotice\b|\brate\b|\bcover\b|\bperiod\b|\bpercent|\bwhat (is|are)\b.*\b(cap|fee|cost|sum)\b",
                      re.I)
HOWTO_Q = re.compile(r"\bhow (do|can|should|would|to)\b|\bsteps?\b|\bprocess\b|\bprocedure\b|\bwhere (do|can) i\b", re.I)


@dataclass
class Unit:
    text: str
    kind: str            # sentence | row | example | step | howto
    order: int
    match_text: str = ""  # what to score against (rows include their headers)


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def build_units(sec: Section) -> list[Unit]:
    units: list[Unit] = []
    lines = sec.body.split("\n")
    i, order = 0, 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
        elif line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            header = _cells(block[0])
            for row in block[2:]:
                cells = _cells(row)
                if len(header) == 2:
                    shown = f"{cells[0]}: {cells[1]}"
                else:
                    shown = f"{cells[0]} - " + "; ".join(f"{h}: {c}" for h, c in zip(header[1:], cells[1:]))
                units.append(Unit(shown, "row", order, " ".join(header) + " " + " ".join(cells)))
                order += 1
        elif re.match(r"\d+\.\s", line):
            units.append(Unit(re.sub(r"^\d+\.\s*", "", line), "step", order))
            order += 1
            i += 1
        elif line.startswith("- "):
            units.append(Unit(line[2:].strip(), "sentence", order))
            order += 1
            i += 1
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(("|", "- ")) \
                    and not re.match(r"\d+\.\s", lines[i].strip()):
                para.append(lines[i].strip())
                i += 1
            text = " ".join(para)
            if text.lower().startswith("example"):
                units.append(Unit(text, "example", order))
                order += 1
            elif text.lower().startswith("how to"):
                units.append(Unit(text, "howto", order))
                order += 1
            else:
                for s in SENT_SPLIT.split(text):
                    units.append(Unit(s.strip(), "sentence", order))
                    order += 1
    return units


def best_units(question: str, sec: Section, idx: Index, gs, limit: int = 380) -> tuple[str, float]:
    """Return (answer text, best score). Score is the share of question words found in the best unit."""
    how_to = bool(HOWTO_Q.search(question))
    wants_number = bool(NUMBER_Q.search(question))
    units = build_units(sec)
    weights = [idx.group_idf(g) for g in gs]
    total = sum(weights) or 1.0
    scored: list[tuple[float, Unit]] = []
    for u in units:
        if u.kind in ("step", "howto") and not how_to:
            continue
        if u.kind == "example" and how_to:
            continue
        toks = set(stems(u.match_text or u.text))
        f = sum(w for w, g in zip(weights, gs) if g & toks) / total
        if wants_number and re.search(r"\d", u.text):
            f += 0.12
        if u.kind == "example":
            f *= 0.7
        if u.kind in ("step", "howto"):
            f += 0.5   # when someone asks "how do I", the steps are the answer
        scored.append((f, u))
    if not scored:
        return "", 0.0
    scored.sort(key=lambda x: (-x[0], x[1].order))
    top = scored[0][0]
    chosen = [scored[0][1]]
    if scored[0][1].kind == "step":
        steps = sorted((u for _, u in scored if u.kind == "step"), key=lambda u: u.order)
        return " ".join(f"({n}) {u.text}" for n, u in enumerate(steps, 1))[:800], top
    if scored[0][1].kind == "howto":
        intro = scored[0][1]
        steps = [u for u in units if u.kind == "step" and u.order > intro.order]
        if steps:   # the intro line ("How to apply for leave:") is followed by numbered steps
            body = " ".join(f"({n}) {u.text}" for n, u in enumerate(steps, 1))
            return f"{intro.text} {body}"[:800], top
        return intro.text[:800], top
    if chosen[0].kind == "row":
        # the question did not single out one row (e.g. "notice period" without a status): show all equal rows
        tied = sorted((u for f, u in scored if u.kind == "row" and f >= top - 0.01), key=lambda u: u.order)
        if 1 < len(tied) <= 5:
            return "; ".join(u.text for u in tied)[:MAX_ROWS], top
    covered = set(stems(chosen[0].match_text or chosen[0].text))
    for f, u in scored[1:]:
        if u.kind in ("step", "howto") or (u.kind == "row" and chosen[0].kind == "row"):
            continue
        toks = set(stems(u.match_text or u.text))
        adds = sum(w for w, g in zip(weights, gs) if g & toks and not g & covered) / total
        if f >= 0.5 * top and adds >= 0.15 and len(chosen) < 2:
            chosen.append(u)
    if wants_number and not any(re.search(r"\d", u.text) for u in chosen):
        # a "how many / how much" question must come back with a number: add the best unit that has one
        with_num = [(f, u) for f, u in scored if re.search(r"\d", u.text) and u.kind not in ("step", "howto") and f >= 0.15]
        if with_num:
            chosen = chosen[:1] + [with_num[0][1]]
    chosen.sort(key=lambda u: u.order)
    text = " ".join(u.text for u in chosen)
    return text[:limit].rstrip(), top
