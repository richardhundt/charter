"""The answer of the compiler to a charter that it refuses, as data: the
rules of the specification that are broken (``Charters.check``; the
specification's ``CONF-9``).

Each vector is one charter.  It is the charter ``Review`` of
``tests/wire/test_refusals.py`` with one change.

A vector for a refusal lists **every** rule that is broken, under
``breaks``: the rules that the text breaks and the rules that the protocol
in it breaks.  A compiler passes when it refuses the charter and names one
or more of those rules and no other.

A protocol that breaks a rule of section 5 has the same list here as the
protocol document with the same fault has in ``vectors/refusals.json``:
one fault has one name, whoever finds it.

The lists under ``breaks`` are worked out by hand, from the text of the
rules.  No program checks that a list is complete.

``vectors/charter_refusals.json`` holds the vectors for an implementation in
another language.  Write it with
``python tests/wire/test_charter_refusals.py --write``.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

from flint.ail import CharterError, Charters
from tests.wire.test_refusals import REVIEW, VECTORS as DOCUMENT_VECTORS

ROOT = Path(__file__).parents[2]
VECTORS_PATH = Path(__file__).parent / "vectors" / "charter_refusals.json"
SPECIFICATION = ROOT / "docs" / "specification.md"

DECIDE = """\
    reviewer -> author.Decide {
      in id;
      in draft;
      out verdict;
    }
