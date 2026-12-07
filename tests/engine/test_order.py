"""The order of every list in an answer of the engine.

Decided on 2026-11-26: each list has one order, which follows from names
and from the record, and never from the order in which the parts of the
protocol were written or are held.  So one protocol gives one answer,
however it was built: compiled from its charter, read from its document, or
built by other code that holds its lists in another order.  (A document
whose lists are in another order is not read at all: a body is exactly the
canonical form, decided the same day.)

Decided on 2026-11-27: the model itself holds each list of a protocol in
the order of names, whatever order it is handed in.  The three ways to build
the protocol below now give one value, so the tests here hold the stated
orders, and that the order in which a protocol is written reaches nothing.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from charter.ail import Charters
from charter.document import ProtocolDocument
from charter.engine import Engine
from charter.model.models import RuleBroken, StructType
from charter.model.protocol import Protocol
from charter.adapters.json_schema import message_schema

# Declared against the order of names on purpose: messages, parameters and
# the fields of the struct.
WRITTEN = Charters().compile("""protocol Race {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; z: String; m: String; box: { w: String; d: String; }; }
  messages {
    a -> b.Open { out id; out box; }
    b -> c.Two { in id; out z; out m; }
    a -> c.One { in id; out z; out m; }
    a -> b.Again { out id; out box; }
  }
}""")["Race"]


def _held_in_reverse(protocol: Protocol) -> Protocol:
    """*protocol* built again with every list handed in in the opposite
    order, as other code could build it.  It is the same protocol, and the
    model holds it in the same way."""
    parameters = []
    for p in reversed(protocol.parameters):
        if isinstance(p.type, StructType):
            p = replace(p, type=StructType(fields=list(reversed(p.type.fields))))
        parameters.append(p)
    messages = [replace(m, parameters=list(reversed(m.parameters))) for m in reversed(protocol.messages)]
    return replace(protocol, roles=list(reversed(protocol.roles)), parameters=parameters, messages=messages)


def _reversed_document(protocol: Protocol) -> dict[str, Any]:
    """The document of *protocol* with every list of its body in the
    opposite order."""
    document = json.loads(json.dumps(ProtocolDocument(protocol).to_json()))
    body = document["body"]
    for member in ("roles", "parameters", "messages"):
        body[member].reverse()
    for message in body["messages"]:
        for adornment in ("in", "out", "nil"):
            message[adornment].reverse()
    for parameter in body["parameters"]:
        if parameter["type"]["type"] == "struct":
            parameter["type"]["fields"].reverse()
    return document


FORMS = {
    "compiled from the charter": WRITTEN,
    "read from its document": ProtocolDocument.from_json(json.loads(json.dumps(ProtocolDocument(WRITTEN).to_json()))).protocol,
    "held with its lists reversed": _held_in_reverse(WRITTEN),
}
H = WRITTEN.content_hash
BOX = {"w": "1", "d": "2"}


def test_the_three_forms_are_one_protocol_held_in_one_order() -> None:
    assert {p.content_hash for p in FORMS.values()} == {H}
    first, *others = FORMS.values()
    for other in others:
        assert other == first
    assert [m.name for m in first.messages] == ["Again", "One", "Open", "Two"]
    assert [p.name for p in first.parameters] == ["box", "id", "m", "z"]


def test_a_document_with_its_lists_in_another_order_is_not_read() -> None:
    with pytest.raises(RuleBroken, match="the list is not in the order of names") as refused:
        ProtocolDocument.from_json(_reversed_document(WRITTEN)).protocol
    assert refused.value.rules == ["DOC-10"]


def _transaction(message: str, keys: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    return {"protocol": H, "message": message, "keys": keys, "out": out}


def _answers(protocol: Protocol) -> dict[str, Any]:
    start = Engine(protocol).initial_record({})
    opened = Engine(protocol).step(start, _transaction("Open", {}, {"id": "r-1", "box": BOX}))["record"]
    one = Engine(protocol).step(opened, _transaction("One", {"id": "r-1"}, {"z": "z1", "m": "m1"}))["record"]
    return {
        "templates at the start": Engine(protocol).enabled(start, "a"),
        "templates after Open": Engine(protocol).enabled(opened, "a"),
        "refused": Engine(protocol).decide(start, _transaction("One", {"id": "r-1"}, {"z": "z1", "m": "m1"})),
        "malformed": Engine(protocol).decide(start, _transaction("Open", {"id": "r-1"}, {"box": {"x": 1}, "z": 1, "a": 1})),
        "a struct with no field": Engine(protocol).decide(start, _transaction("Open", {}, {"id": "r-1", "box": {}})),
        "conflict": Engine(protocol).decide(one, _transaction("Two", {"id": "r-1"}, {"z": "z2", "m": "m2"})),
        "the published schema": message_schema(next(m for m in protocol.messages if m.name == "One"), protocol),
        "the schema of the struct": message_schema(next(m for m in protocol.messages if m.name == "Open"), protocol),
    }


EXPECTED = {
    "templates at the start": [
        {"protocol": H, "message": "Again", "keys": {}, "in": {}, "supply": ["box", "id"]},
        {"protocol": H, "message": "Open", "keys": {}, "in": {}, "supply": ["box", "id"]},
    ],
    "templates after Open": [
        {"protocol": H, "message": "One", "keys": {"id": "r-1"}, "in": {}, "supply": ["m", "z"]},
    ],
    "refused": {"outcome": "refused", "reasons": [{"parameter": "id", "reason": "unknown"}]},
    "malformed": {"outcome": "malformed", "problems": [
        {"problem": "not expected", "at": ["keys", "id"]},
        {"problem": "missing", "at": ["out", "id"]},
        {"problem": "not expected", "at": ["out", "a"]},
        {"problem": "not expected", "at": ["out", "z"]},
        {"problem": "missing", "at": ["out", "box", "d"]},
    ]},
    "a struct with no field": {"outcome": "malformed", "problems": [{"problem": "missing", "at": ["out", "box", "d"]}]},
    "conflict": {"outcome": "conflict", "collisions": [
        {"parameter": "m", "message": "One", "keys": {"id": "r-1"}},
        {"parameter": "z", "message": "One", "keys": {"id": "r-1"}},
    ]},
}


@pytest.mark.parametrize("form", sorted(FORMS))
def test_each_list_is_in_its_stated_order_however_the_protocol_was_built(form: str) -> None:
    answers = _answers(FORMS[form])
    for name, expected in EXPECTED.items():
        assert answers[name] == expected, name
    assert answers["the published schema"]["required"] == ["m", "z"]
    assert answers["the schema of the struct"]["required"] == ["box", "id"]
    assert answers["the schema of the struct"]["properties"]["box"]["required"] == ["d", "w"]


def test_the_three_forms_give_equal_answers() -> None:
    first, *others = [_answers(protocol) for protocol in FORMS.values()]
    for other in others:
        assert other == first


def test_the_reasons_of_a_refusal_are_by_name() -> None:
    """``Two`` adorns ``z`` before ``m``; the role that already knows both is
    told ``m`` first."""
    protocol = WRITTEN
    start = Engine(protocol).initial_record({})
    opened = Engine(protocol).step(start, _transaction("Open", {}, {"id": "r-1", "box": BOX}))["record"]
    one = Engine(protocol).step(opened, _transaction("One", {"id": "r-1"}, {"z": "z1", "m": "m1"}))["record"]
    again = Engine(protocol).decide(one, _transaction("One", {"id": "r-1"}, {"z": "z2", "m": "m2"}))
    assert again == {"outcome": "refused", "reasons": [
        {"parameter": "m", "reason": "already known"}, {"parameter": "z", "reason": "already known"},
    ]}


def test_the_choices_of_a_key_follow_the_cells_of_the_record() -> None:
    """Two enactments cannot share a record, so the choices of one key are
    shown on a protocol whose key below the entry key takes several values:
    they come in the order of the cells of the record (``ORD-5``,
    ``REC-22``), which is not the order in which the record got them.  The
    round ``zz`` was accepted first, and the round ``aa`` is offered first."""
    rounds = Charters().compile("""protocol Rounds {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key; r: String @key; note: String; reply: String; }
      messages { a -> b.Ask { out id; } a -> b.Round { in id; out r; out note; } b -> a.Reply { in id; in r; out reply; } }
    }""")["Rounds"]
    h = rounds.content_hash
    record = Engine(rounds).initial_record({})
    for message, keys, out in (
        ("Ask", {}, {"id": "t"}), ("Round", {"id": "t"}, {"r": "zz", "note": "first"}), ("Round", {"id": "t"}, {"r": "aa", "note": "second"}),
    ):
        record = Engine(rounds).step(record, {"protocol": h, "message": message, "keys": keys, "out": out})["record"]
    assert [cell["keys"] for cell in record["cells"]] == [{}, {"r": "aa"}, {"r": "zz"}]
    assert [t["keys"]["r"] for t in Engine(rounds).enabled(record, "b")] == ["aa", "zz"]


def test_by_name_is_by_utf_16_code_units_as_rfc_8785_has_it() -> None:
    """Decided on 2026-11-26.  A name with a character above U+FFFF comes
    before one with U+E000, which Python's own order of strings puts first.
    No name of a protocol can hold such a character (PRO-4), but a
    transaction can carry any member, and the engine lists what is not
    expected by name."""
    private, astral = "\ue000", "\U00010000"
    start = Engine(WRITTEN).initial_record({})
    odd = Engine(WRITTEN).decide(start, _transaction("Open", {}, {"id": "r-1", "box": BOX, private: 1, astral: 2, "zz": 3}))
    assert odd == {"outcome": "malformed", "problems": [
        {"problem": "not expected", "at": ["out", "zz"]},
        {"problem": "not expected", "at": ["out", astral]},
        {"problem": "not expected", "at": ["out", private]},
    ]}
    assert sorted(["zz", astral, private]) == ["zz", private, astral]      # Python's own order differs
