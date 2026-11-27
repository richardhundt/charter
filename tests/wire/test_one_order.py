"""One protocol is held in one way.

Decided on 2026-11-27 (Richard: "I want a single order, but it doesn't need
to be in source order").  A protocol is a set of roles, parameters and
messages, so the order in which an author writes them says nothing.  The
model puts each list in the order of names when a protocol is built
(:mod:`flint.model.models`, :mod:`flint.model.names`):

* the roles, parameters, messages, role types and kinds of a protocol;
* the fields of a struct;
* the parameters of a message as the body of a protocol document lists
  them: those adorned ``in``, then ``out``, then ``nil``, each in the order
  of names.

The values of an enumeration keep their order, which is part of the type.

So two protocols with one hash are equal values, and what reads a protocol
(the engine, the verifier, the printer) cannot see the order in which it was
written.  Before this, a protocol compiled from a charter kept the author's
order and the same protocol read from its document had the order of names;
the reference verifier then gave ``RelayRows`` two verdicts under one hash
(``unsafe`` from the charter, ``bounded`` from the document, at a cap of
50,000).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from flint.ail import compile_charter, compile_documents
from flint.ail.printer import to_charter
from flint.document import read_document
from flint.model.identity import canonical_form
from flint.model.models import (
    Designation,
    EnumType,
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    Protocol,
    RoleDefinition,
    RoleTypeDefinition,
    StructField,
    StructType,
    ScalarType,
)

ROOT = Path(__file__).parents[2]

# Written against the order of names on purpose, in every list.
WRITTEN = """\
kind Zebra;
kind Apple;
roleType Worker
roleType Boss extends Worker
protocol Tangle {
  roles { zed: Agent; amy: Boss; Bob: Worker; }
  bindings {
    task: String @key @external;
    row: String @key;
    note: String @external;
    box: { w: Ref<Zebra>; d: Ref<Apple>; };
    level: "low" | "high" | "between";
    answer: String;
    extra: String @nilable;
  }
  messages {
    zed -> amy.Start { in task; in note; out row; out level; out box; nil extra; }
    amy -> zed.Answer { out answer; in task; in row; nil extra; in level; }
    amy -> Bob.Add { in task; in row; out extra; }
  }
}
"""


def _names(items: list) -> list[str]:
    return [item.name for item in items]


def _adorned(message: MessageDefinition) -> list[tuple[str, str]]:
    return [(mp.is_.value, mp.name) for mp in message.parameters]


def test_a_compiled_protocol_is_held_in_the_order_of_names() -> None:
    p = compile_charter(WRITTEN)["Tangle"]
    # An upper-case letter comes before a lower-case one: the order is by
    # code unit, not by alphabet.
    assert _names(p.roles) == ["Bob", "amy", "zed"]
    assert _names(p.parameters) == ["answer", "box", "extra", "level", "note", "row", "task"]
    assert _names(p.messages) == ["Add", "Answer", "Start"]
    assert _names(p.role_types) == ["Boss", "Worker"]
    assert p.kinds == ["Apple", "Zebra"]
    assert _names(p.key_params) == ["row", "task"]


def test_the_parameters_of_a_message_are_held_as_the_body_lists_them() -> None:
    p = compile_charter(WRITTEN)["Tangle"]
    by_name = {m.name: m for m in p.messages}
    assert _adorned(by_name["Start"]) == [
        ("in", "note"), ("in", "task"), ("out", "box"), ("out", "level"), ("out", "row"), ("nil", "extra"),
    ]
    assert _adorned(by_name["Answer"]) == [("in", "level"), ("in", "row"), ("in", "task"), ("out", "answer"), ("nil", "extra")]
    for message in canonical_form(p)["messages"]:
        held = by_name[message["name"]]
        assert [name for adornment in ("in", "out", "nil") for name in message[adornment]] == _names(held.parameters)


def test_the_fields_of_a_struct_are_in_the_order_of_names_and_the_values_of_an_enumeration_keep_theirs() -> None:
    p = compile_charter(WRITTEN)["Tangle"]
    box = p.param_defs["box"].datatype
    assert isinstance(box, StructType) and _names(box.fields) == ["d", "w"]
    level = p.param_defs["level"].datatype
    assert level == EnumType(values=["low", "high", "between"])
    assert level != EnumType(values=["between", "high", "low"])
    inner = StructType(fields=[StructField("z", ScalarType(name="String")), StructField("a", ScalarType(name="String"))])
    outer = StructType(fields=[StructField("y", inner), StructField("b", inner)])
    assert _names(outer.fields) == ["b", "y"] and _names(outer.fields[0].type.fields) == ["a", "z"]


def _by_hand(reverse: bool) -> Protocol:
    """One small protocol built from its parts, each list handed in in one
    order or in the opposite one."""
    def given(items: list) -> list:
        return list(reversed(items)) if reverse else items

    string = ScalarType(name="String")
    return Protocol(
        name="Hand",
        roles=given([RoleDefinition("a", "Maker"), RoleDefinition("b")]),
        parameters=given([
            ParameterDefinition(name="id", is_=Designation.OUT, key=True, datatype=string),
            ParameterDefinition(name="pair", is_=Designation.OUT, datatype=StructType(fields=given([
                StructField("left", string), StructField("right", string),
            ]))),
            ParameterDefinition(name="word", is_=Designation.OUT, datatype=string, nilable=True),
        ]),
        messages=given([
            MessageDefinition(name="Give", sender="a", receiver="b", parameters=given([
                MessageParameter("id", Designation.OUT), MessageParameter("pair", Designation.OUT),
                MessageParameter("word", Designation.NIL),
            ])),
            MessageDefinition(name="Say", sender="b", receiver="a", parameters=given([
                MessageParameter("id", Designation.IN), MessageParameter("pair", Designation.IN),
                MessageParameter("word", Designation.OUT),
            ])),
        ]),
        kinds=given(["Apple", "Zebra"]),
        role_types=given([RoleTypeDefinition("Maker"), RoleTypeDefinition("Other", "Maker")]),
    )


def test_the_order_in_which_the_lists_are_handed_in_reaches_nothing() -> None:
    one, other = _by_hand(reverse=False), _by_hand(reverse=True)
    assert one == other
    assert one.content_hash == other.content_hash
    assert canonical_form(one) == canonical_form(other)
    assert to_charter(one) == to_charter(other)
    # A change made to a built protocol is put in order as well.
    again = replace(one, roles=list(reversed(one.roles)), messages=list(reversed(one.messages)))
    assert again == one


def test_a_list_that_breaks_a_rule_is_still_refused() -> None:
    """Putting a list in order hides no fault: a name that is there twice is
    refused as before."""
    from flint.model.models import RuleBroken

    one = _by_hand(reverse=False)
    with pytest.raises(RuleBroken, match="Role 'a' is declared twice") as refused:
        replace(one, roles=[*one.roles, RoleDefinition("a")])
    assert refused.value.rules == ["PRO-3"]
    with pytest.raises(RuleBroken, match="the field 'left' is listed twice"):
        StructType(fields=[StructField("left", ScalarType(name="String")), StructField("left", ScalarType(name="Integer"))])


CHARTERS = sorted(
    str(path.relative_to(ROOT))
    for folder in ("tests", "examples")
    for path in (ROOT / folder).rglob("*.charter")
)


def test_there_are_charters_to_hold() -> None:
    assert len(CHARTERS) >= 40


@pytest.mark.parametrize("path", CHARTERS)
def test_a_compiled_protocol_is_the_protocol_read_from_its_document(path: str) -> None:
    """Every charter of the project: the protocol that the compiler gives
    and the protocol that the reader gives for the compiled document are
    equal values, each list of the body is the list as the model holds it,
    and the printer writes one text for the two."""
    source = (ROOT / path).read_text(encoding="utf-8")
    compiled = compile_charter(source)
    documents = compile_documents(source)
    assert sorted(compiled) == sorted(documents) and len(compiled) > 0
    for name, protocol in compiled.items():
        read = read_document(documents[name])
        assert read.protocol == protocol, name
        body = documents[name]["body"]
        assert [r["name"] for r in body["roles"]] == _names(protocol.roles)
        assert [p["name"] for p in body["parameters"]] == _names(protocol.parameters)
        assert [m["name"] for m in body["messages"]] == _names(protocol.messages)
        if any("." in n for n in (*_names(protocol.roles), *_names(protocol.parameters), *_names(protocol.messages))):
            continue  # a composed protocol has no charter form
        assert to_charter(read.protocol, read.head) == to_charter(protocol, read.head)
