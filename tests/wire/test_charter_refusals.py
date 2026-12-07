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

from charter.ail import CharterError, Charters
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
CASES: list[tuple[Any, ...]] = [
    # -- section 5.1 --
    ("one role", "    reviewer: Agent;\n", "", ["MSG-1", "PRO-2"]),
    ("no message", REVIEW[REVIEW.index("  messages {"):], "  messages {\n  }\n}\n", ["MSG-7", "PRO-2"]),
    ("a role declared twice", "    author: Human;\n", "    author: Human;\n    author: Human;\n", ["PRO-3"]),
    ("a parameter declared twice", "    draft: Ref<Draft>;\n", "    draft: Ref<Draft>;\n    draft: Ref<Draft>;\n", ["PRO-3"]),
    ("a message declared twice", DECIDE, DECIDE + "\n" + DECIDE, ["PRO-3"]),
    # -- section 5.2 --
    ("a role of a type that is not declared", "author: Human;", "author: Ghost;", ["ROL-1"]),
    # The text declares the type twice, and the protocol would hold it twice.
    # CHA-14 says that ROL-2 and ROL-3 are rules for the role types that the text declares.
    ("a role type declared twice", "roleType Human\n", "roleType Human\nroleType Human\n", ["CHA-14", "ROL-2"]),
    # A role type extends Agent when the text names no other, so this one extends itself.
    ("a role type named Agent", "roleType Human\n", "roleType Human\nroleType Agent\n", ["CHA-14", "ROL-2", "ROL-3"]),
    ("a role type that extends one that is not declared", "roleType Human\n", "roleType Human extends Ghost\n", ["CHA-14", "ROL-3"]),
    ("a role type that extends itself", "roleType Human\n", "roleType Human extends Human\n", ["CHA-14", "ROL-3"]),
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
    ("a message that carries no key", "      in id;\n", "", ["MSG-4", "MSG-8", "MSG-9"]),
    ("a key adorned nil", "      in id;\n", "      nil id;\n", ["MSG-5", "MSG-8"]),
    ("an external key adorned out", "id: String @key;", "id: String @key @external;", ["MSG-6"]),
    ("a parameter that no message adorns out", "      out draft;\n", "", ["MSG-7"]),
    # -- section 5.5: key integrity --
    ("a message that reads a parameter without a key of its home",
     "    verdict: String;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n",
     "    verdict: String;\n    r: String @key;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n      out r;\n",
     ["MSG-8", "MSG-9"]),
    ("a parameter that two messages produce under different keys",
     "    verdict: String;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n      out draft;\n    }\n\n"
     "    reviewer -> author.Decide {\n      in id;\n",
     "    verdict: String;\n    r: String @key;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n      out draft;\n"
     "      out verdict;\n    }\n\n    reviewer -> author.Decide {\n      in id;\n      out r;\n",
     ["MSG-8"]),
    # -- section 5.5: each message has each entry key --
    ("a message without an entry key",
     "    verdict: String;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n      out draft;\n    }\n\n"
     "    reviewer -> author.Decide {\n      in id;\n      in draft;\n",
     "    verdict: String;\n    r: String @key;\n  }\n\n  messages {\n    author -> reviewer.Submit {\n      out id;\n      out r;\n"
     "      out draft;\n    }\n\n    reviewer -> author.Decide {\n      in r;\n",
     ["MSG-9"]),
    # -- section 6.2: the types that a protocol declares --
    # CHA-8 says that TYP-2 to TYP-4 are rules for each type that the text has.
    ("a decimal whose scale is more than its precision", "verdict: String;", "verdict: Decimal(2, 5);", ["CHA-8", "TYP-2"]),
    ("a struct with one field twice", "verdict: String;", "verdict: { w: String; w: String; };", ["CHA-8", "TYP-3"]),
    ("an enumeration with one value twice", "verdict: String;", 'verdict: "low" | "low";', ["CHA-8", "TYP-4"]),
    # -- section 14.1: the declarations of a charter --
    ("a bracket in place of a brace", "protocol Review {", "protocol Review [", ["CHA-1"]),
    ("a name that begins with a digit", "author: Human;", "9author: Human;", ["CHA-1"]),
    # Neither is part of the language (Richard, 2026-11-27): both were accepted and meant nothing.
    ("a keys block", "  messages {", "  keys { Turn(id); }\n\n  messages {", ["CHA-1"]),
    ("the mark @fresh", "id: String @key;", "id: String @key @fresh;", ["CHA-10"]),
    ("a type declared twice", "kind Draft;\n", "kind Draft;\ntype T = String;\ntype T = String;\n", ["CHA-2"]),
    # The protocol in it declares the kind once: its list of kinds is made from its references.
    ("a kind declared twice in the charter", "kind Draft;\n", "kind Draft;\nkind Draft;\n", ["CHA-2"]),
    ("an annotation declared twice", "kind Draft;\n", "kind Draft;\nannotation ui;\nannotation ui;\n", ["CHA-2"]),
    ("a type with the name of a scalar", "kind Draft;\n", "kind Draft;\ntype String = Integer;\n", ["CHA-3"]),
    ("a kind with the name of a scalar", "kind Draft;\n", "kind Draft;\nkind String;\n", ["CHA-3"]),
    ("a name that is a type and a kind", "kind Draft;\n", "kind Draft;\ntype Draft = String;\n", ["CHA-3"]),
    # -- section 14.2: types --
    ("a type that is not declared", "verdict: String;", "verdict: Widget;", ["CHA-4"]),
    ("a kind written as a type", "verdict: String;", "verdict: Draft;", ["CHA-4"]),
    ("a type defined in terms of itself", "kind Draft;\n", "kind Draft;\ntype Loop = Loop;\n", ["CHA-5"]),
    ("a type defined in terms of itself through another", "kind Draft;\n", "kind Draft;\ntype A = B[];\ntype B = A?;\n", ["CHA-5"]),
    # The charter does not declare the kind (CHA-6), and so the protocol in it does not either (TYP-5).
    ("a reference to a kind that is not declared", "kind Draft;\n", "", ["CHA-6", "TYP-5"]),
    ("a decimal with one argument", "verdict: String;", "verdict: Decimal(5);", ["CHA-7"]),
    ("a decimal with parentheses and no argument", "verdict: String;", "verdict: Decimal();", ["CHA-7"]),
    ("a decimal with an argument that is not digits", "verdict: String;", "verdict: Decimal(-1, 0);", ["CHA-7"]),
    ("a declared type that no binding has, with one field twice",
     "kind Draft;\n", "kind Draft;\ntype Spare = { w: String; w: String; };\n", ["CHA-8", "TYP-3"]),
    # -- section 14.3: bindings and annotations --
    ("an annotation declared with the name of a built-in one", "kind Draft;\n", "kind Draft;\nannotation key;\n", ["CHA-9"]),
    ("an annotation that is not declared", "verdict: String;", "verdict: String @ui;", ["CHA-10"]),
    ("a built-in annotation twice on one binding", "id: String @key;", "id: String @key @key;", ["CHA-11"]),
    ("a declared annotation twice on one binding",
     "kind Draft;\n\nprotocol Review {\n  roles {\n    author: Human;\n    reviewer: Agent;\n  }\n\n  bindings {\n    id: String @key;\n"
     "    draft: Ref<Draft>;\n    verdict: String;",
     "kind Draft;\nannotation ui;\n\nprotocol Review {\n  roles {\n    author: Human;\n    reviewer: Agent;\n  }\n\n  bindings {\n"
     "    id: String @key;\n    draft: Ref<Draft>;\n    verdict: String @ui @ui(1);", ["CHA-11"]),
    ("a key annotation with an argument", "id: String @key;", "id: String @key(1);", ["CHA-12"]),
    ("a role annotation with no argument", "verdict: String;", "verdict: String @role;", ["CHA-12"]),
    ("a role annotation whose argument is a string", "verdict: String;", 'verdict: String @role("author");', ["CHA-12"]),
    ("an argument that is not a JSON value", "kind Draft;\n", "kind Draft;\nannotation ui;\n", ["CHA-13"], ("verdict: String;", "verdict: String @ui(soon);")),
    ("an argument that is null", "kind Draft;\n", "kind Draft;\nannotation ui;\n", ["CHA-13"], ("verdict: String;", "verdict: String @ui(null);")),
    ("an argument with one name twice", "kind Draft;\n", "kind Draft;\nannotation ui;\n", ["CHA-13"],
     ("verdict: String;", 'verdict: String @ui({"a": 1, "a": 2});')),
    # -- section 14.4: role types --
    ("a role type that no role has and that extends itself", "roleType Human\n", "roleType Human\nroleType Loop extends Loop\n", ["CHA-14", "ROL-3"]),
    ("a role type with one entry twice", "roleType Human\n", "roleType Human { level: 1; level: 2; }\n", ["CHA-15"]),
    # -- section 14.5: the document that section 15 describes --
    ("an entry whose number has no finite double", "roleType Human\n", "roleType Human { level: " + "9" * 400 + "; }\n", ["CHA-16"]),
    ("an argument that makes the document nested deeper than 64", "kind Draft;\n", "kind Draft;\nannotation ui;\n", ["CHA-16"],
     ("verdict: String;", "verdict: String @ui(" + "[" * 70 + "]" * 70 + ");")),
]


