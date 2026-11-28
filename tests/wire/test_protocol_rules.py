"""A protocol's rules are the model's, whatever form it was written in
(record 0026, issue 116).

Each rule of the record is refused by the ``Protocol`` model built
directly, by the charter compiler and by the reader of a protocol document
(the canonical form, ``flint.document``), with the message or the parameter
named, and the nearest well-formed protocol is accepted.
A protocol with an ``@external`` parameter and no ``@external`` key is
refused in every form (record 0042).
Then every refusal of the compiler that is a rule about a protocol, not
about its text, is refused by the model too.  The Rust plane has the same
tests (``crates/flint-wire/tests/protocol_rules.rs``).
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.support import as_dict, from_dict
from flint.ail import Charters
from flint.ail import CharterError, Charters
from flint.model.protocol import Protocol
from flint.model.models import RuleBroken

GOOD = """protocol P {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; e: String @external; v: String; }
  messages {
    a -> b.Open { in id; in e; out v; }
  }
}
"""
"""The nearest well-formed protocol of every rule: ``e`` is ``@external``
and taken ``in``, and so is the key ``id`` (record 0042)."""

def _document(**changes: Any) -> dict[str, Any]:
    """``GOOD`` as its canonical document, with *changes* to its members."""
    return {**Charters().compile(GOOD)["P"].to_body(), **changes}


def _document_parameters(**changes: dict[str, Any]) -> list[dict[str, Any]]:
    return [{**p, **changes.get(p["name"], {})} for p in _document()["parameters"]]


def _document_message(**changes: Any) -> list[dict[str, Any]]:
    """``GOOD``'s one message as the document writes it, with *changes*."""
    [m] = _document()["messages"]
    return [{**m, **changes}]


def _model(**changes: Any) -> Protocol:
    """``GOOD`` built as a model directly, through its validation, with
    *changes* to its fields."""
    return from_dict(Protocol, {**as_dict(Charters().compile(GOOD)["P"]), **changes})


def _dump() -> dict[str, Any]:
    return as_dict(Charters().compile(GOOD)["P"])


def _adorned(e: str) -> list[dict[str, Any]]:
    """``GOOD``'s messages with ``e`` adorned *e*."""
    [m] = _dump()["messages"]
    return [{**m, "parameters": [{"name": "id", "is": "in"}, {"name": "e", "is": e}, {"name": "v", "is": "out"}]}]


def test_the_nearest_well_formed_protocol_is_accepted_in_every_form() -> None:
    assert _model() == Charters().compile(GOOD)["P"]
    assert Protocol.from_body(_document()).content_hash == Charters().compile(GOOD)["P"].content_hash


# -- an @external parameter is in wherever a message carries it (R-9.7-2; BSPL section 3.3) --


@pytest.mark.parametrize("adornment", ["out", "nil"])
def test_an_external_parameter_adorned_other_than_in_is_refused(adornment: str) -> None:
    sentence = f"Message 'Open': external parameter 'e' must not be adorned {adornment}"
    with pytest.raises(RuleBroken, match=sentence):
        _model(messages=_adorned(adornment))
    adorned: dict[str, list[str]] = {"in": ["id"], "out": ["v"], "nil": []}
    adorned[adornment] = sorted([*adorned[adornment], "e"])
    with pytest.raises(RuleBroken, match=sentence):
        Protocol.from_body(_document(messages=_document_message(**adorned)))
    with pytest.raises(CharterError) as refused:
        Charters().compile(GOOD.replace("in e;", f"{adornment} e;"))
    assert refused.value.rules == ["MSG-6"]
    assert "Message 'Open': external parameter 'e' must not be adorned" in str(refused.value)


# -- an @external parameter needs an @external key (record 0042; LoST III-C; BSPL 3.3) --

MINTED = GOOD.replace("id: String @key @external;", "id: String @key;").replace("in id;", "out id;")
"""Record 0026's own example, kept as the refused case: ``e`` is
``@external`` and the key ``id`` is minted by ``Open``, so no creation can
name the enactment ``e`` is for."""

