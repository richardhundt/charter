"""What a name is (PRO-4 of the specification, decided on 2026-11-26).

A name in a protocol is one or more parts joined by single dots.  Each part
begins with a letter ``A`` to ``Z`` or ``a`` to ``z`` and goes on with such
letters, the digits ``0`` to ``9`` and ``_``.  An author declares a name of
one part.  Composition writes a name of an included protocol with the alias
in front: ``review.Decision``.  The model checks every name, so a document
cannot hold a protocol with any other.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.document import protocol_document, protocol_from_body, protocol_from_document
from flint.model.identity import canonical_form
from flint.model.models import RuleBroken, is_name, is_part

ROOT = Path(__file__).resolve().parents[2]

NAMES = ["a", "Z", "unit_price", "item2", "Decision", "review.Decision", "a.b.c", "x_", "A1.b2"]
NOT_NAMES = [
    "", "unit price", "größe", "9lives", "_x", "a-b", "a..b", ".a", "a.", "a.9", "a. b", "a\nb", "a/b", "a$", "id 😀",
    " a", "a ", "\ud800", None, 7, ["a"], True,
]


@pytest.mark.parametrize("name", NAMES)
def test_what_is_a_name(name: str) -> None:
    assert is_name(name)


@pytest.mark.parametrize("name", NOT_NAMES, ids=[repr(n) for n in NOT_NAMES])
def test_what_is_not_a_name(name: Any) -> None:
    assert not is_name(name)


def test_a_part_has_no_dot() -> None:
    assert is_part("Decision") and not is_part("review.Decision") and not is_part("")


STRING = {"type": "scalar", "name": "String"}


def _sorted(body: dict[str, Any]) -> dict[str, Any]:
    """*body* with each list in the order of names, as the canonical form
    has it.  The names here are plain, so Python's own order is that order."""
    for member in ("roles", "parameters", "messages", "roleTypes"):
        body[member].sort(key=lambda entry: entry["name"])
    body["kinds"].sort()
    for message in body["messages"]:
        for adornment in ("in", "out", "nil"):
            message[adornment].sort()
    return body


def _body() -> dict[str, Any]:
    """A protocol with one name of each kind, in canonical form."""
    return _sorted({
        "form": "flint.protocol/1", "name": "P",
        "roles": [{"name": "a", "type": "Human"}, {"name": "b", "type": "Agent"}],
        "parameters": [
            {"name": "id", "is": "out", "key": True, "type": STRING},
            {"name": "who", "is": "out", "key": False, "type": {"type": "ref", "of": "Person"}},
            {"name": "box", "is": "out", "key": False, "type": {"type": "struct", "fields": [{"name": "w", "type": STRING}]}},
        ],
        "messages": [{"name": "M", "sender": "a", "receiver": "b", "in": [], "out": ["box", "id", "who"], "nil": []}],
        "roleTypes": [{"name": "Human", "extends": "Agent"}],
        "kinds": ["Person"],
    })


def _renamed(kind: str, name: Any) -> dict[str, Any]:
    """``_body()`` with its name of *kind* replaced by *name*, and every
    reference to it with it."""
    body = _body()
    by_name = {p["name"]: p for p in body["parameters"]}
    role = next(r for r in body["roles"] if r["name"] == "a")
    if kind == "protocol":
        body["name"] = name
    elif kind == "role":
        role["name"] = name
        body["messages"][0]["sender"] = name
    elif kind == "role type":
        body["roleTypes"][0]["name"] = name
        role["type"] = name
    elif kind == "parameter":
        by_name["who"]["name"] = name
        body["messages"][0]["out"] = ["box", "id", name]
    elif kind == "message":
        body["messages"][0]["name"] = name
    elif kind == "kind":
        body["kinds"] = [name]
        by_name["who"]["type"]["of"] = name
    elif kind == "field of a struct":
        by_name["box"]["type"]["fields"][0]["name"] = name
    return _sorted(body) if isinstance(name, str) else body


KINDS = {
    "protocol": "a protocol", "role": "a role", "role type": "a role type", "parameter": "a parameter",
    "message": "a message", "kind": "a kind", "field of a struct": "a field of a struct",
}


def test_the_body_with_one_name_of_each_kind_is_read() -> None:
    assert canonical_form(protocol_from_body(_body())) == _body()


@pytest.mark.parametrize("kind", sorted(KINDS))
@pytest.mark.parametrize("name", ["unit price", "größe", "9lives", "_x", "a..b", ""], ids=repr)
def test_every_kind_of_name_is_held_to_the_form(kind: str, name: str) -> None:
    with pytest.raises(RuleBroken) as refused:
        protocol_from_body(_renamed(kind, name))
    assert f"{KINDS[kind]}: the name {name!r} is not one or more parts joined by '.', each a letter, then letters, digits and '_'" in str(refused.value)


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_every_kind_of_name_can_have_several_parts(kind: str) -> None:
    """The rule is one rule for the seven kinds of name."""
    body = _renamed(kind, "zz.Part")
    protocol = protocol_from_body(body)
    assert canonical_form(protocol) == body


def test_composition_writes_names_of_several_parts_and_they_are_names() -> None:
    """The names that an ``include`` writes for the included protocol's own
    roles, parameters and messages: the alias, a dot, the name."""
    source = (ROOT / "tests" / "bspl" / "protocols" / "composition.charter").read_text(encoding="utf-8")
    composed = [p for p in compile_charter(source).values() if any("." in m.name for m in p.messages)]
    assert composed, "the fixture has a composed protocol"
    for protocol in composed:
        names = [protocol.name] + [r.name for r in protocol.roles] + [p.name for p in protocol.parameters] + [m.name for m in protocol.messages]
        assert all(is_name(name) for name in names)
        assert any(not is_part(name) for name in names)
        document = json.loads(json.dumps(protocol_document(protocol)))
        assert protocol_from_document(document).content_hash == protocol.content_hash
