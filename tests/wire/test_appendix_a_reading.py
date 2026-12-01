"""Appendix A of the specification, read against the rules of the text.

Section 1.4 says two things that a program can hold.  Each rule ends with
its source in brackets, and the source is one of five marks.  Each rule
with the mark ``[departs: …]`` is listed in Appendix A.

This file does not check a mark against a paper.  Claude read the text of
the two papers for each row of the appendix (2026-11-30); nobody else has.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
SPECIFICATION = (ROOT / "docs" / "specification.md").read_text(encoding="utf-8")
APPENDIX_A = SPECIFICATION[SPECIFICATION.index("## Appendix A. "):SPECIFICATION.index("# Part II. ")]

PAPERS = ("BSPL ", "LoST ", "RFC ")
"""How a mark that is a place in a paper or in an RFC begins."""


def _marks() -> dict[str, str]:
    """The mark of each rule: the text in the last brackets of its
    paragraph.  ``SAF-1``, ``UNI-1`` and ``UNI-2`` are properties (section
    1.5); each has a basis and no mark, and they are not here."""
    found: dict[str, str] = {}
    for name, body in re.findall(r"^\*\*([A-Z]+-[0-9]+)\.\*\* (.*)$", SPECIFICATION, flags=re.MULTILINE):
        if name.startswith(("SAF-", "UNI-")):
            continue
        ends = re.search(r"\[([^\]]*)\]$", body.rstrip())
        assert ends is not None, f"{name} does not end with a source in brackets"
        found[name] = ends.group(1)
    return found


def _is_a_mark(mark: str) -> bool:
    if mark.startswith("departs: "):
        return mark.removeprefix("departs: ").startswith(PAPERS[:2])
    for part in mark.split("; "):
        if part != "ours" and not part.startswith(PAPERS):
            return False
    return True


def test_each_rule_ends_with_a_mark_of_section_1_4() -> None:
    marks = _marks()
    assert len(marks) > 100
    wrong = {name: mark for name, mark in marks.items() if not _is_a_mark(mark)}
    assert wrong == {}


def test_appendix_a_lists_each_rule_that_departs_and_no_other() -> None:
    """The first table of the appendix (A.2).  The four rules, by name, so
    that a mark that changes is seen here."""
    departs = [name for name, mark in _marks().items() if mark.startswith("departs: ")]
    table = APPENDIX_A[APPENDIX_A.index("### A.2 "):APPENDIX_A.index("### A.3 ")]
    listed = re.findall(r"^\| ([A-Z]+-[0-9]+) \|", table, flags=re.MULTILINE)
    assert departs == ["MSG-3", "MSG-9", "REC-3", "OUT-10"]
    assert sorted(listed) == sorted(departs)


def test_the_test_for_a_duplicate_has_the_mark_of_the_algorithm_that_it_is() -> None:
    """``OUT-5`` had the mark ``[ours]`` until 2026-11-30.  LoST III-E,
    Algorithm 1, lines 5 to 6, is the same test, on the store of an agent."""
    assert _marks()["OUT-5"] == "LoST III-E, Algorithm 1, lines 5 to 6"


def test_each_rule_that_appendix_a_names_is_a_rule() -> None:
    named = set(re.findall(r"\b[A-Z]{3,4}-[0-9]+\b", APPENDIX_A))
    assert named and named <= set(_marks())