"""

# Each case: its name, the text to replace, the text that replaces it, and
# every rule that is broken.  Where a case has the same fault as a document
# of ``vectors/refusals.json``, the name is the same and so is the list.
CASES: list[tuple[str, str, str, list[str]]] = [
    # -- section 5.1 --
    ("one role", "    reviewer: Agent;\n", "", ["MSG-1", "PRO-2"]),
    ("no message", REVIEW[REVIEW.index("  messages {"):], "  messages {\n  }\n}\n", ["MSG-7", "PRO-2"]),
    ("a role declared twice", "    author: Human;\n", "    author: Human;\n    author: Human;\n", ["PRO-3"]),
    ("a parameter declared twice", "    draft: Ref<Draft>;\n", "    draft: Ref<Draft>;\n    draft: Ref<Draft>;\n", ["PRO-3"]),
    ("a message declared twice", DECIDE, DECIDE + "\n" + DECIDE, ["PRO-3"]),
    # -- section 5.2 --
    ("a role of a type that is not declared", "author: Human;", "author: Ghost;", ["ROL-1"]),
    # The text declares the type twice, and the protocol would hold it twice.
    ("a role type declared twice", "roleType Human\n", "roleType Human\nroleType Human\n", ["CONF-8", "ROL-2"]),
    # A role type extends Agent when the text names no other, so this one extends itself.
    ("a role type named Agent", "roleType Human\n", "roleType Human\nroleType Agent\n", ["CONF-8", "ROL-2", "ROL-3"]),
    ("a role type that extends one that is not declared", "roleType Human\n", "roleType Human extends Ghost\n", ["ROL-3"]),
    ("a role type that extends itself", "roleType Human\n", "roleType Human extends Human\n", ["ROL-3"]),
    # -- section 5.3 --
    ("no key", "id: String @key;", "id: String;", ["MSG-4", "PAR-1"]),
    ("a private key", "id: String @key;", "id: String @key @private;", ["PAR-2"]),
    ("a nilable key", "id: String @key;", "id: String @key @nilable;", ["PAR-3"]),
    ("a key of an optional type", "id: String @key;", "id: String? @key;", ["PAR-4"]),
    ("a personal key", "id: String @key;", "id: String @key @personal;", ["PAR-5"]),
    ("a nilable private parameter", "verdict: String;", "verdict: String @private @nilable;", ["PAR-6"]),
    ("a nilable external parameter", "verdict: String;", "verdict: String @external @nilable;", ["MSG-6", "PAR-6", "PAR-7"]),
    ("an external parameter and no external key", "draft: Ref<Draft>;", "draft: Ref<Draft> @external;", ["MSG-6", "PAR-7"]),
    ("a parameter marked with a role that is not one", "verdict: String;", "verdict: String @role(ghost);", ["PAR-8"]),
    # -- section 5.4 --
    ("a sender that is not a role", "author -> reviewer.Submit", "ghost -> reviewer.Submit", ["MSG-1"]),
    ("a sender that is the receiver", "author -> reviewer.Submit", "author -> author.Submit", ["MSG-1"]),
    ("a message with a parameter the protocol has not", "      in draft;\n", "      in draft;\n      in ghost;\n", ["MSG-2"]),
    ("a parameter twice under one adornment", "      in draft;\n", "      in draft;\n      in draft;\n", ["MSG-2"]),
    ("a parameter under two adornments", "      in draft;\n", "      in draft;\n      nil draft;\n", ["MSG-2", "MSG-3"]),
    ("a message that carries no key", "      in id;\n", "", ["MSG-4", "MSG-8"]),
    ("a key adorned nil", "      in id;\n", "      nil id;\n", ["MSG-5", "MSG-8"]),
    ("an external key adorned out", "id: String @key;", "id: String @key @external;", ["MSG-6"]),
    ("a parameter that no message adorns out", "      out draft;\n", "", ["MSG-7"]),
    # -- section 5.5: key integrity --
    ("a message that reads a parameter without a key of its home",
     "    verdict: String;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n",
     "    verdict: String;\n    r: String @key;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n      out r;\n",
     ["MSG-8"]),
    ("a parameter that two messages produce under different keys",
     "    verdict: String;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n      out draft;\n    }\n\n"
     "    reviewer -> author.Decide {\n      in id;\n",
     "    verdict: String;\n    r: String @key;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n      out draft;\n"
     "      out verdict;\n    }\n\n    reviewer -> author.Decide {\n      in id;\n      out r;\n",
     ["MSG-8"]),
    # -- section 6.2: the types that a protocol declares --
    ("a decimal whose scale is more than its precision", "verdict: String;", "verdict: Decimal(2, 5);", ["TYP-2"]),
    ("a struct with one field twice", "verdict: String;", "verdict: { w: String; w: String; };", ["TYP-3"]),
    ("an enumeration with one value twice", "verdict: String;", 'verdict: "low" | "low";', ["TYP-4"]),
    # -- text that is not a charter: sections 14 and 15 are not written, so CONF-8 --
    ("a bracket in place of a brace", "protocol Review {", "protocol Review [", ["CONF-8"]),
    ("a name that begins with a digit", "author: Human;", "9author: Human;", ["CONF-8"]),
    ("a type that is not declared", "verdict: String;", "verdict: Widget;", ["CONF-8"]),
    # The charter does not declare the kind (CONF-8), and so the protocol in it does not either (TYP-5).
    ("a reference to a kind that is not declared", "kind Draft;\n", "", ["CONF-8", "TYP-5"]),
    ("an annotation that is not declared", "verdict: String;", "verdict: String @ui;", ["CONF-8"]),
    ("a type defined in terms of itself", "kind Draft;\n", "kind Draft;\ntype Loop = Loop;\n", ["CONF-8"]),
    # Neither is part of the language (Richard, 2026-11-27): both were accepted and meant nothing.
    ("a keys block", "  messages {", "  keys { Turn(id); }\n\n  messages {", ["CONF-8"]),
    ("the mark @fresh", "id: String @key;", "id: String @key @fresh;", ["CONF-8"]),
]


def _changed(old: str, new: str) -> str:
    assert REVIEW.count(old) == 1, old
    return REVIEW.replace(old, new)


ONLY_EXTERNAL = """\
protocol Fixed {
  roles {
    a: Agent;
    b: Agent;
  }

  bindings {
    id: String @key @external;
  }

