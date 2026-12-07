"""The check of a value against its declared type (``charter.model.check``).

Decided on 2026-11-25 (``docs/founding.md``): the package runs no JSON
Schema.  A message's out values are accepted when there is a value for each
out parameter, no other name, and each is a value of its declared type,
checked directly, one case for each kind of type.  The JSON Schema is still
published; ``tests/support.py`` holds it to this check, value by value, in
every test that asks whether a value is of a type (``both_accept``), and
``test_message_schemas.py`` does so for whole messages over its vectors.

These tests are for what the check says when it refuses: the place in the
value and the reason, and the order in which a message's values are looked
at.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from charter.ail import Charters
from charter.model.models import (
    EnumType,
    ListType,
    OptionalType,
    ParamType,
    StructField,
    StructType,
    RefType,
    Scalar,
    ScalarType,
)
from charter.model.check import type_problem
from tests.support import accepts, both_accept, validate_out_values

MONEY = StructType(fields=[
    StructField(name="amount", type=ScalarType(name=Scalar.DECIMAL)),
    StructField(name="currency", type=ScalarType(name=Scalar.STRING)),
])
LINES = ListType(item=StructType(fields=[
    StructField(name="sku", type=ScalarType(name=Scalar.STRING)),
    StructField(name="qty", type=ScalarType(name=Scalar.INTEGER)),
]))


@pytest.mark.parametrize(("value", "t", "kind", "at"), [
    (7, ScalarType(name=Scalar.STRING), "wrong type", []),
    ("yes", ScalarType(name=Scalar.BOOLEAN), "wrong type", []),
    (1, ScalarType(name=Scalar.BOOLEAN), "wrong type", []),
    (True, ScalarType(name=Scalar.INTEGER), "wrong type", []),
    (1.5, ScalarType(name=Scalar.INTEGER), "wrong type", []),
    (2**53, ScalarType(name=Scalar.INTEGER), "wrong type", []),
    (-(2**53), ScalarType(name=Scalar.INTEGER), "wrong type", []),
    (True, ScalarType(name=Scalar.FLOAT), "wrong type", []),
    ("0.5", ScalarType(name=Scalar.FLOAT), "wrong type", []),
    (False, ScalarType(name=Scalar.DECIMAL), "wrong type", []),
    (9.99, ScalarType(name=Scalar.DECIMAL), "wrong type", []),            # a Decimal is a string, never a number
    (12, ScalarType(name=Scalar.DECIMAL), "wrong type", []),
    ("1e3", ScalarType(name=Scalar.DECIMAL), "wrong type", []),
    (12.5, ScalarType(name=Scalar.DECIMAL, precision=12, scale=2), "wrong type", []),
    ("12.555", ScalarType(name=Scalar.DECIMAL, precision=12, scale=2), "wrong type", []),
    ("2026-02-30", ScalarType(name=Scalar.DATE), "wrong type", []),
    ("2026-11-04\n", ScalarType(name=Scalar.DATE), "wrong type", []),
    (20261104, ScalarType(name=Scalar.DATE), "wrong type", []),
    ("no scheme", ScalarType(name=Scalar.URI), "wrong type", []),
    ("no scheme", RefType(of="Document"), "wrong type", []),
    (None, ScalarType(name=Scalar.JSON), "wrong type", []),
    (None, ScalarType(name=Scalar.STRING), "wrong type", []),
    ("maybe", EnumType(values=["approve", "reject"]), "wrong type", []),
    (0, OptionalType(inner=ScalarType(name=Scalar.STRING)), "wrong type", []),
    ("a", ListType(item=ScalarType(name=Scalar.STRING)), "wrong type", []),
    (["a", 5], ListType(item=ScalarType(name=Scalar.STRING)), "wrong type", [1]),
    ([1], MONEY, "wrong type", []),
    ({"amount": 1}, MONEY, "missing", ["currency"]),
    ({"amount": 1, "currency": "EUR", "note": "x"}, MONEY, "not expected", ["note"]),
    ({"amount": "x", "currency": "EUR"}, MONEY, "wrong type", ["amount"]),
    ([{"sku": "a", "qty": 1}, {"sku": "b", "qty": "2"}], LINES, "wrong type", [1, "qty"]),
], ids=lambda v: None)
def test_what_keeps_a_value_from_its_type(value: Any, t: ParamType, kind: str, at: list[Any]) -> None:
    """The first problem, as data: its kind, and its place in the value."""
    assert type_problem(value, t, []) == {"problem": kind, "at": at}
    assert not both_accept(value, t)


@pytest.mark.parametrize(("value", "t"), [
    ("", ScalarType(name=Scalar.STRING)),
    (True, ScalarType(name=Scalar.BOOLEAN)),
    (7, ScalarType(name=Scalar.INTEGER)),
    (7.0, ScalarType(name=Scalar.INTEGER)),
    (2**53 - 1, ScalarType(name=Scalar.INTEGER)),
    (3, ScalarType(name=Scalar.FLOAT)),
    (0.5, ScalarType(name=Scalar.FLOAT)),
    ("9.99", ScalarType(name=Scalar.DECIMAL)),
    ("12.55", ScalarType(name=Scalar.DECIMAL, precision=12, scale=2)),
    ("2028-02-29", ScalarType(name=Scalar.DATE)),
    ("https://example.org/a#b", RefType(of="Document")),
    ({"a": [None, 1]}, ScalarType(name=Scalar.JSON)),
    (None, OptionalType(inner=MONEY)),
    ([], LINES),
    ({"amount": "1", "currency": "EUR"}, MONEY),
    ("approve", EnumType(values=["approve", "reject"])),
])
def test_what_is_accepted(value: Any, t: ParamType) -> None:
    assert type_problem(value, t, []) is None
    assert accepts(value, t) and both_accept(value, t)


def test_the_place_starts_where_the_caller_says() -> None:
    assert type_problem(["a", 5], ListType(item=ScalarType(name=Scalar.STRING)), ["out", "tags"]) == {
        "problem": "wrong type", "at": ["out", "tags", 1],
    }


ORDER = Charters().compile("""protocol Order {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; total: { amount: Decimal; currency: String; }; tags: String[]; }
  messages { a -> b.Place { out id; out total; out tags; } }
}""")["Order"]
GOOD = {"id": "o-1", "total": {"amount": "9.99", "currency": "EUR"}, "tags": ["a"]}


@pytest.mark.parametrize(("values", "refusal"), [
    ({**GOOD, "id": 7, "tags": "a"}, "Parameter 'id': expected type 'String'; wrong type at id"),
    ({**GOOD, "tags": ["a", 5]}, "Parameter 'tags': expected type 'String[]'; wrong type at tags.1"),
    ({**GOOD, "total": {"amount": "9.99"}},
     "Parameter 'total': expected type '{ amount: Decimal; currency: String; }'; missing at total.currency"),
], ids=["the values, in the message's order", "a place inside a list", "a place inside a struct"])
def test_what_is_wrong_first_with_a_messages_values(values: Any, refusal: str) -> None:
    [place] = ORDER.messages
    with pytest.raises(ValueError) as refused:
        validate_out_values(place, ORDER, values)
    assert str(refused.value) == refusal


def test_accepted_values_come_back_normalised() -> None:
    [place] = ORDER.messages
    assert validate_out_values(place, ORDER, {**GOOD, "total": {"amount": "9.990", "currency": "EUR"}})["total"] == {
        "amount": "9.99", "currency": "EUR",
    }


def test_the_package_runs_no_schema() -> None:
    """Nothing under ``src/charter`` imports a JSON Schema validator: the one
    the tests use is the tests' own."""
    source = Path(__file__).parents[2] / "src" / "charter"
    assert not [str(p) for p in source.rglob("*.py") if "jsonschema" in p.read_text()]