NO_EXTERNAL_KEY = (
    "Parameter 'e' is external and no key is: an external value needs an external key"
)


def test_an_external_parameter_without_an_external_key_is_refused() -> None:
    [m] = _dump()["messages"]
    minted = [{**m, "parameters": [{"name": "id", "is": "out"}, *m["parameters"][1:]]}]
    with pytest.raises(RuleBroken, match=NO_EXTERNAL_KEY):
        _model(parameters=_parameters(id={"is": "out"}), messages=minted)
    with pytest.raises(RuleBroken, match=NO_EXTERNAL_KEY):
        Protocol.from_body(_document(
            parameters=_document_parameters(id={"is": "out"}),
            messages=_document_message(**{"in": ["e"], "out": ["id", "v"]}),
        ))
    # from a charter the same sentence comes with a code and a place (since 2026-11-26)
    with pytest.raises(CharterError, match=NO_EXTERNAL_KEY) as refused:
        Charters().compile(MINTED)
    assert refused.value.rules == ["PAR-7"] and refused.value.span is not None


def test_without_its_external_parameter_the_minted_key_is_accepted() -> None:
    Charters().compile(MINTED.replace(" e: String @external;", "").replace(" in e;", ""))


# -- nothing is declared twice (R-10.1-1) ----------------------------------------------


def test_a_role_declared_twice_is_refused() -> None:
    roles = _dump()["roles"]
    with pytest.raises(RuleBroken, match="Role 'a' is declared twice"):
        _model(roles=[*roles, roles[0]])
    with pytest.raises(CharterError, match="role 'a' is declared twice"):
        Charters().compile(GOOD.replace("b: Agent; }", "b: Agent; a: Agent; }"))
    with pytest.raises(RuleBroken, match="Role 'a' is declared twice"):
        Protocol.from_body(_document(roles=[*_document()["roles"], _document()["roles"][0]]))


def test_a_parameter_declared_twice_is_refused() -> None:
    parameters = _dump()["parameters"]
    with pytest.raises(RuleBroken, match="Parameter 'v' is declared twice"):
        _model(parameters=[*parameters, parameters[2]])
    with pytest.raises(CharterError, match="binding 'v' is declared twice"):
        Charters().compile(GOOD.replace("v: String; }", "v: String; v: String; }"))
    with pytest.raises(RuleBroken, match="Parameter 'v' is declared twice"):
        Protocol.from_body(_document(parameters=[*_document()["parameters"], _document_parameters()[-1]]))


def test_a_message_declared_twice_is_refused() -> None:
    [m] = _dump()["messages"]
    with pytest.raises(RuleBroken, match="Message 'Open' is declared twice"):
        _model(messages=[m, m])
    with pytest.raises(CharterError, match="Message 'Open' is declared twice"):
        Charters().compile(GOOD.replace("  }\n}", "    a -> b.Open { in id; in e; out v; }\n  }\n}"))
    with pytest.raises(RuleBroken, match="Message 'Open' is declared twice"):
        Protocol.from_body(_document(messages=_document_message() * 2))


def test_a_parameter_twice_in_one_message_is_refused() -> None:
    [m] = _dump()["messages"]
    twice = {**m, "parameters": [*m["parameters"], {"name": "v", "is": "in"}]}
    # The model holds the parameters adorned in before those adorned out.
    with pytest.raises(RuleBroken, match="Message 'Open': parameter 'v' is adorned in and out") as refused:
        _model(messages=[twice])
    assert refused.value.rules == ["MSG-3"]
    with pytest.raises(CharterError, match="Message 'Open': parameter 'v' is adorned in and out"):
        Charters().compile(GOOD.replace("out v; }", "out v; in v; }"))
    with pytest.raises(RuleBroken, match="Message 'Open': parameter 'v' is adorned in and out") as refused:
        Protocol.from_body(_document(messages=_document_message(**{"in": ["e", "id", "v"]})))
    assert refused.value.rules == ["MSG-3"]
    same = {**m, "parameters": [*m["parameters"], {"name": "v", "is": "out"}]}
    with pytest.raises(RuleBroken, match="Message 'Open': parameter 'v' appears twice") as refused:
        _model(messages=[same])
    assert refused.value.rules == ["MSG-2"]


