"""The answer of the loader, as data: accepted, or refused with the rules
that the document breaks (``flint.document.check``; the specification's
``CONF-7``).

Each vector is one protocol document.  It is the document of ``Review``
below with one change, and its head is made to fit the changed body (the
hash and the verdict), so that the document breaks only what the change
breaks.

A vector for a refusal lists **every** rule that its document breaks, under
``breaks``.  A loader passes when it refuses the document and names one or
more of those rules and no other.  A loader need not name them all, and no
order of checks is asked of it.

The lists under ``breaks`` are worked out by hand, from the text of the
rules.  No program checks that a list is complete.

A vector holds its document as a JSON value, under ``document``.  Where the
fault is in the text itself (a member written twice, a word that is not
JSON, half of a surrogate pair), no JSON value can hold it, and the vector
holds the text as a string, under ``text``.  The two vectors about the depth
of nesting hold a text too, so that the file of vectors is itself not
nested deeper than a document may be.

A document with a wrong form breaks a rule of the specification's section 7,
``DOC-1`` to ``DOC-17``, and a vector lists that rule (Richard, 2026-11-29:
"Yes, name DOC rules").  No vector lists ``CONF-1``, which asks for the
form of section 7 as a whole.

``vectors/refusals.json`` holds the vectors for an implementation in another
language.  Write it with ``python tests/wire/test_refusals.py --write``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Callable

import pytest

from flint.ail import Charters
from flint.document import check, check_text, load, load_text, ProtocolDocument
from flint.document.document import MAX_DEPTH
from flint.model.identity import canonical_json
from flint.model.models import RuleBroken
from flint.model.values import nests_deeper_than
from flint.verifier.verdict import verdict

ROOT = Path(__file__).parents[2]
VECTORS_PATH = Path(__file__).parent / "vectors" / "refusals.json"
SPECIFICATION = ROOT / "docs" / "specification.md"

REVIEW = """\
roleType Human
kind Draft;

protocol Review {
  roles {
    author: Human;
    reviewer: Agent;
  }

  bindings {
    id: String @key;
    draft: Ref<Draft>;
    verdict: String;
  }