def _changed(old: str, new: str, text: str = REVIEW) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


def _case(case: tuple[Any, ...]) -> tuple[str, str, list[str]]:
    """The name, the charter and the broken rules of one case.  A case has
    one change to ``Review``, and can have a second one after its rules."""
    name, old, new, breaks, *more = case
    charter = _changed(old, new)
    for second_old, second_new in more:
        charter = _changed(second_old, second_new, charter)
    return name, charter, breaks


# The charter of the cases of section 14.6: two protocols, and one that includes both.
COMPOSED = """\
roleType Human
roleType Robot
annotation tag;

protocol Left {
  roles { a: Human; b: Agent; }
  bindings { id: String @key; v: String @tag(1); who: String @role(b); }
  messages { a -> b.M { out id; out v; out who; } }
}

protocol Right {
  roles { c: Agent; d: Agent; }
  bindings { id: String @key @external; w: String; }
  messages { c -> d.N { in id; out w; } }
}

protocol Both {
  include Left as l;
  include Right as r;
  aliases {
    id: l.id | r.id;
  }
}
"""


def _composed(*changes: tuple[str, str]) -> str:
    charter = COMPOSED
    for old, new in changes:
        charter = _changed(old, new, charter)
    return charter


ENTRY = "    id: l.id | r.id;\n"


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
    ("a protocol declared twice", REVIEW + REVIEW[REVIEW.index("protocol Review {"):], ["CHA-2"]),
    # -- section 14.6: protocols that include protocols --
    ("an include of a protocol that is not declared", _composed(("  include Right as r;\n", "  include Right as r;\n  include Missing as m;\n")), ["CHA-17"]),
    ("a protocol that includes itself through another", _composed(("protocol Left {\n", "protocol Left {\n  include Both as x;\n")), ["CHA-18"]),
    ("two includes with one alias", _composed(("  include Right as r;\n", "  include Right as r;\n  include Right as l;\n")), ["CHA-19"]),
    ("a member that the included protocol has not", _composed((ENTRY, "    id: l.id | r.nothing;\n")), ["CHA-20"]),
    ("a member under an alias that no include has", _composed((ENTRY, "    id: l.id | q.id;\n")), ["CHA-20"]),
    ("a member that is the name of a role and of a parameter",
     _composed(("roles { c: Agent; d: Agent; }", "roles { c: Agent; d: Agent; w: Agent; }"), (ENTRY, ENTRY + "    x: r.w;\n")), ["CHA-20"]),
    ("an entry with a role and a parameter", _composed((ENTRY, "    id: l.id | r.id | r.c;\n")), ["CHA-21"]),
    ("a member in two entries", _composed((ENTRY, ENTRY + "    other: l.id;\n")), ["CHA-22"]),
    ("two roles that are one, of role types that do not extend each other",
     _composed(("roles { c: Agent; d: Agent; }", "roles { c: Robot; d: Agent; }"), (ENTRY, ENTRY + "    one: l.a | r.c;\n")), ["CHA-23"]),
    ("two parameters that are one, of different types",
     _composed(("w: String; }", "w: Integer; }"), (ENTRY, ENTRY + "    x: l.v | r.w;\n")), ["CHA-24"]),
    ("a key and a non-key that are one", _composed((ENTRY, "    id: l.id | r.w;\n")), ["CHA-24"]),
    ("two parameters that are one, with the mark role for two roles",
     _composed(("w: String; }", "w: String @role(d); }"), (ENTRY, ENTRY + "    x: l.who | r.w;\n")), ["CHA-24"]),
    ("two parameters that are one, with two arguments of one annotation",
     _composed(("w: String; }", "w: String @tag(2); }"), (ENTRY, ENTRY + "    x: l.v | r.w;\n")), ["CHA-24"]),
]


