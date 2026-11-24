"""The values the verifier's searches make (:mod:`spall.synthetic`)
satisfy every declared type.  The Rust plane has the same tests in
``crates/flint-wire/src/synthetic.rs``.
"""

from __future__ import annotations

from typing import Any, get_args

import pytest

from spall.models import (
    EnumType,
    ListType,
    OptionalType,
    ParamType,
    RecordField,
    RecordType,
    RefType,
    ScalarName,
    ScalarType,
)
from spall.schema import type_validator
from spall.synthetic import domain_size, synthetic_value

_BOOLEAN = ScalarType(name="Boolean")
_ENUM = EnumType(values=["low", "high"])
_RECORD = RecordType(fields=[
    RecordField(name="amount", type=ScalarType(name="Decimal")),
    RecordField(name="currency", type=ScalarType(name="String")),
])
_FINITE_RECORD = RecordType(fields=[
    RecordField(name="urgent", type=_BOOLEAN),
    RecordField(name="tier", type=EnumType(values=["a", "b", "c"])),
])

FORMS: list[ParamType] = [
    *(ScalarType(name=name) for name in get_args(ScalarName)),
    *(ScalarType(name="Decimal", precision=p, scale=s) for p, s in ((12, 2), (2, 2), (1, 0))),
    OptionalType(inner=ScalarType(name="UUID")),
    OptionalType(inner=_ENUM),
    OptionalType(inner=RefType(of="Blob")),
    ListType(item=ScalarType(name="String")),
    ListType(item=_RECORD),
    ListType(item=RefType(of="Document")),
    _RECORD,
    _FINITE_RECORD,
    RecordType(fields=[]),
    *(RefType(of=kind) for kind in ("Document", "Blob", "Transaction", "Protocol", "Entity", "Reviewer")),
    _ENUM,
    EnumType(values=["only"]),
]
"""One or more of every form a binding's type can take (spec 6)."""


def _forms_of(t: Any) -> set[type]:
    """The classes a ``ParamType`` annotation admits."""
    union, *_ = get_args(t)
    return set(get_args(union))


def test_every_form_of_type_has_examples() -> None:
    """A form added to ``ParamType`` without examples here fails: the
    generator must be taught it and shown to satisfy it."""
    assert {type(t) for t in FORMS} == _forms_of(ParamType)
    assert {t.name for t in FORMS if isinstance(t, ScalarType)} == set(get_args(ScalarName))


@pytest.mark.parametrize("t", FORMS, ids=lambda t: t.model_dump_json())
def test_every_value_made_satisfies_its_type(t: ParamType) -> None:
    validator = type_validator(t)
    for n in range(6):
        value = synthetic_value(t, "x", n)
        assert validator.is_valid(value), (n, value)


@pytest.mark.parametrize("t", FORMS, ids=lambda t: t.model_dump_json())
def test_values_are_distinct_as_far_as_the_type_has_them(t: ParamType) -> None:
    size = domain_size(t)
    count = 6 if size is None else size
    values = [synthetic_value(t, "x", n) for n in range(count)]
    assert all(values[i] != values[j] for i in range(count) for j in range(i)), values
    if size is not None:
        assert synthetic_value(t, "x", size) == values[0]


def test_finite_domains() -> None:
    assert domain_size(_BOOLEAN) == 2
    assert domain_size(_ENUM) == 2
    assert domain_size(_FINITE_RECORD) == 6
    assert domain_size(RecordType(fields=[])) == 1
    assert domain_size(_RECORD) is None
    assert domain_size(ScalarType(name="String")) is None


_FLAG = OptionalType(inner=EnumType(values=["v"]))
OPTIONALS: list[tuple[ParamType, int | None, list[Any]]] = [
    (_FLAG, 2, ["v", None]),
    (OptionalType(inner=_BOOLEAN), 3, [True, False, None]),
    (OptionalType(inner=OptionalType(inner=_BOOLEAN)), 3, [True, False, None]),
    (RecordType(fields=[RecordField(name="flag", type=_FLAG)]), 2, [{"flag": "v"}, {"flag": None}]),
    (OptionalType(inner=ScalarType(name="String")), None, ["x_0", "x_1", "x_2"]),
]
"""An optional type, its size and its first values: a finite ``T?`` has one
value more than ``T``, null, made last (R-6.3-1).  Rust: ``synthetic.rs``,
``optional_widens_a_finite_type_by_null``."""


@pytest.mark.parametrize(("t", "size", "values"), OPTIONALS, ids=['("v")?', "Boolean?", "Boolean??", '{ flag: ("v")?; }', "String?"])
def test_optional_widens_a_finite_type_by_null(t: ParamType, size: int | None, values: list[Any]) -> None:
    assert domain_size(t) == size
    assert [synthetic_value(t, "x", n) for n in range(len(values))] == values
    if size is not None:
        assert synthetic_value(t, "x", size) == values[0]
    validator = type_validator(t)
    assert all(validator.is_valid(v) for v in values)