# -- a key has no optional type (R-9.5-3) --------------------------------------------------


def test_a_key_of_optional_type_is_refused() -> None:
    parameters = _dump()["parameters"]
    [key] = [p for p in parameters if p["name"] == "id"]
    others = [p for p in parameters if p["name"] != "id"]
    optional = {**key, "type": {"type": "optional", "inner": key["type"]}}
    with pytest.raises(RuleBroken, match="parameter 'id': a key cannot have an optional type"):
        _model(parameters=[optional, *others])
    with pytest.raises(RuleBroken, match="parameter 'id': a key cannot have an optional type"):
        Protocol.from_body(_document(parameters=_document_parameters(
            id={"type": {"type": "optional", "inner": {"type": "scalar", "name": "String"}}}
        )))
    with pytest.raises(CharterError, match="parameter 'id': a key cannot have an optional type"):
        Charters().compile(GOOD.replace("id: String @key @external;", "id: String? @key @external;"))


# -- an enumeration has at least one value (spec 6.9) ---------------------------------------

_EMPTY: dict[str, Any] = {"type": "enum", "values": []}

@pytest.mark.parametrize("declared", [
    _EMPTY,
    {"type": "optional", "inner": _EMPTY},
    {"type": "list", "item": _EMPTY},
    {"type": "struct", "fields": [{"name": "f", "type": _EMPTY}]},
])
def test_an_enumeration_with_no_values_is_refused_wherever_it_is(declared: dict[str, Any]) -> None:
    # The enumeration refuses itself when it is made, so no type holds one.
    with pytest.raises(RuleBroken, match="an enumeration has at least one value"):
        _model(parameters=_parameters(v={"type": declared}))
    with pytest.raises(RuleBroken, match="parameter 'v': an enumeration has at least one value"):
        Protocol.from_body(_document(parameters=_document_parameters(v={"type": declared})))


# -- every refusal of the compiler that is a rule about a protocol --------------------------

COMPILER_RULES: list[tuple[str, str, str, dict[str, Any]]] = []
"""Filled below: name, the rule of the specification that is broken, the
charter text, and the change to ``GOOD``'s model that says the same."""


def _rule(name: str, rule: str, old: str, new: str, **changes: Any) -> None:
    assert GOOD.count(old) == 1, old
    COMPILER_RULES.append((name, rule, GOOD.replace(old, new), changes))


def _message(*parameters: tuple[str, str], sender: str = "a", receiver: str = "b") -> list[dict[str, Any]]:
    return [{
        "name": "Open", "sender": sender, "receiver": receiver,
        "parameters": [{"name": n, "is": a} for n, a in parameters],
    }]


def _parameters(**changes: dict[str, Any]) -> list[dict[str, Any]]:
    return [{**p, **changes.get(p["name"], {})} for p in _dump()["parameters"]]


_GOOD_PARAMETERS = (("id", "in"), ("e", "in"), ("v", "out"))
_rule("a role declared twice", "PRO-3", "b: Agent; }", "b: Agent; a: Agent; }",
      roles=[*_dump()["roles"], _dump()["roles"][0]])
_rule("a parameter declared twice", "PRO-3", "v: String; }", "v: String; v: String; }",
      parameters=[*_dump()["parameters"], _dump()["parameters"][2]])
_rule("a message declared twice", "PRO-3", "  }\n}", "    a -> b.Open { in id; in e; out v; }\n  }\n}",
      messages=_message(*_GOOD_PARAMETERS) * 2)
_rule("a parameter twice in one message", "MSG-3", "out v; }", "out v; in v; }",
      messages=_message(*_GOOD_PARAMETERS, ("v", "in")))
_rule("a private key", "PAR-2", "id: String @key @external;", "id: String @key @external @private;", parameters=_parameters(id={"private": True}))
_rule("a nilable key", "PAR-3", "id: String @key @external;", "id: String @key @external @nilable;", parameters=_parameters(id={"nilable": True}))
_rule("a nilable private parameter", "PAR-6", "v: String;", "v: String @private @nilable;",
      parameters=_parameters(v={"private": True, "nilable": True}))
