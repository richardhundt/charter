"""The check of a value against its declared type (``flint.model.schema``).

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

from flint.ail import compile_charter
from flint.model.errors import InvalidValues
from flint.model.models import (
    EnumType,
    ListType,
    OptionalType,
    ParamType,
    RecordField,
    RecordType,
    RefType,
    ScalarType,
)
from flint.model.schema import accepts, type_refusal, validate_out_values
from tests.support import both_accept

MONEY = RecordType(fields=[
    RecordField(name="amount", type=ScalarType(name="Decimal")),
    RecordField(name="currency", type=ScalarType(name="String")),
])
LINES = ListType(item=RecordType(fields=[
    RecordField(name="sku", type=ScalarType(name="String")),
    RecordField(name="qty", type=ScalarType(name="Integer")),
]))


@pytest.mark.parametrize(("value", "t", "refusal"), [
    (7, ScalarType(name="String"), "$: 7 is not of type 'String'"),
    ("yes", ScalarType(name="Boolean"), "$: 'yes' is not of type 'Boolean'"),
    (1, ScalarType(name="Boolean"), "$: 1 is not of type 'Boolean'"),
    (True, ScalarType(name="Integer"), "$: True is not of type 'Integer'"),
    (1.5, ScalarType(name="Integer"), "$: 1.5 is not of type 'Integer'"),
    (2**53, ScalarType(name="Integer"), "$: 9007199254740992 is beyond 9007199254740991 either way"),
    (-(2**53), ScalarType(name="Integer"), "$: -9007199254740992 is beyond 9007199254740991 either way"),
    (True, ScalarType(name="Float"), "$: True is not of type 'Float'"),
    ("0.5", ScalarType(name="Float"), "$: '0.5' is not of type 'Float'"),
    (False, ScalarType(name="Decimal"), "$: False is not of type 'Decimal'"),
    ("1e3", ScalarType(name="Decimal"), "$: '1e3' is not of type 'Decimal'"),
    (12.5, ScalarType(name="Decimal", precision=12, scale=2), "$: 12.5 is not of type 'Decimal(12, 2)'"),
    ("12.555", ScalarType(name="Decimal", precision=12, scale=2), "$: '12.555' is not of type 'Decimal(12, 2)'"),
    ("2026-02-30", ScalarType(name="Date"), "$: '2026-02-30' is not of type 'Date'"),
    ("2026-11-04\n", ScalarType(name="Date"), "$: '2026-11-04\\n' is not of type 'Date'"),
    (20261104, ScalarType(name="Date"), "$: 20261104 is not of type 'Date'"),
    ("no scheme", ScalarType(name="URI"), "$: 'no scheme' is not of type 'URI'"),
    ("no scheme", RefType(of="Document"), "$: 'no scheme' is not of type 'Ref<Document>'"),
    (None, ScalarType(name="JSON"), "$: None is not of type 'JSON'"),
    (None, ScalarType(name="String"), "$: None is not of type 'String'"),
    ("maybe", EnumType(values=["approve", "reject"]), "$: 'maybe' is not of type '\"approve\" | \"reject\"'"),
    (0, OptionalType(inner=ScalarType(name="String")), "$: 0 is not of type 'String'"),
    ("a", ListType(item=ScalarType(name="String")), "$: 'a' is not a list"),
    (["a", 5], ListType(item=ScalarType(name="String")), "$[1]: 5 is not of type 'String'"),
    ([1], MONEY, "$: [1] is not a record"),
    ({"amount": 1}, MONEY, "$: the field 'currency' is missing"),
    ({"amount": 1, "currency": "EUR", "note": "x"}, MONEY, "$: 'note' is not a field of the record"),
    ({"amount": "x", "currency": "EUR"}, MONEY, "$.amount: 'x' is not of type 'Decimal'"),
    ([{"sku": "a", "qty": 1}, {"sku": "b", "qty": "2"}], LINES, "$[1].qty: '2' is not of type 'Integer'"),
], ids=lambda v: None)
def test_what_a_refusal_says(value: Any, t: ParamType, refusal: str) -> None:
    assert type_refusal(value, t) == refusal
    assert not both_accept(value, t)


@pytest.mark.parametrize(("value", "t"), [
    ("", ScalarType(name="String")),
    (True, ScalarType(name="Boolean")),
    (7, ScalarType(name="Integer")),
    (7.0, ScalarType(name="Integer")),
    (2**53 - 1, ScalarType(name="Integer")),
    (3, ScalarType(name="Float")),
    (0.5, ScalarType(name="Float")),
    (9.99, ScalarType(name="Decimal")),
    ("9.99", ScalarType(name="Decimal")),
    ("12.55", ScalarType(name="Decimal", precision=12, scale=2)),
    ("2028-02-29", ScalarType(name="Date")),
    ("https://example.org/a#b", RefType(of="Document")),
    ({"a": [None, 1]}, ScalarType(name="JSON")),
    (None, OptionalType(inner=MONEY)),
    ([], LINES),
    ({"amount": 1, "currency": "EUR"}, MONEY),
    ("approve", EnumType(values=["approve", "reject"])),
])
def test_what_is_accepted(value: Any, t: ParamType) -> None:
    assert type_refusal(value, t) is None
    assert accepts(value, t) and both_accept(value, t)


def test_the_place_starts_where_the_caller_says() -> None:
    assert type_refusal(["a", 5], ListType(item=ScalarType(name="String")), "$.tags") == "$.tags[1]: 5 is not of type 'String'"


ORDER = compile_charter("""protocol Order {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; total: { amount: Decimal; currency: String; }; tags: String[]; }
  messages { a -> b.Place { out id; out total; out tags; } }
}""")["Order"]
GOOD = {"id": "o-1", "total": {"amount": "9.99", "currency": "EUR"}, "tags": ["a"]}


@pytest.mark.parametrize(("values", "refusal"), [
    ([], "Message 'Place': the values are an object, not []"),
    ({"total": GOOD["total"]}, "Message 'Place': a value for 'id' is required"),
    ({**GOOD, "note": 1, "extra": 2}, "Message 'Place': 'extra' is not a parameter the message produces"),
    ({**GOOD, "id": 7, "tags": "a"}, "Parameter 'id': expected type 'String'; $.id: 7 is not of type 'String'"),
    ({**GOOD, "tags": ["a", 5]}, "Parameter 'tags': expected type 'String[]'; $.tags[1]: 5 is not of type 'String'"),
    ({**GOOD, "total": {"amount": "9.99"}},
     "Parameter 'total': expected type '{ amount: Decimal; currency: String; }'; $.total: the field 'currency' is missing"),
], ids=["not an object", "a missing value comes first", "then a name the message does not produce",
        "then the values, in the message's order", "a place inside a list", "a place inside a record"])
def test_what_is_wrong_first_with_a_messages_values(values: Any, refusal: str) -> None:
    [place] = ORDER.messages
    with pytest.raises(InvalidValues) as refused:
        validate_out_values(place, ORDER, values)
    assert str(refused.value) == refusal


def test_accepted_values_come_back_normalised() -> None:
    [place] = ORDER.messages
    assert validate_out_values(place, ORDER, {**GOOD, "total": {"amount": 9.990, "currency": "EUR"}})["total"] == {
        "amount": "9.99", "currency": "EUR",
    }


def test_the_package_runs_no_schema() -> None:
    """Nothing under ``src/flint`` imports a JSON Schema validator: the one
    the tests use is the tests' own."""
    source = Path(__file__).parents[2] / "src" / "flint"
    assert not [str(p) for p in source.rglob("*.py") if "jsonschema" in p.read_text()]