  messages {
    author -> reviewer.Submit {
      out id;
      out draft;
    }

    reviewer -> author.Decide {
      in id;
      in draft;
      out verdict;
    }
  }
}
"""


def _good() -> dict[str, Any]:
    """The document of ``Review``, with a verdict of the reference verifier
    in its head.  The loader accepts it."""
    protocol = Charters().compile(REVIEW)["Review"]
    return ProtocolDocument(protocol, {"verdicts": [verdict(protocol, max_states=3000)]}).to_json()


def _hash_of(body: Any) -> str:
    """The hash of *body* as it is written."""
    return "sha256:" + hashlib.sha256(canonical_json(body)).hexdigest()


def _by_name(entries: list[dict[str, Any]], name: str) -> dict[str, Any]:
    for entry in entries:
        if entry["name"] == name:
            return entry
    raise KeyError(name)


def _parameter(body: dict[str, Any], name: str) -> dict[str, Any]:
    return _by_name(body["parameters"], name)


def _message(body: dict[str, Any], name: str) -> dict[str, Any]:
    return _by_name(body["messages"], name)


def _role(body: dict[str, Any], name: str) -> dict[str, Any]:
    return _by_name(body["roles"], name)


def _no_key(body: dict[str, Any]) -> None:
    for parameter in body["parameters"]:
        parameter["key"] = False


def _twice(entries: list[dict[str, Any]], name: str) -> None:
    """Write the entry *name* twice, the copy next to the first."""
    at = entries.index(_by_name(entries, name))
    entries.insert(at, copy.deepcopy(entries[at]))


OPTIONAL_STRING = {"type": "optional", "inner": {"type": "scalar", "name": "String"}}


def _a_second_key(body: dict[str, Any], minted_by: str) -> None:
    """Add the key ``r`` to the body, as an output of the message *minted_by*."""
    body["parameters"].insert(2, {"name": "r", "is": "out", "key": True, "type": {"type": "scalar", "name": "String"}})
    message = _message(body, minted_by)
    message["out"] = sorted([*message["out"], "r"])


def _a_reader_without_the_home(body: dict[str, Any]) -> None:
    """``Submit`` mints ``r``, so the home of ``draft`` is ``id`` and ``r``.
    ``Decide`` reads ``draft`` and has ``id`` alone."""
    _a_second_key(body, "Submit")


def _a_message_without_the_entry_key(body: dict[str, Any]) -> None:
    """``Submit`` mints ``id`` and ``r``, and it has no key among its
    inputs: the two are entry keys.  ``Decide`` has ``r`` alone, and it reads
    nothing that has ``id`` in its home, so the protocol has key integrity."""
    _a_second_key(body, "Submit")
    _message(body, "Decide").update({"in": ["r"]})


def _two_homes(body: dict[str, Any]) -> None:
    """``Decide`` mints ``r`` and produces ``verdict`` under ``id`` and
    ``r``.  ``Submit`` produces ``verdict`` also, under ``id`` alone."""
    _a_second_key(body, "Decide")
    _message(body, "Submit")["out"] = ["draft", "id", "verdict"]

# Each case: its name, the change to the body, and every rule that the
# changed document breaks.  The reason for each list is beside it.
BODY_CASES: list[tuple[str, Callable[[dict[str, Any]], Any], list[str]]] = [
    # -- section 5.1 --
    ("one role", lambda b: b["roles"].remove(_role(b, "reviewer")),
     ["MSG-1", "PRO-2"]),        # and both messages name a role that is gone
    ("no message", lambda b: b["messages"].clear(),
     ["MSG-7", "PRO-2"]),        # and no message adorns a parameter out
    ("a role declared twice", lambda b: _twice(b["roles"], "author"), ["PRO-3"]),
    ("a parameter declared twice", lambda b: _twice(b["parameters"], "draft"), ["PRO-3"]),
    ("a message declared twice", lambda b: _twice(b["messages"], "Decide"), ["PRO-3"]),
    ("a kind whose name begins with a digit", lambda b: b["kinds"].insert(0, "9lives"), ["PRO-4"]),
    # -- section 5.2 --
    ("a role of a type that is not declared", lambda b: _role(b, "author").update(type="Ghost"), ["ROL-1"]),
    ("a role type declared twice", lambda b: _twice(b["roleTypes"], "Human"), ["ROL-2"]),
    ("a role type named Agent", lambda b: b["roleTypes"].insert(0, {"name": "Agent", "extends": "Agent"}),
     ["ROL-2", "ROL-3"]),        # and it extends itself
    ("a role type that extends one that is not declared", lambda b: _by_name(b["roleTypes"], "Human").update(extends="Ghost"),
     ["ROL-3"]),
    ("a role type that extends itself", lambda b: _by_name(b["roleTypes"], "Human").update(extends="Human"), ["ROL-3"]),
    # -- section 5.3 --
    ("no key", _no_key,
     ["MSG-4", "PAR-1"]),        # and so no message carries a key
    ("a private key", lambda b: _parameter(b, "id").update(private=True), ["PAR-2"]),
    ("a nilable key", lambda b: _parameter(b, "id").update(nilable=True), ["PAR-3"]),
    ("a key of an optional type", lambda b: _parameter(b, "id").update(type=OPTIONAL_STRING), ["PAR-4"]),
    ("a personal key", lambda b: _parameter(b, "id").update(personal=True), ["PAR-5"]),
    ("a nilable private parameter", lambda b: _parameter(b, "verdict").update(nilable=True, private=True), ["PAR-6"]),
    ("a nilable external parameter", lambda b: _parameter(b, "verdict").update({"is": "in", "nilable": True}),
     ["MSG-6", "PAR-6", "PAR-7"]),   # and Decide adorns it out, and no key is external
    ("an external parameter and no external key", lambda b: _parameter(b, "draft").update({"is": "in"}),
     ["MSG-6", "PAR-7"]),        # and Submit adorns it out
    ("a parameter marked with a role that is not one", lambda b: _parameter(b, "verdict").update(role="ghost"), ["PAR-8"]),
    # -- section 5.4 --
    ("a sender that is not a role", lambda b: _message(b, "Submit").update(sender="ghost"), ["MSG-1"]),
    ("a sender that is the receiver", lambda b: _message(b, "Submit").update(receiver="author"), ["MSG-1"]),
    ("a message with a parameter the protocol has not", lambda b: _message(b, "Decide").update({"in": ["draft", "ghost", "id"]}),
     ["MSG-2"]),
    ("a parameter twice under one adornment", lambda b: _message(b, "Decide").update({"in": ["draft", "draft", "id"]}), ["MSG-2"]),
    ("a parameter under two adornments", lambda b: _message(b, "Decide").update(nil=["draft"]),
     ["MSG-2", "MSG-3"]),        # the parameter is in the message twice, with two adornments
    ("a message that carries no key", lambda b: _message(b, "Decide").update({"in": ["draft"]}),
     ["MSG-4", "MSG-8", "MSG-9"]),        # and Decide reads draft without id, which is the home of draft and the entry key
    ("a key adorned nil", lambda b: _message(b, "Decide").update({"in": ["draft"], "nil": ["id"]}),
     ["MSG-5", "MSG-8"]),        # and a key that is adorned nil is not a key of the message, so the same
    ("an external key adorned out", lambda b: _parameter(b, "id").update({"is": "in"}), ["MSG-6"]),
    ("a parameter that no message adorns out", lambda b: _message(b, "Submit").update(out=["id"]), ["MSG-7"]),
    # -- section 5.5: key integrity --
    ("a message that reads a parameter without a key of its home", _a_reader_without_the_home,
     ["MSG-8", "MSG-9"]),        # and r is an entry key, since Submit has no key among its inputs
    ("a parameter that two messages produce under different keys", _two_homes, ["MSG-8"]),
    # -- section 5.5: each message has each entry key --
    ("a message without an entry key", _a_message_without_the_entry_key, ["MSG-9"]),
    # -- section 7.4: the form of the body --
    ("a body with a member that the form does not have", lambda b: b.update(more=1), ["DOC-7"]),
    ("a parameter whose key is the number 1", lambda b: _parameter(b, "verdict").update(key=1), ["DOC-8"]),
    ("a type written with kind", lambda b: _parameter(b, "verdict").update(type={"kind": "scalar", "name": "String"}), ["DOC-9"]),
    ("a body that is not in the order of names", lambda b: b["parameters"].reverse(), ["DOC-10"]),
    ("a mark written as false", lambda b: _parameter(b, "verdict").update(private=False), ["DOC-11"]),
    # -- section 6.2: the types that a protocol declares --
    ("a scalar that is not one", lambda b: _parameter(b, "verdict").update(type={"type": "scalar", "name": "Text"}), ["TYP-1"]),
    ("a decimal whose scale is more than its precision",
     lambda b: _parameter(b, "verdict").update(type={"type": "scalar", "name": "Decimal", "precision": 2, "scale": 5}), ["TYP-2"]),
    ("a string that declares digits",
     lambda b: _parameter(b, "verdict").update(type={"type": "scalar", "name": "String", "precision": 2, "scale": 1}), ["TYP-2"]),
    ("a struct with one field twice",
     lambda b: _parameter(b, "verdict").update(type={"type": "struct", "fields": [
         {"name": "w", "type": {"type": "scalar", "name": "String"}}, {"name": "w", "type": {"type": "scalar", "name": "String"}}]}),
     ["TYP-3"]),
    ("an enumeration with no value", lambda b: _parameter(b, "verdict").update(type={"type": "enum", "values": []}), ["TYP-4"]),
    ("an enumeration with one value twice",
     lambda b: _parameter(b, "verdict").update(type={"type": "enum", "values": ["low", "low"]}), ["TYP-4"]),
    ("a reference to a kind that is not declared", lambda b: b.pop("kinds"), ["TYP-5"]),
    ("a kind declared twice", lambda b: b.update(kinds=["Draft", "Draft"]), ["TYP-5"]),
]


def _with_body(change: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
    """The good document with *change* made to its body, and a head that
    fits the changed body: the hash is that of the body as written, and the
    verdict is about that hash."""
    document = copy.deepcopy(_good())
    change(document["body"])
    fitted = _hash_of(document["body"])
    document["head"]["hash"] = fitted
    for said in document["head"]["verdicts"]:
        said["protocol"] = fitted
    return document


def _head_case(change: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
    document = copy.deepcopy(_good())
    change(document["head"])
    return document


def _document_case(change: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
    document = copy.deepcopy(_good())
    change(document)
    return document


def _a_second_verdict_about_another_protocol(head: dict[str, Any]) -> None:
    """The safe verdict stays, so the document still has one (CONF-4)."""
    other = copy.deepcopy(head["verdicts"][0])
    other["protocol"] = "sha256:" + "0" * 64
    head["verdicts"].append(other)


def _a_second_verdict(change: Callable[[dict[str, Any]], Any]) -> Callable[[dict[str, Any]], None]:
    """A change of the head: a copy of its verdict, with *change* made to
    it, is put after the verdict.  The safe verdict stays, so the document
    still has one (CONF-4), and breaks only what the second verdict breaks."""
    def add(head: dict[str, Any]) -> None:
        second = copy.deepcopy(head["verdicts"][0])
        change(second)
        head["verdicts"].append(second)
    return add


NOT_SHOWN = {"shown": False}


# Each case: its name, the change to the head, and every rule that the
# changed document breaks.  The body is not changed, so the hash and the
# safe verdict fit it.
HEAD_CASES: list[tuple[str, Callable[[dict[str, Any]], Any], list[str]]] = [
    ("a head whose hash is not that of the body", lambda h: h.update(hash="sha256:" + "0" * 64), ["DOC-13"]),
    ("entries of a role type that the body does not declare", lambda h: h.update(roleTypes={"Ghost": {"interactive": True}}), ["DOC-14"]),
    ("an instruction that is a number", lambda h: h.update(instructions={"Submit": 7}), ["DOC-15"]),
    ("a parameter that is listed with no annotation", lambda h: h.update(annotations={"verdict": {}}), ["DOC-16"]),
    ("a second verdict that is about another protocol", _a_second_verdict_about_another_protocol, ["DOC-17"]),
    # -- section 8.1: the form of a verdict --
    ("a second verdict with a member that a verdict does not have", _a_second_verdict(lambda v: v.update(signature="x")), ["VER-1"]),
    ("a second verdict whose verifier is a number", _a_second_verdict(lambda v: v.update(verifier=7)), ["VER-2"]),
    ("a second verdict whose budget has a fraction", _a_second_verdict(lambda v: v.update(budget=3000.5)), ["VER-3"]),
    ("a second verdict whose budget is less than zero", _a_second_verdict(lambda v: v.update(budget=-5)), ["VER-3"]),
    ("a second verdict that shows safety and names no check", _a_second_verdict(lambda v: v.update(safe={"shown": True})), ["VER-4"]),
    ("a second verdict whose completion is another word", _a_second_verdict(lambda v: v.update(completes={"verdict": "probably"})),
     ["VER-5"]),
    ("a second verdict that says proved and names no check", _a_second_verdict(lambda v: v.update(completes={"verdict": "proved"})),
     ["VER-5"]),
    ("a second verdict that says proved and names a check as one string",
     _a_second_verdict(lambda v: v.update(completes={"verdict": "proved", "by": "transfer"})), ["VER-5"]),
    # -- section 8.2: the loader --
    ("a head with no verdict", lambda h: h.pop("verdicts"), ["CONF-4"]),
    ("a head whose one verdict does not show the protocol safe", lambda h: h["verdicts"][0].update(safe=dict(NOT_SHOWN)), ["CONF-4"]),
]

# Each case: its name and the change to the head.  The document is accepted.
ACCEPTED_HEAD_CASES: list[tuple[str, Callable[[dict[str, Any]], Any]]] = [
    ("a second verdict that does not show the protocol safe", _a_second_verdict(lambda v: v.update(safe=dict(NOT_SHOWN)))),
    ("a verdict whose completion is not established", lambda h: h["verdicts"][0].update(completes={"verdict": "not established"})),
    ("a verdict with a budget written with a fraction of zero", lambda h: h["verdicts"][0].update(budget=3000.0)),
    ("a verdict with a budget of zero", lambda h: h["verdicts"][0].update(budget=0)),
    ("a verdict with other members inside safe and completes",
     lambda h: (h["verdicts"][0]["safe"].update(note="x"), h["verdicts"][0]["completes"].update(note="x"))),
]


def _verdict_is_one_of_red(body: dict[str, Any]) -> None:
    _parameter(body, "verdict")["type"] = {"type": "enum", "values": ["red"]}


def _nested_type(structs: int, lists: int) -> dict[str, Any]:
    """A type as a body writes it: ``String`` inside *lists* lists inside
    *structs* structs.  A list adds 1 to the depth and a struct adds 3."""
    nested: dict[str, Any] = {"type": "scalar", "name": "String"}
    for _ in range(lists):
        nested = {"type": "list", "item": nested}
    for _ in range(structs):
        nested = {"type": "struct", "fields": [{"name": "f", "type": nested}]}
    return nested


def _document_of_depth(depth: int) -> dict[str, Any]:
    """The good document with the type of ``verdict`` nested so that the
    document has exactly *depth*: a document is at 5 with a plain type."""
    structs, lists = divmod(depth - 5, 3)
    document = _with_body(lambda body: _parameter(body, "verdict").update(type=_nested_type(structs, lists)))
    assert nests_deeper_than(document, depth - 1) and not nests_deeper_than(document, depth)
    return document


def _text_cases() -> list[tuple[str, str, list[str], str]]:
    """Texts that are not the text of a protocol document, each the text of
    the good document with one change (the specification's ``DOC-1`` to
    ``DOC-4``): its name, the text, every rule that it breaks, and the rule
    that the reference names.

    Three of the changes put a member ``more`` in the document, to have a
    place for a number.  A document has no such member (``DOC-6``), so a
    loader that reads the number and then counts the members names that
    rule, and is right.  The words ``NaN`` and ``Infinity`` are not JSON
    (RFC 8259, section 6), so their texts break ``DOC-1`` too."""
    good = json.dumps(_good())
    assert good.startswith('{"head": {') and good.count('"flint-reference/0.1"') == 1
    # A body with a string that is free text: the one value of an enumeration.
    with_value = json.dumps(_with_body(_verdict_is_one_of_red))
    assert with_value.count('"red"') == 1
    return [
        ("a text that is not JSON", good[:-1], ["DOC-1"], "DOC-1"),
        ("a text with a member written twice", '{"head": {}, ' + good[1:], ["DOC-2"], "DOC-2"),
        ("a text with a member written twice inside the body", good.replace('"form": ', '"form": "flint.protocol/1", "form": ', 1),
         ["DOC-2"], "DOC-2"),
        ("a text with the word NaN", good[:-1] + ', "more": NaN}', ["DOC-1", "DOC-3", "DOC-6"], "DOC-3"),
        ("a text with the word Infinity", good[:-1] + ', "more": Infinity}', ["DOC-1", "DOC-3", "DOC-6"], "DOC-3"),
        ("a text with the word -Infinity", good[:-1] + ', "more": -Infinity}', ["DOC-1", "DOC-3", "DOC-6"], "DOC-3"),
        # JSON, and no finite double is nearest to it (section 6.1).
        ("a text with a number that no double holds", good[:-1] + ', "more": 1e400}', ["DOC-3", "DOC-6"], "DOC-3"),
        # The six characters \ud800 in the text: an escape for half of a pair.
        ("a text with half of a surrogate pair in the head", good.replace('"flint-reference/0.1"', '"flint\\ud800-reference/0.1"'),
         ["DOC-4"], "DOC-4"),
        # A body with such a string has no canonical JSON, so it has no
        # hash: the hash in the head is not the hash of the body (DOC-13),
        # the verdict is not about it (DOC-17), and it has no safe verdict
        # (CONF-4).
        ("a text with half of a surrogate pair in the body", with_value.replace('"red"', '"r\\ud800ed"'),
         ["CONF-4", "DOC-13", "DOC-17", "DOC-4"], "DOC-4"),
    ]


def build_vectors() -> dict[str, Any]:
    vectors: list[dict[str, Any]] = [{"name": "the document as it is", "document": _good(), "answer": "accepted"}]
    for name, change, breaks in BODY_CASES:
        vectors.append({"name": name, "document": _with_body(change), "answer": "refused", "breaks": breaks})
    vectors.append({
        "name": "a document with a member that the form does not have",
        "document": _document_case(lambda d: d.update(more=1)),
        "answer": "refused", "breaks": ["DOC-6"],
    })
    for name, change, breaks in HEAD_CASES:
        vectors.append({"name": name, "document": _head_case(change), "answer": "refused", "breaks": breaks})
    for name, change in ACCEPTED_HEAD_CASES:
        vectors.append({"name": name, "document": _head_case(change), "answer": "accepted"})
    for name, text, breaks, _ in _text_cases():
        vectors.append({"name": name, "text": text, "answer": "refused", "breaks": breaks})
    vectors.append({"name": "a text nested 64 deep", "text": json.dumps(_document_of_depth(64)), "answer": "accepted"})
    vectors.append({
        "name": "a text nested 65 deep", "text": json.dumps(_document_of_depth(65)), "answer": "refused", "breaks": ["DOC-5"],
    })
    return {
        "description": (
            "Protocol documents and the answer of a loader to each (CONF-7). 'breaks' lists every rule that the document "
            "breaks, worked out by hand. A loader passes a vector with the answer 'refused' when it refuses the document "
            "and names one or more of the rules under 'breaks' and no other rule. A vector holds its document as a JSON "
            "value under 'document', or, where the fault is in the text itself, the text as a string under 'text'."
        ),
        "vectors": vectors,
    }


VECTORS = build_vectors()["vectors"]
REFUSED = [v for v in VECTORS if v["answer"] == "refused" and "document" in v]
REFUSED_TEXTS = [v for v in VECTORS if v["answer"] == "refused" and "text" in v]

DOCUMENT_RULES = [
    "DOC-1", "DOC-2", "DOC-3", "DOC-4", "DOC-5", "DOC-6", "DOC-7", "DOC-8", "DOC-9", "DOC-10", "DOC-11",
    "DOC-13", "DOC-14", "DOC-15", "DOC-16", "DOC-17",
]
"""The rules of section 7 that a refusal can name.  ``DOC-12`` defines the
hash, and ``DOC-18`` says that a loader refuses what breaks one of the
others; neither has a check."""

VERDICT_RULES = ["VER-1", "VER-2", "VER-3", "VER-4", "VER-5"]
"""The rules of section 8.1, the form of a verdict."""

LOADER_RULES = [
    "CONF-4",
    "PRO-2", "PRO-3", "PRO-4",
    "ROL-1", "ROL-2", "ROL-3",
    "PAR-1", "PAR-2", "PAR-3", "PAR-4", "PAR-5", "PAR-6", "PAR-7", "PAR-8",
    "MSG-1", "MSG-2", "MSG-3", "MSG-4", "MSG-5", "MSG-6", "MSG-7", "MSG-8", "MSG-9",
    "TYP-1", "TYP-2", "TYP-3", "TYP-4", "TYP-5",
    *DOCUMENT_RULES,
    *VERDICT_RULES,
]
"""Every rule that a refusal of a protocol document can name: ``CONF-4``,
the rules of section 5, the rules of section 6 about the types that a
protocol declares, the rules of section 7 about the form of a document, and
the rules of section 8 about the form of a verdict.  ``PRO-1``, ``TYP-6``,
``DOC-18`` and ``VER-6`` are not among them: each says that a loader
refuses what breaks a rule of its section.  ``CONF-1`` is not among
them: a document that has not the form of section 7 breaks a rule of that
section, and a refusal names that rule."""


def test_the_vectors_file_is_what_the_cases_build() -> None:
    assert json.loads(VECTORS_PATH.read_text(encoding="utf-8")) == build_vectors()


def test_the_document_as_it_is_is_accepted() -> None:
    assert check(_good()) == {"document": "accepted"}
    assert check_text(json.dumps(_good())) == {"document": "accepted"}


ACCEPTED_DOCUMENTS = [v for v in VECTORS if v["answer"] == "accepted" and "document" in v]


@pytest.mark.parametrize("vector", ACCEPTED_DOCUMENTS, ids=[v["name"] for v in ACCEPTED_DOCUMENTS])
def test_a_vector_with_the_answer_accepted_is_accepted(vector: dict[str, Any]) -> None:
    assert len(ACCEPTED_DOCUMENTS) == 6
    assert check(vector["document"]) == {"document": "accepted"}
    assert check_text(json.dumps(vector["document"])) == {"document": "accepted"}
    assert load(vector["document"]).name == "Review"


@pytest.mark.parametrize("vector", REFUSED, ids=[v["name"] for v in REFUSED])
def test_a_refusal_names_one_or_more_rules_that_the_document_breaks(vector: dict[str, Any]) -> None:
    answer = check(vector["document"])
    assert set(answer) == {"document", "rules"}
    assert answer["document"] == "refused"
    assert len(answer["rules"]) > 0
    for rule in answer["rules"]:
        assert rule in vector["breaks"]
    # The same answer from the JSON text of the document.
    assert check_text(json.dumps(vector["document"])) == answer


@pytest.mark.parametrize("vector", REFUSED, ids=[v["name"] for v in REFUSED])
def test_the_loader_raises_the_same_rules_with_a_sentence(vector: dict[str, Any]) -> None:
    """``load`` is the function that hands a protocol to an engine.  It
    refuses with the rules that ``check`` answers, and a sentence."""
    with pytest.raises(RuleBroken) as refused:
        load(vector["document"])
    assert refused.value.rules == check(vector["document"])["rules"]
    assert len(str(refused.value)) > 0


@pytest.mark.parametrize("vector", REFUSED_TEXTS, ids=[v["name"] for v in REFUSED_TEXTS])
def test_a_text_that_is_not_the_text_of_a_document_is_refused(vector: dict[str, Any]) -> None:
    """The specification's ``DOC-1`` to ``DOC-5``: a JSON text, no member
    twice, no ``NaN`` or ``Infinity`` and no number that no double holds, no
    half of a surrogate pair, in the head or in the body, and a depth of 64
    or less.  The loader names a rule that the text breaks."""
    answer = check_text(vector["text"])
    assert answer["document"] == "refused" and len(answer["rules"]) > 0
    for rule in answer["rules"]:
        assert rule in vector["breaks"]
    with pytest.raises(RuleBroken) as refused:
        load_text(vector["text"])
    assert refused.value.rules == answer["rules"]


def test_the_reference_names_the_rule_about_the_text_for_each_text_vector() -> None:
    """Where a text breaks more than one rule, the reference names the one
    about the text: its parser refuses the text before anything reads a
    document."""
    named = {name: rule for name, _, _, rule in _text_cases()} | {"a text nested 65 deep": "DOC-5"}
    assert sorted(named) == sorted(vector["name"] for vector in REFUSED_TEXTS)
    for vector in REFUSED_TEXTS:
        assert check_text(vector["text"]) == {"document": "refused", "rules": [named[vector["name"]]]}, vector["name"]


def test_each_text_vector_differs_from_the_good_text_and_only_there() -> None:
    good = json.dumps(_good())
    assert check_text(good) == {"document": "accepted"}
    assert len(REFUSED_TEXTS) == 10
    for vector in REFUSED_TEXTS:
        assert vector["text"] != good


def test_a_document_nested_64_deep_is_accepted_and_one_nested_65_deep_is_refused() -> None:
    """The depth of nesting of a document is 64 or less (Richard,
    2026-11-28: "Yes, exactly 64").  The same answer for the text and for
    the document handed in as data."""
    assert MAX_DEPTH == 64
    by_name = {vector["name"]: vector for vector in VECTORS}
    at_the_limit = by_name["a text nested 64 deep"]
    assert at_the_limit["answer"] == "accepted"
    assert check_text(at_the_limit["text"]) == {"document": "accepted"}
    assert check(_document_of_depth(64)) == {"document": "accepted"}
    assert load_text(at_the_limit["text"]).name == "Review"
    assert check(_document_of_depth(65)) == {"document": "refused", "rules": ["DOC-5"]}
    with pytest.raises(RuleBroken, match="the document: it is nested deeper than 64"):
        load(_document_of_depth(65))


def test_the_file_of_vectors_is_not_nested_deeper_than_a_document_may_be() -> None:
    """A parser with the limit of the specification reads the vectors."""
    assert not nests_deeper_than(json.loads(VECTORS_PATH.read_text(encoding="utf-8")), MAX_DEPTH)


def test_the_depth_of_a_value_is_counted_as_the_specification_says() -> None:
    for value in (None, True, 1, "a"):
        assert not nests_deeper_than(value, 0)
    assert nests_deeper_than([], 0) and not nests_deeper_than([], 1)
    assert nests_deeper_than({}, 0) and not nests_deeper_than({}, 1)
    assert nests_deeper_than([[1]], 1) and not nests_deeper_than([[1]], 2)
    assert nests_deeper_than({"a": 1, "b": [{}]}, 2) and not nests_deeper_than({"a": 1, "b": [{}]}, 3)


def test_half_of_a_surrogate_pair_in_the_head_is_refused_as_data_too() -> None:
    """The head is not hashed, so the canonical JSON does not look at it.
    Before 2026-11-28 a document with such a string in its head was
    accepted.  A whole pair is a character and is accepted."""
    document = _good()
    document["head"]["verdicts"][0]["verifier"] = "half \ud800 of a pair"
    assert check(document) == {"document": "refused", "rules": ["DOC-4"]}
    document["head"]["verdicts"][0]["verifier"] = "a whole pair \U0001F600"
    assert check(document) == {"document": "accepted"}
    assert check_text(json.dumps(document)) == {"document": "accepted"}


def test_a_text_that_is_nested_too_deep_is_refused_and_is_no_error_of_the_host() -> None:
    """A text that the host's parser cannot read for depth is far deeper
    than a document may be, and the answer is a refusal."""
    deep = "[" * 100_000 + "]" * 100_000
    assert check_text(deep) == {"document": "refused", "rules": ["DOC-5"]}
    good = json.dumps(_good())
    assert check_text(good[:-1] + ', "more": ' + deep + "}") == {"document": "refused", "rules": ["DOC-5"]}


def test_every_rule_a_loader_can_name_has_a_vector_where_it_is_named() -> None:
    """For each rule there is a document for which the reference loader
    names that rule, so the check of each rule states its own rule."""
    named: set[str] = set()
    for vector in REFUSED:
        named.update(check(vector["document"])["rules"])
    for vector in REFUSED_TEXTS:
        named.update(check_text(vector["text"])["rules"])
    assert sorted(named) == sorted(LOADER_RULES)


def test_every_rule_in_a_vector_is_a_rule_of_the_specification() -> None:
    written = set(re.findall(r"^\*\*([A-Z]+-[0-9]+)\.\*\*", SPECIFICATION.read_text(encoding="utf-8"), flags=re.MULTILINE))
    for rule in LOADER_RULES:
        assert rule in written
    for vector in REFUSED + REFUSED_TEXTS:
        assert vector["breaks"] == sorted(vector["breaks"]), vector["name"]
        for rule in vector["breaks"]:
            assert rule in LOADER_RULES


def test_no_check_names_conf_1() -> None:
    """``CONF-1`` asks for the form of section 7 as a whole.  A refusal
    names the rule of that section that the document breaks (Richard,
    2026-11-29: "Yes, name DOC rules")."""
    for vector in REFUSED + REFUSED_TEXTS:
        assert "CONF-1" not in vector["breaks"]
    for path in sorted((ROOT / "src" / "flint").rglob("*.py")):
        assert "CONF-1" not in path.read_text(encoding="utf-8"), path


def test_text_that_is_not_a_json_document_is_refused_by_the_rule_that_it_breaks() -> None:
    assert check_text("{not json") == {"document": "refused", "rules": ["DOC-1"]}
    assert check_text("") == {"document": "refused", "rules": ["DOC-1"]}
    assert check_text('{"head": {}, "head": {}}') == {"document": "refused", "rules": ["DOC-2"]}
    assert check_text("[1e400]") == {"document": "refused", "rules": ["DOC-3"]}
    assert check_text("[]") == {"document": "refused", "rules": ["DOC-6"]}
    assert check([]) == {"document": "refused", "rules": ["DOC-6"]}
    assert check({"head": None, "body": _good()["body"]}) == {"document": "refused", "rules": ["DOC-13"]}
    assert check({"head": _good()["head"], "body": None}) == {"document": "refused", "rules": ["DOC-7"]}


def test_a_verdict_that_has_not_the_form_of_one_is_refused_by_a_rule_of_section_8() -> None:
    """``DOC-17`` asks for a list, each verdict in it about the body.  The
    form of a verdict has its own rules, ``VER-1`` to ``VER-5``."""
    document = _good()
    document["head"]["verdicts"].append({"protocol": document["head"]["hash"]})
    assert check(document) == {"document": "refused", "rules": ["VER-1"]}
    document = _good()
    document["head"]["verdicts"].append(7)
    assert check(document) == {"document": "refused", "rules": ["VER-1"]}
    document = _good()
    document["head"]["verdicts"] = {}
    assert check(document) == {"document": "refused", "rules": ["DOC-17"]}


def test_a_body_with_half_a_surrogate_pair_has_no_hash_and_is_refused() -> None:
    document = _with_body(lambda b: None)
    document["body"]["parameters"][2]["type"] = {"type": "enum", "values": ["\ud800"]}
    assert check(document) == {"document": "refused", "rules": ["DOC-4"]}


def test_a_broken_rule_is_a_value_error_that_names_its_rule() -> None:
    broken = RuleBroken("PAR-1", "a sentence")
    assert broken.rules == ["PAR-1"]
    assert isinstance(broken, ValueError)


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_refusals.py --write")
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {VECTORS_PATH}")


# -- one check for each rule ------------------------------------------------------------------------


def _rules_raised_by_each_function() -> list[tuple[str, str, str]]:
    """Each place where the model refuses with a rule written by its
    identifier: the module, the function it is in, and the rule."""
    import ast

    found: list[tuple[str, str, str]] = []
    for module in ("models.py", "protocol.py", "integrity.py"):
        tree = ast.parse((ROOT / "src" / "flint" / "model" / module).read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef):
                continue
            for node in ast.walk(function):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "RuleBroken" and node.args):
                    continue
                rule = node.args[0]
                if isinstance(rule, ast.Constant) and isinstance(rule.value, str):
                    found.append((module, function.name, rule.value))
    return found


def test_each_rule_of_sections_5_and_6_has_one_check_named_by_its_identifier() -> None:
    """A rule, its check and its vector are found by one name: ``MSG-5`` is
    checked by ``_check_msg_5`` and by no other function (Richard,
    2026-11-28; the review's M22).  PRO-1 says that a loader refuses what
    breaks a rule of the section, and has no check of its own.  PRO-4, the
    form of a name, is ``check_name``.  MSG-1 has two halves: one about a
    message alone, checked when the message is made, and one about the
    roles of the protocol."""
    text = SPECIFICATION.read_text(encoding="utf-8")
    sections = text[text.index("## 5. The model"):text.index("## 7. The protocol document")]
    rules = set(re.findall(r"^\*\*([A-Z]+-[0-9]+)\.\*\*", sections, flags=re.MULTILINE))
    # PRO-1 and TYP-6 say that a loader refuses what breaks a rule of their
    # section; neither has a check of its own.
    assert rules == set(LOADER_RULES) - {"CONF-4"} - set(DOCUMENT_RULES) - set(VERDICT_RULES) | {"PRO-1", "TYP-6"}

    raised = _rules_raised_by_each_function()
    for module, function, rule in raised:
        expected = "check_name" if rule == "PRO-4" else "_check_" + rule.lower().replace("-", "_")
        assert function == expected, f"{module}: {function} refuses with {rule}"
    assert {rule for _, _, rule in raised} == rules - {"PRO-1", "TYP-6"}
    # One function for a rule, but for the two halves of MSG-1.
    places = {(module, function) for module, function, rule in raised}
    by_rule = {rule: sorted(place for place in places if place[1].endswith(rule.lower().replace("-", "_"))) for rule in rules - {"PRO-1", "PRO-4", "TYP-6"}}
    for rule, where in by_rule.items():
        assert len(where) == (2 if rule == "MSG-1" else 1), (rule, where)


def test_the_checks_of_a_whole_protocol_run_in_the_order_of_the_specification() -> None:
    """The order is what decides which rule a refusal names when a
    protocol breaks two.  The specification asks no order of a loader; the
    reference has this one."""
    import ast
    import inspect

    from flint.model.protocol import Protocol

    tree = ast.parse(inspect.getsource(Protocol))
    [check_rules] = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "_check_rules"]
    called = [node.func.attr for node in ast.walk(check_rules) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
    assert called == [
        "_check_pro_2", "_check_pro_3",
        "_check_rol_1", "_check_rol_2", "_check_rol_3",
        "_check_typ_5",
        "_check_par_1", "_check_par_7", "_check_par_8",
        "_check_msg_1", "_check_msg_2", "_check_msg_3", "_check_msg_4", "_check_msg_5", "_check_msg_6", "_check_msg_7",
        "_check_msg_8", "_check_msg_9",
    ]
