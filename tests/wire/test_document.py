"""A protocol as a document (``spall.document``): a head and a body.

Decided on 2026-11-24 (``docs/founding.md``, "The language"): the protocol
document has a head and a body.  The body is the canonical form the hash is
taken of (``spall.identity.canonical_form``); the head carries what is not
part of the protocol's identity.  These tests hold the reader and the writer
to it:

* every protocol in the charter files under ``tests/`` and ``specs/`` reads
  back from its body to a protocol with the same canonical form and the same
  hash, and from its whole document, as JSON text, with its instructions and
  the bodies of its role types;
* the order of the body's entries does not matter;
* the body's own shape is checked, each refusal naming what is wrong;
* the head: its hash is the hash of the body, what it carries changes no
  hash, and a head that does not fit its body is refused.

That the model refuses a body describing a protocol that breaks a rule is
``test_protocol_rules.py``'s.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spall.charter import compile_charter
from spall.document import (
    load_protocol_document,
    load_protocol_file,
    protocol_document,
    protocol_from_body,
    protocol_from_document,
)
from spall.identity import FORM, canonical_form, content_hash
from spall.models import Protocol

ROOT = Path(__file__).parents[2]


def _corpus() -> list[tuple[str, Protocol]]:
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in compile_charter(path.read_text()).items():
            found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    return found


CORPUS = _corpus()

GOOD = """protocol P {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; e: String @external; v: String; }
  messages {
    a -> b.Open { in id; in e; out v; }
  }
}
"""


def _good() -> dict[str, Any]:
    return canonical_form(compile_charter(GOOD)["P"])


def test_the_corpus_is_not_empty() -> None:
    assert len(CORPUS) >= 40


@pytest.mark.parametrize(("where", "protocol"), CORPUS, ids=[w for w, _ in CORPUS])
def test_a_protocol_reads_back_from_its_canonical_form(where: str, protocol: Protocol) -> None:
    document = canonical_form(protocol)
    read = protocol_from_body(document)
    assert canonical_form(read) == document
    assert content_hash(read) == content_hash(protocol)
    whole = protocol_document(protocol)
    assert whole["body"] == document
    assert whole["head"]["hash"] == content_hash(protocol)
    from_text = load_protocol_document(json.dumps(whole))
    assert content_hash(from_text) == content_hash(protocol)
    # what the head carries comes back with the protocol
    assert {m.name: m.instruction for m in from_text.messages} == {m.name: m.instruction for m in protocol.messages}
    assert {t.name: t.metadata for t in from_text.role_types} == {t.name: t.metadata for t in protocol.role_types}


def test_the_order_of_the_entries_does_not_change_the_protocol_read() -> None:
    document = _good()
    reversed_document = {
        **document,
        "roles": document["roles"][::-1],
        "parameters": document["parameters"][::-1],
        "messages": [{**m, "in": m["in"][::-1]} for m in document["messages"]],
    }
    assert reversed_document != document
    assert content_hash(protocol_from_body(reversed_document)) == content_hash(protocol_from_body(document))


def test_a_file_is_read_as_a_charter_or_as_a_document(tmp_path: Path) -> None:
    charter = tmp_path / "p.charter"
    charter.write_text(GOOD)
    document = tmp_path / "p.json"
    document.write_text(json.dumps(protocol_document(compile_charter(GOOD)["P"])))
    assert content_hash(load_protocol_file(charter)) == content_hash(load_protocol_file(document))


def test_a_member_written_twice_in_the_text_is_refused() -> None:
    text = json.dumps(protocol_document(compile_charter(GOOD)["P"])).replace('"name": "P"', '"name": "P", "name": "Q"')
    assert text.count('"name": "Q"') == 1
    with pytest.raises(ValueError, match="the member 'name' is written twice in one object"):
        load_protocol_document(text)


@pytest.mark.parametrize(("change", "sentence"), [
    (lambda d: d.pop("messages"), "the body: the member 'messages' is missing"),
    (lambda d: d.update(note="x"), "the body: the member 'note' is not one a protocol document has"),
    (lambda d: d.update(form="another/1"), f"the body: the form 'another/1' is not '{FORM}', the one this reads"),
    (lambda d: d.update(roles={"a": "agent"}), "roles: a list is expected, not dict"),
    (lambda d: d["roles"][0].pop("type"), "a role: the member 'type' is missing"),
    (lambda d: d["parameters"][0].update(datatype={}), "a parameter: the member 'datatype' is not one a protocol document has"),
    (lambda d: d["parameters"][0].pop("key"), "a parameter: the member 'key' is missing"),
    (lambda d: d["parameters"][0].update(type={"kind": "nothing"}), "parameter 'e': invalid datatype"),
    (lambda d: d["messages"][0].pop("nil"), "a message: the member 'nil' is missing"),
    (lambda d: d["messages"][0].update(instruction="x"), "a message: the member 'instruction' is not one a protocol document has"),
    (lambda d: d["messages"][0].update(out="v"), "message 'Open', 'out': a list is expected, not str"),
], ids=[
    "a missing member", "an unknown member", "another form", "roles not a list", "a role without its type",
    "the legacy member of a parameter", "a parameter without its key flag", "an unknown type",
    "a message without nil", "an instruction", "an adornment not a list",
])
def test_the_shape_of_the_document_is_checked(change: Any, sentence: str) -> None:
    document = json.loads(json.dumps(_good()))
    change(document)
    with pytest.raises(ValueError) as refused:
        protocol_from_body(document)
    assert sentence in str(refused.value)


def test_what_is_not_an_object_is_refused() -> None:
    with pytest.raises(ValueError, match="the body: an object is expected, not list"):
        protocol_from_body([])


def test_a_document_that_names_text_as_a_type_is_refused() -> None:
    """``Text`` is not a type: ``String`` is the one name for a string of any
    length (decided 2026-11-24).  The model refuses it, so the document does."""
    document = _good()
    typed = next(p for p in document["parameters"] if p["name"] == "v")
    assert typed["type"] == {"kind": "scalar", "name": "String"}
    typed["type"] = {"kind": "scalar", "name": "Text"}
    with pytest.raises(ValueError, match="Text"):
        protocol_from_body(document)



# -- the head and the body -----------------------------------------------------------------

CARRIED = """roleType Human {{ interactive: {interactive}; desk: "{desk}"; }}
roleType Senior extends Human
protocol Review {{
  roles {{ author: Agent; reviewer: Senior; }}
  bindings {{ id: String @key; draft: String; verdict: String; }}
  messages {{
    /// {instruction}
    author -> reviewer.Submit {{ out id; out draft; }}
    reviewer -> author.Decide {{ in id; in draft; out verdict; }}
  }}
}}
"""


def _carried(interactive: str = "true", desk: str = "north", instruction: str = "Send the draft for review.") -> Protocol:
    return compile_charter(CARRIED.format(interactive=interactive, desk=desk, instruction=instruction))["Review"]


def _whole() -> dict[str, Any]:
    return json.loads(json.dumps(protocol_document(_carried())))


def test_the_document_is_a_head_and_a_body() -> None:
    protocol = _carried()
    document = protocol_document(protocol)
    assert set(document) == {"head", "body"}
    assert document["body"] == canonical_form(protocol)
    assert document["head"] == {
        "hash": content_hash(protocol),
        "roleTypes": {"Human": {"interactive": True, "desk": "north"}},
        "instructions": {"Submit": "Send the draft for review."},
    }


def test_the_head_holds_only_what_there_is_to_carry() -> None:
    """A role type with no body and a message with no instruction have no
    entry; a protocol with neither has a head of its hash alone."""
    plain = compile_charter(GOOD)["P"]
    assert protocol_document(plain)["head"] == {"hash": content_hash(plain)}
    head = protocol_document(_carried())["head"]
    assert "Senior" not in head["roleTypes"] and "Decide" not in head["instructions"]


def test_the_document_reads_back_with_what_the_head_carries() -> None:
    protocol = _carried()
    read = protocol_from_document(_whole())
    assert content_hash(read) == content_hash(protocol)
    assert {m.name: m.instruction for m in read.messages} == {"Submit": "Send the draft for review.", "Decide": ""}
    assert {t.name: t.metadata for t in read.role_types} == {
        "Human": {"interactive": True, "desk": "north"}, "Senior": {},
    }
    assert protocol_document(read) == protocol_document(protocol)


def test_the_body_alone_reads_to_the_protocol_without_what_the_head_carries() -> None:
    read = protocol_from_body(_whole()["body"])
    assert content_hash(read) == content_hash(_carried())
    assert all(m.instruction == "" for m in read.messages)
    assert all(t.metadata == {} for t in read.role_types)


@pytest.mark.parametrize("other", [
    {"interactive": "false"}, {"desk": "south"}, {"instruction": "Hand the draft over."},
], ids=["a role type's entry", "another entry", "an instruction"])
def test_what_the_head_carries_changes_no_hash(other: dict[str, str]) -> None:
    one, two = protocol_document(_carried()), protocol_document(_carried(**other))
    assert one["head"] != two["head"]
    assert one["body"] == two["body"]
    assert one["head"]["hash"] == two["head"]["hash"]


def test_a_head_changed_by_hand_is_read_and_the_hash_stays() -> None:
    document = _whole()
    document["head"]["roleTypes"]["Senior"] = {"level": 3, "ratio": 0.5}
    document["head"]["instructions"]["Decide"] = "Say yes or no."
    read = protocol_from_document(document)
    assert content_hash(read) == document["head"]["hash"]
    assert next(t for t in read.role_types if t.name == "Senior").metadata == {"level": 3, "ratio": 0.5}
    assert next(m for m in read.messages if m.name == "Decide").instruction == "Say yes or no."


@pytest.mark.parametrize(("change", "sentence"), [
    (lambda d: d.pop("head"), "the document: the member 'head' is missing"),
    (lambda d: d.pop("body"), "the document: the member 'body' is missing"),
    (lambda d: d.update(verdict={}), "the document: the member 'verdict' is not one a protocol document has"),
    (lambda d: d.update(head=[]), "the head: an object is expected, not list"),
    (lambda d: d["head"].pop("hash"), "the head: the member 'hash' is missing"),
    (lambda d: d["head"].update(note="x"), "the head: the member 'note' is not one a protocol document has"),
    (lambda d: d["head"].update(hash="sha256:" + "0" * 64), "is not the hash of the body"),
    (lambda d: d["body"].update(name="Audit"), "is not the hash of the body"),
    (lambda d: d["head"].update(roleTypes=[]), "the head, 'roleTypes': an object is expected, not list"),
    (lambda d: d["head"]["roleTypes"].update(Robot={"fast": True}), "the head: the role type 'Robot' is not one the body declares"),
    (lambda d: d["head"]["roleTypes"].update(Agent={"fast": True}), "the head: the role type 'Agent' is not one the body declares"),
    (lambda d: d["head"]["roleTypes"].update(Human=[1]), "the head, the role type 'Human': an object is expected, not list"),
    (lambda d: d["head"]["roleTypes"]["Human"].update(desk=None), "desk"),
    (lambda d: d["head"]["roleTypes"]["Human"].update(desk=["north"]), "desk"),
    (lambda d: d["head"]["roleTypes"]["Human"].update({"two words": 1}), "the entry name 'two words' is not a name a charter can write"),
    (lambda d: d["head"].update(instructions=[]), "the head, 'instructions': an object is expected, not list"),
    (lambda d: d["head"]["instructions"].update(Reject="No."), "the head: the message 'Reject' is not one the body has"),
    (lambda d: d["head"]["instructions"].update(Submit=7), "the head: the instruction of 'Submit' is not a string"),
], ids=[
    "no head", "no body", "a third member", "a head that is a list", "no hash", "an unknown member of the head",
    "another hash", "a body changed under its hash", "role types not an object", "a role type the body lacks",
    "the built-in type", "a body that is a list", "an entry that is null", "an entry that is a list",
    "an entry name a charter cannot write", "instructions not an object", "a message the body lacks",
    "an instruction that is a number",
])
def test_a_head_that_does_not_fit_is_refused(change: Any, sentence: str) -> None:
    document = _whole()
    change(document)
    with pytest.raises(ValueError) as refused:
        protocol_from_document(document)
    assert sentence in str(refused.value)


def test_a_body_handed_in_as_a_document_is_refused() -> None:
    with pytest.raises(ValueError, match="the document: the member 'body' is missing"):
        protocol_from_document(_whole()["body"])
    with pytest.raises(ValueError, match="the body: the member 'form' is missing"):
        protocol_from_body(_whole())


def test_a_file_that_holds_a_body_alone_is_refused(tmp_path: Path) -> None:
    alone = tmp_path / "p.json"
    alone.write_text(json.dumps(_good()))
    with pytest.raises(ValueError, match="the document: the member 'body' is missing"):
        load_protocol_file(alone)