_rule("a nilable @external parameter", "PAR-6", "e: String @external;", "e: String @external @nilable;",
      parameters=_parameters(e={"nilable": True}))
_rule("a key of optional type", "PAR-4", "id: String @key @external;", "id: String? @key @external;",
      parameters=_parameters(id={"type": {"type": "optional", "inner": {"type": "scalar", "name": "String"}}}))
_rule("an unknown sender", "MSG-1", "a -> b.Open", "c -> b.Open", messages=_message(*_GOOD_PARAMETERS, sender="c"))
_rule("an unknown receiver", "MSG-1", "a -> b.Open", "a -> c.Open", messages=_message(*_GOOD_PARAMETERS, receiver="c"))
_rule("sender and receiver the same", "MSG-1", "a -> b.Open", "a -> a.Open",
      messages=_message(*_GOOD_PARAMETERS, receiver="a"))
_rule("an unknown parameter", "MSG-2", "out v; }", "out v; out w; }", messages=_message(*_GOOD_PARAMETERS, ("w", "out")))
_rule("a key adorned nil", "MSG-5", "a -> b.Open { in id;", "a -> b.Open { in id; } a -> b.Note { nil id;",
      messages=[*_message(*_GOOD_PARAMETERS), {**_message(("id", "nil"))[0], "name": "Note"}])
_rule("an @external parameter adorned out", "MSG-6", "in e;", "out e;", messages=_adorned("out"))
_rule("an @external parameter adorned nil", "MSG-6", "in e;", "nil e;", messages=_adorned("nil"))
_rule("@role naming an unknown role", "PAR-8", "v: String;", "v: String @role(c);", parameters=_parameters(v={"role": "c"}))
_rule("no key", "PAR-1", "id: String @key @external;", "id: String @external;", parameters=_parameters(id={"key": False}))
_rule("a message with no key", "MSG-4", "a -> b.Open { in id;", "a -> b.Open { in id; } a -> b.Note {",
      messages=[*_message(*_GOOD_PARAMETERS), {**_message(("v", "in"))[0], "name": "Note"}])


@pytest.mark.parametrize(("name", "rule", "text", "changes"), COMPILER_RULES, ids=[r[0] for r in COMPILER_RULES])
def test_the_model_refuses_what_the_compiler_refuses(name: str, rule: str, text: str, changes: dict[str, Any]) -> None:
    """Of the compiler's refusals (``flint.ail.compiler``), those
    that are rules about a protocol, not about its text (names, types,
    aliases, includes, annotations, positions): the model refuses each,
    and the two name the same rule of the specification."""
    assert len(COMPILER_RULES) == 19
    with pytest.raises(CharterError) as refused:
        Charters().compile(text)
    assert refused.value.rules == [rule], refused.value
    with pytest.raises(RuleBroken) as by_the_model:
        _model(**changes)
    assert by_the_model.value.rules == [rule]


def test_a_parameter_no_message_binds_out_is_refused_in_every_form() -> None:
    """Until 2026-11-26 this was the one known exception: the compiler
    refused a private parameter that no message binds ``out``, the model did
    not, and the verifier reported it.  Now the compiler and the model both
    refuse any parameter that is not ``@external`` and that no message binds
    ``out`` (``MSG-7`` of the specification, BSPL section 3.3), private or
    not."""
    for binding in ("v: String @private;", "v: String;"):
        with pytest.raises(CharterError, match="Parameter 'v' is not external and no message adorns it out") as refused:
            Charters().compile(GOOD.replace("v: String;", binding).replace(" out v;", ""))
        assert refused.value.rules == ["MSG-7"]
    [m] = _dump()["messages"]
    for private in (True, False):
        with pytest.raises(RuleBroken, match="Parameter 'v' is not external and no message adorns it out"):
            _model(
                parameters=_parameters(v={"private": private}),
                messages=[{**m, "parameters": [p for p in m["parameters"] if p["name"] != "v"]}],
            )