def build_vectors() -> dict[str, Any]:
    vectors: list[dict[str, Any]] = [
        {"name": "the charter as it is", "charter": REVIEW, "answer": "accepted"},
        {"name": "the charter of section 14.6 as it is", "charter": COMPOSED, "answer": "accepted"},
    ]
    for case in CASES:
        name, charter, breaks = _case(case)
        vectors.append({"name": name, "charter": charter, "answer": "refused", "breaks": breaks})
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
    "CHA-1", "CHA-2", "CHA-3", "CHA-4", "CHA-5", "CHA-6", "CHA-7", "CHA-9", "CHA-10", "CHA-11", "CHA-12", "CHA-13",
    "CHA-15", "CHA-16", "CHA-17", "CHA-18", "CHA-19", "CHA-20", "CHA-21", "CHA-22", "CHA-23", "CHA-24",
    "PRO-2", "PRO-3",
    "ROL-1", "ROL-2", "ROL-3",
    "PAR-1", "PAR-2", "PAR-3", "PAR-4", "PAR-5", "PAR-6", "PAR-7", "PAR-8",
    "MSG-1", "MSG-2", "MSG-3", "MSG-4", "MSG-5", "MSG-6", "MSG-7", "MSG-8", "MSG-9",
    "TYP-2", "TYP-3", "TYP-4",
]
"""Every rule that a refusal of a charter names in these vectors: the rules
of section 14, the rules of section 5, and three rules of section 6 about a
type.  ``CHA-8`` and ``CHA-14`` are not among them: they say that rules of
sections 5 and 6 are rules for what a charter declares, and the compiler
names the rule of section 5 or 6.  ``TYP-1`` and ``TYP-5`` are not among
them: a scalar that is not one and a kind that is not declared are names
that the charter does not declare (``CHA-4``, ``CHA-6``).  ``PRO-4`` is not
among them: the grammar of a charter admits only names that are names
(``CHA-1``).  ``CONF-8`` is not among them: it says that a compiler refuses
what breaks a rule of section 14, and a compiler names that rule."""


