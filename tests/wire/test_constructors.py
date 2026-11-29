"""A value of the model is made by its constructor, written out as plain
steps.

Decided on 2026-11-28 (Richard: "Yes, constructors"; the review's M2).  The
constructor of each class of the model checks what it is handed, puts a list
in order, and sets each member once.  When a check fails it refuses and no
value is made.  Nothing changes a member afterwards.

Before this, a value was first made unchecked by a constructor that the host
generated, and a hook that ran after it checked the value and replaced some
of its members, although the value was declared fixed.  That mechanism has
no counterpart in another language.

The second half of the decision is about the document reader:
``tests/wire/test_reader_kinds.py``.
"""

from __future__ import annotations

import ast
import copy
import inspect
from dataclasses import fields, is_dataclass, replace
from pathlib import Path

import pytest

from flint.ail import Charters
from flint.document import ProtocolDocument
from flint.engine import Engine
from flint.model import models
from flint.model.models import (
    Adornment,
    EnumType,
    ListType,
    MessageDefinition,
    MessageParameter,
    OptionalType,
    ParameterDefinition,
    RefType,
    RoleDefinition,
    RoleTypeDefinition,
    RuleBroken,
    Scalar,
    ScalarType,
    StructField,
    StructType,
)
from flint.model.protocol import Protocol
from flint.adapters.json_schema import message_schema
from flint.verifier.verdict import verdict

ROOT = Path(__file__).parents[2]
SOURCE = ROOT / "src" / "flint"
MODEL = SOURCE / "model"

CLASSES = [
    ScalarType, OptionalType, ListType, StructField, StructType, RefType, EnumType,
    RoleTypeDefinition, RoleDefinition, ParameterDefinition, MessageParameter, MessageDefinition,
    Protocol,
]


def test_these_are_the_classes_of_the_model() -> None:
    found = [
        member for module in (models, inspect.getmodule(Protocol))
        for member in vars(module).values()
        if isinstance(member, type) and is_dataclass(member) and member.__module__ == module.__name__
    ]
    assert sorted(c.__name__ for c in found) == sorted(c.__name__ for c in CLASSES)
    assert len(CLASSES) == 13


def _class_node(cls: type) -> ast.ClassDef:
    tree = ast.parse(Path(inspect.getsourcefile(cls)).read_text(encoding="utf-8"))
    [node] = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls.__name__]
    return node


def _constructor(cls: type) -> ast.FunctionDef:
    [node] = [n for n in _class_node(cls).body if isinstance(n, ast.FunctionDef) and n.name == "__init__"]
    return node


def _members_set(function: ast.FunctionDef) -> list[str]:
    """The members of ``self`` that *function* sets, one entry for each
    statement that sets one."""
    found: list[str] = []
    for node in ast.walk(function):
        targets: list[ast.expr] = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
            targets = [node.target]
        for target in targets:
            for part in ast.walk(target):
                if not (isinstance(part, ast.Attribute) and isinstance(part.ctx, ast.Store)):
                    continue
                if isinstance(part.value, ast.Name) and part.value.id == "self":
                    found.append(part.attr)
    return found


@pytest.mark.parametrize("cls", CLASSES, ids=[c.__name__ for c in CLASSES])
def test_the_constructor_is_written_in_the_class_and_takes_the_members(cls: type) -> None:
    assert "__init__" in vars(cls), "the constructor is written out, not generated"
    assert "__post_init__" not in vars(cls), "nothing runs after the constructor"
    taken = [a.arg for a in _constructor(cls).args.args][1:]
    assert taken == [f.name for f in fields(cls) if f.init]
    assert not _constructor(cls).args.kwonlyargs and _constructor(cls).args.vararg is None


@pytest.mark.parametrize("cls", CLASSES, ids=[c.__name__ for c in CLASSES])
def test_the_constructor_sets_each_member_once(cls: type) -> None:
    assert sorted(_members_set(_constructor(cls))) == sorted(f.name for f in fields(cls))


