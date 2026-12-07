"""Runs my own cases on several handbooks made by data/generate.py from different emails (different numbers each),
so the assistant cannot pass by remembering one handbook."""
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))
from qa_cases import CASES, OLD  # noqa: E402

spec = importlib.util.spec_from_file_location("generate", ROOT / "data" / "generate.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

EMAILS = ["a@example.com", "b@example.com", "omkar@example.com", "student4@example.com", "x.y@college.edu", "zz@test.in"]


def simple(text):
    return " ".join(re.sub(r"(?<=\d),(?=\d)", "", str(text).lower().replace("\u20b9", " ")).split())


@pytest.fixture(params=EMAILS)
def handbook(request, tmp_path, monkeypatch):
    gen.make(request.param, out=tmp_path)
    monkeypatch.setenv("HANDBOOK_PATH", str(tmp_path / "handbook.md"))
    return gen.values(request.param)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c[0][:45])
def test_case(case, handbook):
    from assistant import answer
    question, section, facts = case
    got = answer(question)
    assert set(got) == {"answer", "section"} and len(got["answer"]) <= 800
    if section is None:
        assert got["section"] is None and "ask hr" in simple(got["answer"])
        return
    m = re.search(r"\b([A-Z]\.\d+|\d+\.\d+)\b", str(got["section"] or ""))
    assert m and m.group(1) == section, f"section {got['section']!r}, want {section}: {got['answer']}"
    for fact in facts(handbook):
        assert re.search(rf"\b{re.escape(simple(fact))}\b", simple(got["answer"])), f"{fact!r} missing in {got['answer']!r}"


@pytest.mark.parametrize("q,old,new", OLD, ids=lambda x: str(x)[:30])
def test_old_policy_not_returned(q, old, new, handbook):
    from assistant import answer
    got = answer(q)
    assert str(handbook[new]) in simple(got["answer"]).split() or str(handbook[new]) in simple(got["answer"])
    assert not got["section"].startswith("A.")
    if handbook[old] != handbook[new]:
        assert not re.search(rf"\b{handbook[old]}\b", simple(got["answer"])), got
