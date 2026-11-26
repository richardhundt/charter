"""The order of every list in an answer of the engine.

Decided on 2026-11-26: each list has one order, which follows from names
and from the state, and never from the order in which the parts of the
protocol were written or are held.  So one protocol gives one answer,
however it was built: compiled from its charter, read from its document, or
built by other code that holds its lists in another order.  (A document
whose lists are in another order is not read at all: a body is exactly the
canonical form, decided the same day.)
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.document import protocol_document, protocol_from_body as _from_body, protocol_from_document
from flint.engine import decide, enabled, initial_state, step
from flint.model.models import Protocol, RecordType
from flint.model.schema import message_schema

# Declared against the order of names on purpose: messages, parameters and
# the fields of the record.
WRITTEN = compile_charter("""protocol Race {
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
    """*protocol* with every list it holds in the opposite order, as other
    code could build it.  It is the same protocol: the hash is of the
    canonical form, which sorts."""
    parameters = []
    for p in reversed(protocol.parameters):
        if isinstance(p.datatype, RecordType):
            p = replace(p, datatype=RecordType(fields=list(reversed(p.datatype.fields))))
        parameters.append(p)
    messages = [replace(m, parameters=list(reversed(m.parameters))) for m in reversed(protocol.messages)]
    return replace(protocol, roles=list(reversed(protocol.roles)), parameters=parameters, messages=messages)


def _reversed_document(protocol: Protocol) -> dict[str, Any]:
    """The document of *protocol* with every list of its body in the
    opposite order."""
    document = json.loads(json.dumps(protocol_document(protocol)))
    body = document["body"]
    for member in ("roles", "parameters", "messages"):
        body[member].reverse()
    for message in body["messages"]:
        for adornment in ("in", "out", "nil"):
            message[adornment].reverse()
    for parameter in body["parameters"]:
        if parameter["type"]["kind"] == "record":
            parameter["type"]["fields"].reverse()
    return document


FORMS = {
    "compiled from the charter": WRITTEN,
    "read from its document": protocol_from_document(json.loads(json.dumps(protocol_document(WRITTEN)))),
    "held with its lists reversed": _held_in_reverse(WRITTEN),
}
H = WRITTEN.content_hash
BOX = {"w": "1", "d": "2"}


def test_the_three_forms_are_one_protocol_held_in_three_orders() -> None:
    assert {p.content_hash for p in FORMS.values()} == {H}
    orders = {name: [m.name for m in p.messages] for name, p in FORMS.items()}
    assert len({tuple(order) for order in orders.values()}) == 3, orders


def test_a_document_with_its_lists_in_another_order_is_not_read() -> None:
    with pytest.raises(ValueError, match="the body is not the canonical form of protocol 'Race'"):
        protocol_from_document(_reversed_document(WRITTEN))


def _transaction(message: str, keys: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    return {"protocol": H, "message": message, "keys": keys, "out": out}


def _answers(protocol: Protocol) -> dict[str, Any]:
    start = initial_state(protocol, {})
    opened = step(protocol, start, _transaction("Open", {}, {"id": "r-1", "box": BOX}))["state"]
    one = step(protocol, opened, _transaction("One", {"id": "r-1"}, {"z": "z1", "m": "m1"}))["state"]
    return {
        "templates at the start": enabled(protocol, start, "a"),
        "templates after Open": enabled(protocol, opened, "a"),
        "refused": decide(protocol, start, _transaction("One", {"id": "r-1"}, {"z": "z1", "m": "m1"})),
        "malformed": decide(protocol, start, _transaction("Open", {"id": "r-1"}, {"box": {"x": 1}, "z": 1, "a": 1})),
        "a record with no field": decide(protocol, start, _transaction("Open", {}, {"id": "r-1", "box": {}})),
        "conflict": decide(protocol, one, _transaction("Two", {"id": "r-1"}, {"z": "z2", "m": "m2"})),
        "the published schema": message_schema(next(m for m in protocol.messages if m.name == "One"), protocol),
        "the schema of the record": message_schema(next(m for m in protocol.messages if m.name == "Open"), protocol),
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
    "a record with no field": {"outcome": "malformed", "problems": [{"problem": "missing", "at": ["out", "box", "d"]}]},
    "conflict": {"outcome": "conflict", "collisions": [
        {"parameter": "m", "slot": {"message": "One", "keys": {"id": "r-1"}}},
        {"parameter": "z", "slot": {"message": "One", "keys": {"id": "r-1"}}},
    ]},
}


@pytest.mark.parametrize("form", sorted(FORMS))
def test_each_list_is_in_its_stated_order_however_the_protocol_was_built(form: str) -> None:
    answers = _answers(FORMS[form])
    for name, expected in EXPECTED.items():
        assert answers[name] == expected, name
    assert answers["the published schema"]["required"] == ["m", "z"]
    assert answers["the schema of the record"]["required"] == ["box", "id"]
    assert answers["the schema of the record"]["properties"]["box"]["required"] == ["d", "w"]


def test_the_three_forms_give_equal_answers() -> None:
    first, *others = [_answers(protocol) for protocol in FORMS.values()]
    for other in others:
        assert other == first


def test_the_reasons_of_a_refusal_are_by_name() -> None:
    """``Two`` adorns ``z`` before ``m``; the role that already knows both is
    told ``m`` first."""
    protocol = WRITTEN
    start = initial_state(protocol, {})
    opened = step(protocol, start, _transaction("Open", {}, {"id": "r-1", "box": BOX}))["state"]
    one = step(protocol, opened, _transaction("One", {"id": "r-1"}, {"z": "z1", "m": "m1"}))["state"]
    again = decide(protocol, one, _transaction("One", {"id": "r-1"}, {"z": "z2", "m": "m2"}))
    assert again == {"outcome": "refused", "reasons": [
        {"parameter": "m", "reason": "already known"}, {"parameter": "z", "reason": "already known"},
    ]}


def test_the_choices_of_a_key_follow_the_state_and_not_names() -> None:
    """Two enactments cannot share a line, so the choices of one key are
    shown on a protocol whose key below the entry key takes several values:
    they come in the order in which the role first saw them."""
    rounds = compile_charter("""protocol Rounds {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key; r: String @key; note: String; reply: String; }
      messages { a -> b.Ask { out id; } a -> b.Round { in id; out r; out note; } b -> a.Reply { in id; in r; out reply; } }
    }""")["Rounds"]
    h = rounds.content_hash
    state = initial_state(rounds, {})
    for message, keys, out in (
        ("Ask", {}, {"id": "t"}), ("Round", {"id": "t"}, {"r": "zz", "note": "first"}), ("Round", {"id": "t"}, {"r": "aa", "note": "second"}),
    ):
        state = step(rounds, state, {"protocol": h, "message": message, "keys": keys, "out": out})["state"]
    assert [t["keys"]["r"] for t in enabled(rounds, state, "b")] == ["zz", "aa"]


def test_by_name_is_by_utf_16_code_units_as_rfc_8785_has_it() -> None:
    """Decided on 2026-11-26.  A name with a character above U+FFFF comes
    before one with U+E000, which Python's own order of strings puts first.
    A charter cannot write such names; a document can."""
    private, astral = "", "\U00010000"
    string = {"kind": "scalar", "name": "String"}
    protocol = protocol_from_document(protocol_document(_from_body({
        "form": "flint.protocol/1", "name": "P",
        "roles": [{"name": "a", "type": "Agent"}, {"name": "b", "type": "Agent"}],
        "parameters": [
            {"name": "id", "is": "out", "key": True, "type": string},
            {"name": astral, "is": "out", "key": False, "type": string},
            {"name": private, "is": "out", "key": False, "type": string},
        ],
        "messages": [{"name": "M", "sender": "a", "receiver": "b", "in": [], "out": ["id", astral, private], "nil": []}],
    })))
    start = initial_state(protocol, {})
    [template] = enabled(protocol, start, "a")
    assert template["supply"] == ["id", astral, private]
    assert sorted(template["supply"]) == ["id", private, astral] != template["supply"]
    empty = decide(protocol, start, {"protocol": protocol.content_hash, "message": "M", "keys": {}, "out": {}})
    assert [problem["at"][1] for problem in empty["problems"]] == ["id", astral, private]