@pytest.mark.parametrize("cls", CLASSES, ids=[c.__name__ for c in CLASSES])
def test_nothing_else_in_the_class_sets_a_member(cls: type) -> None:
    for node in _class_node(cls).body:
        if isinstance(node, ast.FunctionDef) and node.name != "__init__":
            assert _members_set(node) == [], f"{cls.__name__}.{node.name} sets a member"


def test_the_model_has_none_of_the_ways_around_a_constructor() -> None:
    """No hook after construction, no member set by its name as a string, no
    member read by its name as a string, no value declared fixed and then
    changed."""
    for path in sorted(MODEL.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for word in ("__post_init__", "__setattr__", "setattr(", "getattr(", "__dict__", "frozen=True", "cached_property"):
            if path.name == "integrity.py" and word == "frozen=True":
                continue    # a finding of the key check, which is not a value of the model
            assert word not in text, f"{path.name} has {word}"


def test_the_source_never_sets_a_member_of_a_value_it_was_handed() -> None:
    """The host does not stop a later assignment to a member of a value of
    the model, so this holds the source to it: a statement sets a member of
    ``self`` and of nothing else."""
    found: set[tuple[str, str]] = set()
    for path in sorted(SOURCE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            targets: list[ast.expr] = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
                targets = [node.target]
            elif isinstance(node, ast.Delete):
                targets = node.targets
            for target in targets:
                for part in ast.walk(target):
                    if not (isinstance(part, ast.Attribute) and isinstance(part.ctx, (ast.Store, ast.Del))):
                        continue
                    if not (isinstance(part.value, ast.Name) and part.value.id == "self"):
                        found.add((str(path.relative_to(SOURCE)), ast.unparse(part)))
        text = path.read_text(encoding="utf-8")
        assert "setattr(" not in text and "__setattr__" not in text, path.name
    assert found == set()


CHARTERS = sorted(
    str(path.relative_to(ROOT))
    for folder in ("tests", "examples")
    for path in (ROOT / folder).rglob("*.charter")
)


@pytest.mark.parametrize("path", CHARTERS)
def test_using_a_protocol_changes_nothing_of_it(path: str) -> None:
    """Every charter of the project: after the verifier, the engine and the
    schemas have read a protocol, it is equal to a copy made before, list by
    list and member by member."""
    for document in Charters().documents((ROOT / path).read_text(encoding="utf-8")).values():
        protocol = ProtocolDocument.from_json(document).protocol
        before = copy.deepcopy(protocol)
        assert before == protocol and before is not protocol
        verdict(protocol, max_states=200)
        for message in protocol.messages:
            message_schema(message, protocol)
        if not [p for p in protocol.parameters if p.external]:
            try:
                record = Engine(protocol).initial_record({})
                for role in protocol.roles:
                    Engine(protocol).enabled(record, role.name)
            except ValueError as refused:
                # The engine refuses a protocol that breaks key integrity.
                # It has read the protocol all the same.
                assert "breaks key integrity" in str(refused)
        assert protocol == before
        assert vars(protocol) == vars(before)


def test_two_values_with_equal_members_are_equal() -> None:
    assert ScalarType(Scalar.DECIMAL, 12, 2) == ScalarType(name=Scalar.DECIMAL, precision=12, scale=2)
    assert ScalarType(Scalar.DECIMAL, 12, 2) != ScalarType(Scalar.DECIMAL, 12, 3)
    assert StructType([StructField("b", ScalarType(Scalar.STRING)), StructField("a", ScalarType(Scalar.STRING))]) == StructType(
        [StructField("a", ScalarType(Scalar.STRING)), StructField("b", ScalarType(Scalar.STRING))]
    )
    assert RoleDefinition("a") == RoleDefinition("a", "Agent") != RoleDefinition("a", "Human")
    assert MessageParameter("id", Adornment.IN) != MessageParameter("id", Adornment.OUT)
    assert ScalarType(Scalar.STRING) != RefType("String")


@pytest.mark.parametrize("value", [
    ScalarType(Scalar.STRING), OptionalType(ScalarType(Scalar.STRING)), ListType(ScalarType(Scalar.STRING)), RefType("Draft"),
    EnumType(["a"]), StructField("a", ScalarType(Scalar.STRING)), StructType([]), RoleDefinition("a"), RoleTypeDefinition("Human"),
    MessageParameter("id", Adornment.OUT), ParameterDefinition("id", key=True),
    MessageDefinition("Say", "a", "b", [MessageParameter("id", Adornment.OUT)]),
], ids=lambda v: type(v).__name__)
def test_a_value_is_not_a_member_of_a_set_or_a_key_of_a_table(value: object) -> None:
    with pytest.raises(TypeError, match="unhashable"):
        hash(value)


def test_a_value_has_a_printed_form_that_names_its_members() -> None:
    assert repr(ScalarType(Scalar.DECIMAL, 12, 2)) == "ScalarType(name=<Scalar.DECIMAL: 'Decimal'>, precision=12, scale=2)"
    assert repr(RoleDefinition("a")) == "RoleDefinition(name='a', type='Agent')"


def test_a_constructor_that_refuses_makes_no_value() -> None:
    """The checks come before any member is set, so a refusal leaves
    nothing behind; and the checks are in the order they were in."""
    with pytest.raises(RuleBroken, match="one of the scalars is expected, not 'Text'") as refused:
        ScalarType("Text")  # type: ignore[arg-type]
    assert refused.value.rules == ["CONF-1"]
    # A scalar and an enumeration check themselves: none with wrong digits,
    # and none with no value, exists.
    wrong = [
        (ScalarType, (Scalar.STRING, 3, 1), "TYP-2"), (ScalarType, (Scalar.DECIMAL, 12), "TYP-2"),
        (ScalarType, (Scalar.DECIMAL, 0, 0), "TYP-2"), (ScalarType, (Scalar.DECIMAL, 2, 5), "TYP-2"), (EnumType, ([],), "TYP-4"),
    ]
    for cls, arguments, rule in wrong:
        with pytest.raises(RuleBroken) as refused:
            cls(*arguments)
        assert refused.value.rules == [rule]
    with pytest.raises(RuleBroken, match="a key is public and cannot be private") as refused:
        ParameterDefinition("id", key=True, private=True)
    assert refused.value.rules == ["PAR-2"]
    # Two faults: the kind of a member is checked before the rules about it.
    with pytest.raises(RuleBroken, match="true or false is expected") as refused:
        ParameterDefinition("id", key=True, private="yes")  # type: ignore[arg-type]
    assert refused.value.rules == ["CONF-1"]
    with pytest.raises(RuleBroken, match="sender and receiver must differ") as refused:
        MessageDefinition("Say", "a", "a", [MessageParameter("id", Adornment.OUT)])
    assert refused.value.rules == ["MSG-1"]


def test_a_constructor_copies_a_list_that_it_is_handed() -> None:
    given = [StructField("b", ScalarType(Scalar.STRING)), StructField("a", ScalarType(Scalar.STRING))]
    struct = StructType(given)
    given.append(StructField("c", ScalarType(Scalar.STRING)))
    assert [f.name for f in struct.fields] == ["a", "b"]
    values = ["low", "high"]
    enumeration = EnumType(values)
    values.append("later")
    assert enumeration.values == ["low", "high"]
    carried = [MessageParameter("id", Adornment.OUT)]
    message = MessageDefinition("Say", "a", "b", carried)
    carried.clear()
    assert [mp.name for mp in message.parameters] == ["id"]


def test_a_changed_value_is_made_again_by_the_constructor() -> None:
    parameter = ParameterDefinition("id", key=True)
    assert replace(parameter, name="other").name == "other"
    with pytest.raises(RuleBroken) as refused:
        replace(parameter, private=True)
    assert refused.value.rules == ["PAR-2"]
    struct = StructType([StructField("a", ScalarType(Scalar.STRING))])
    wider = replace(struct, fields=[StructField("z", ScalarType(Scalar.STRING)), *struct.fields, StructField("b", ScalarType(Scalar.STRING))])
    assert [f.name for f in wider.fields] == ["a", "b", "z"]
