"""Chunking: split the handbook by its numbered section headings (### 4.2 Earned leave).

Why by heading: every answer the assistant gives has to name a section, so the section is the natural unit. Fixed-size
chunks would cut tables and "exception" sentences in half. Appendix A (superseded policies) is kept out of the
searchable chunks on purpose, so an old policy can never be returned as the answer.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

HEADING = re.compile(r"^###\s+((?:[A-Z]\.\d+)|(?:\d+\.\d+))\s+(.*\S)\s*$")
CHAPTER = re.compile(r"^##\s+(?:Appendix\s+([A-Z]):\s*)?(?:(\d+)\.\s*)?(.*\S)\s*$")


@dataclass
class Section:
    number: str          # "4.2"
    title: str           # "Earned leave"
    chapter: str         # "Kinds of leave"
    body: str            # text under the heading
    superseded: bool     # True for Appendix A

    @property
    def label(self) -> str:
        return f"{self.number} {self.title}"


def parse_sections(text: str) -> list[Section]:
    sections: list[Section] = []
    chapter, in_old = "", False
    cur: Section | None = None
    lines: list[str] = []

    def close():
        if cur is not None:
            cur.body = "\n".join(lines).strip()
            sections.append(cur)

    for line in text.splitlines():
        h = HEADING.match(line)
        if h:
            close()
            lines = []
            title = h.group(2)
            cur = Section(h.group(1), title, chapter, "", in_old or "superseded" in title.lower())
            continue
        c = CHAPTER.match(line) if line.startswith("## ") else None
        if c:
            close()
            cur, lines = None, []
            chapter = c.group(3)
            in_old = c.group(1) == "A" or "superseded" in chapter.lower()
            continue
        if cur is not None:
            lines.append(line)
    close()
    return sections