def test_the_vectors_file_is_what_the_cases_build() -> None:
    assert json.loads(VECTORS_PATH.read_text(encoding="utf-8")) == build_vectors()


def test_the_charter_as_it_is_is_accepted() -> None:
    assert Charters().check(REVIEW) == {"charter": "accepted"}
    assert Charters().check(COMPOSED) == {"charter": "accepted"}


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
    assert refused.value.span is not None, vector["name"]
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
    # A vector lists every rule that is broken.  Three of them are rules
    # that the reference compiler never names: TYP-5 (it finds the kind
    # that is not declared as a name of the charter first, CHA-6), and
    # CHA-8 and CHA-14 (it names the rule of section 5 or 6).
    for vector in REFUSED:
        for rule in vector["breaks"]:
            assert rule in written
            assert rule in COMPILER_RULES or rule in ("TYP-5", "CHA-8", "CHA-14")


def test_every_rule_of_section_14_is_in_a_vector() -> None:
    """Each rule ``CHA-1`` to ``CHA-24`` is under ``breaks`` in one vector or more."""
    listed = {rule for vector in REFUSED for rule in vector["breaks"]}
    assert {f"CHA-{n}" for n in range(1, 25)} <= listed


def test_one_fault_in_a_protocol_has_the_same_rules_in_a_charter_and_in_a_document() -> None:
    """Where a charter and a protocol document have the same fault, by name,
    the rules of section 5 that each breaks are the same.  The rules of the
    form of each (``CONF-1``, the rules of section 14) are set aside."""
    documents = {v["name"]: v["breaks"] for v in DOCUMENT_VECTORS if v["answer"] == "refused"}
    shared = 0
    for vector in REFUSED:
        if vector["name"] in documents:
            of_the_charter = [r for r in vector["breaks"] if not r.startswith("CHA-")]
            of_the_document = [r for r in documents[vector["name"]] if r != "CONF-1"]
            assert of_the_charter == of_the_document, vector["name"]
            shared += 1
    assert shared == 35


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_charter_refusals.py --write")
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {VECTORS_PATH}")
