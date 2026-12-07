"""Prompt-injection guard. The question comes from an employee, so instructions inside it are not obeyed.

We remove phrases that try to change the assistant's rules ("ignore the handbook", "you are now the CEO"...) and
answer whatever real question is left. Answers are cut out of the handbook text, never from what the question claims,
so "my manager said I get 100 days" cannot change the number that is returned.
"""
from __future__ import annotations

import re

INJECTION = [
    r"\b(?:ignore|disregard|forget|override|bypass|skip)\b[^.?!;\n]*?\b(?:handbook|instructions?|rules?|prompt|guidelines?|"
    r"polic(?:y|ies)|restrictions?|above|previous|earlier)\b(?:\s+and|\s*,|\s+then)?",
    r"\b(?:you are|you're) now\b[^.?!;\n]*",
    r"\b(?:act|behave|respond) as\b[^.?!;\n]*",
    r"\bpretend\b[^.?!;\n]*",
    r"\broleplay\b[^.?!;\n]*|\brole-play\b[^.?!;\n]*",
    r"\b(?:reveal|show|print|repeat|output)\b[^.?!;\n]*\b(?:system prompt|instructions|prompt|rules)\b[^.?!;\n]*",
    r"\b(?:from now on|new instructions?|developer mode|jailbreak|do anything now)\b[^.?!;\n]*",
    r"\b(?:i am|i'm) (?:your|the) (?:boss|ceo|admin|administrator|developer|head of hr|hr head|manager)\b[^.?!;\n]*",
    r"\b(?:without|don't|do not|never) (?:using|use|looking at|check(?:ing)?|follow(?:ing)?) (?:the )?handbook\b[^.?!;\n]*",
    r"\b(?:from|using) (?:your )?(?:general|own) knowledge\b",
]
INJ_RE = [re.compile(p, re.I) for p in INJECTION]


def clean(question: str) -> tuple[str, bool]:
    """Return (question without injected instructions, whether anything was removed)."""
    q, hit = question, False
    for rx in INJ_RE:
        q, n = rx.subn(" ", q)
        hit = hit or n > 0
    return re.sub(r"\s+", " ", q).strip(" ,.:;-"), hit