  messages {
  }
}
"""

# Cases that are not one change to ``Review``: the charter, and every rule
# that is broken.
WHOLE_CASES: list[tuple[str, str, list[str]]] = [
    # Every parameter is external, so no parameter lacks a message that
    # adorns it out: the one fault is that there is no message.
    ("no message, and every parameter external", ONLY_EXTERNAL, ["PRO-2"]),
    # ``draft`` is external and every message adorns it in, so the one
    # fault is that no key is external.
    ("an external parameter adorned in, and no external key",
     _changed("draft: Ref<Draft>;", "draft: Ref<Draft> @external;").replace("      out draft;\n", ""), ["PAR-7"]),
]


def build_vectors() -> dict[str, Any]:
    vectors: list[dict[str, Any]] = [{"name": "the charter as it is", "charter": REVIEW, "answer": "accepted"}]
    for name, old, new, breaks in CASES:
        vectors.append({"name": name, "charter": _changed(old, new), "answer": "refused", "breaks": breaks})
    for name, charter, breaks in WHOLE_CASES:
        vectors.append({"name": name, "charter": charter, "answer": "refused", "breaks": breaks})
    return {
        "description": (
            "Charters and the answer of a compiler to each (CONF-9). 'breaks' lists every rule that is broken, worked out "
            "by hand. A compiler passes a vector with the answer 'refused' when it refuses the charter and names one or "
            "more of the rules under 'breaks' and no other rule."
        ),
        "vectors": vectors,
    }


VECTORS = build_vectors()["vectors"]
REFUSED = [v for v in VECTORS if v["answer"] == "refused"]

COMPILER_RULES = [
    "CONF-8",
    "PRO-2", "PRO-3",
    "ROL-1", "ROL-2", "ROL-3",
    "PAR-1", "PAR-2", "PAR-3", "PAR-4", "PAR-5", "PAR-6", "PAR-7", "PAR-8",
    "MSG-1", "MSG-2", "MSG-3", "MSG-4", "MSG-5", "MSG-6", "MSG-7", "MSG-8",
    "TYP-2", "TYP-3", "TYP-4",
]
"""Every rule that a refusal of a charter names in these vectors: ``CONF-8``,
the rules of section 5, and three rules of section 6 about a declared type.
``TYP-1`` and ``TYP-5`` are not among them: a scalar that is not one and a
kind that is not declared are names that the charter does not declare
(``CONF-8``).  ``PRO-4`` is not among them: the grammar of a
charter admits only names that are names, so a wrong name is not a charter
(``CONF-8``)."""


def test_the_vectors_file_is_what_the_cases_build() -> None:
    assert json.loads(VECTORS_PATH.read_text(encoding="utf-8")) == build_vectors()


def test_the_charter_as_it_is_is_accepted() -> None:
    assert Charters().check(REVIEW) == {"charter": "accepted"}


@pytest.mark.parametrize("vector", REFUSED, ids=[v["name"] for v in REFUSED])
def test_a_refusal_names_one_or_more_rules_that_are_broken(vector: dict[str, Any]) -> None:
    answer = Charters().check(vector["charter"])
    assert set(answer) == {"charter", "rules"}
    assert answer["charter"] == "refused"
    assert len(answer["rules"]) > 0
    for rule in answer["rules"]:
        assert rule in vector["breaks"]


@pytest.mark.parametrize("vector", REFUSED, ids=[v["name"] for v in REFUSED])
def test_the_compiler_raises_the_same_rules_with_a_sentence_and_a_place(vector: dict[str, Any]) -> None:
    with pytest.raises(CharterError) as refused:
        Charters().compile(vector["charter"])
    assert refused.value.rules == Charters().check(vector["charter"])["rules"]
    assert len(refused.value.message) > 0
    assert refused.value.span is not None
    # The text for a person begins with the rule and the place.
    assert re.match(r"^[A-Z]+-[0-9]+ at line [0-9]+, column [0-9]+: ", str(refused.value))


def test_every_rule_a_compiler_can_name_has_a_vector_where_it_is_named() -> None:
    named: set[str] = set()
    for vector in REFUSED:
        named.update(Charters().check(vector["charter"])["rules"])
    assert sorted(named) == sorted(COMPILER_RULES)


def test_every_rule_in_a_vector_is_a_rule_of_the_specification() -> None:
    written = set(re.findall(r"^\*\*([A-Z]+-[0-9]+)\.\*\*", SPECIFICATION.read_text(encoding="utf-8"), flags=re.MULTILINE))
    for rule in COMPILER_RULES:
        assert rule in written
    # A vector lists every rule that is broken.  One of them, TYP-5, is a
    # rule that the reference compiler never names: it finds the kind that
    # is not declared as a name of the charter first (CONF-8).
    for vector in REFUSED:
        for rule in vector["breaks"]:
            assert rule in written
            assert rule in COMPILER_RULES or rule == "TYP-5"


def test_one_fault_in_a_protocol_has_the_same_rules_in_a_charter_and_in_a_document() -> None:
    """Where a charter and a protocol document have the same fault, by name,
    the rules of section 5 that each breaks are the same.  The rules of the
    form of each (``CONF-1``, ``CONF-8``) are set aside."""
    documents = {v["name"]: v["breaks"] for v in DOCUMENT_VECTORS if v["answer"] == "refused"}
    shared = 0
    for vector in REFUSED:
        if vector["name"] in documents:
            of_the_charter = [r for r in vector["breaks"] if r != "CONF-8"]
            of_the_document = [r for r in documents[vector["name"]] if r != "CONF-1"]
            assert of_the_charter == of_the_document, vector["name"]
            shared += 1
    assert shared == 34


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_charter_refusals.py --write")
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {VECTORS_PATH}")
