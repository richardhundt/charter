"""A Decimal may declare its digits (record 0030), on the shared vector.

``vectors/decimal_digits.json`` holds a protocol with ``amount:
Decimal(12, 2)`` in charter and as a document, its hash beside the same
protocol with a plain ``Decimal``, the message schema of ``Decimal(12, 2)``,
values accepted (with the value bound) and refused, the patterns of other
digits, the declarations at the largest precision (record 0032) with their
schemas, and declarations refused with their texts.  The Rust plane reads the
same file (``crates/flint-wire/tests/decimal_digits.rs``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from flint.ail import CharterError, Charters, Printer
from flint.model.protocol import Protocol
from flint.model.models import Scalar, ScalarType
from flint.engine import Engine
from flint.ail.printer import describe_type
from flint.adapters.json_schema import json_schema
from flint.model.normal_form import normalize_value, with_places
from flint.model.patterns import digits_pattern
from tests.support import accepts, validate_out_values

V: dict[str, Any] = json.loads((Path(__file__).parent / "vectors" / "decimal_digits.json").read_text())
DIGITS = V["digits"]


def _charter(t: str) -> str:
    return V["charter"].replace("AMOUNT", t)


def _document(datatype: dict[str, Any]) -> dict[str, Any]:
    """``Priced`` as its canonical document, with *datatype* as the type of ``amount``."""
    document = Charters().compile(_charter("Decimal"))["Priced"].to_body()
    document["parameters"] = [{**p, "type": datatype} if p["name"] == "amount" else p for p in document["parameters"]]
    return document


PRICED = Charters().compile(_charter("Decimal(12, 2)"))["Priced"]


def test_charter_and_document_give_one_protocol_and_its_hash() -> None:
    from_document = Protocol.from_body(_document({"type": "scalar", "name": "Decimal", **DIGITS}))
    amount = PRICED.parameter("amount").type
    assert amount == from_document.parameter("amount").type == ScalarType(name=Scalar.DECIMAL, **DIGITS)
    assert amount.to_body() == V["canonical_type"]
    assert PRICED.content_hash == from_document.content_hash == V["protocol_hash"]
    plain = Charters().compile(_charter("Decimal"))["Priced"]
    assert plain.content_hash == V["plain_hash"] != V["protocol_hash"]
    # A plain Decimal's dump and canonical form carry no digits.
    assert plain.parameter("amount").type == ScalarType(name=Scalar.DECIMAL)
    assert describe_type(amount) == "Decimal(12, 2)"
    assert Charters().compile(Printer(PRICED).text())["Priced"] == PRICED
    # Two spellings of one number are one type.
    assert Charters().compile(_charter("Decimal(012, 2)"))["Priced"].content_hash == V["protocol_hash"]


def test_the_schema_is_the_records() -> None:
    assert json_schema(PRICED.parameter("amount").type) == V["schema"]
    for case in V["patterns"]:
        assert digits_pattern(case["precision"], case["scale"]) == case["pattern"]


def test_values_within_the_digits_are_bound_normalised_and_others_refused() -> None:
    [quote] = PRICED.messages
    for case in V["accepted"]:
        assert validate_out_values(quote, PRICED, {"orderId": "o-1", "amount": case["value"]})["amount"] == case["bound"]
    for case in V["refused"]:
        with pytest.raises(ValueError, match="expected type 'Decimal\\(12, 2\\)'"):
            validate_out_values(quote, PRICED, {"orderId": "o-1", "amount": case["value"]})


def test_a_value_is_kept_with_exactly_the_declared_places() -> None:
    """Flint, 2026-11-25: the normal form of ``Decimal(p, s)`` has ``s`` digits
    after the point, and no point when ``s`` is 0.  One number, one spelling."""
    amount = PRICED.parameter("amount").type
    for case in V["accepted"]:
        assert normalize_value(case["value"], amount) == case["bound"]
    for case in V["places"]:
        t = ScalarType(name=Scalar.DECIMAL, precision=case["precision"], scale=case["scale"])
        assert accepts(case["value"], t)
        assert normalize_value(case["value"], t) == case["bound"]


def test_the_normal_form_is_a_value_of_the_type_and_its_own_normal_form() -> None:
    amount = PRICED.parameter("amount").type
    cases = [(amount, c["bound"]) for c in V["accepted"]] + [
        (ScalarType(name=Scalar.DECIMAL, precision=c["precision"], scale=c["scale"]), c["bound"]) for c in V["places"]
    ]
    for t, bound in cases:
        assert accepts(bound, t)
        assert normalize_value(bound, t) == bound


def test_a_plain_decimal_still_drops_its_trailing_zeros() -> None:
    plain = ScalarType(name=Scalar.DECIMAL)
    assert normalize_value("9.90", plain) == "9.9"
    assert normalize_value("5.00", plain) == "5"


def test_more_places_than_declared_have_no_normal_form() -> None:
    assert with_places("9.9", 2) == "9.90" and with_places("9", 0) == "9"
    with pytest.raises(ValueError, match="more than 2 digits after the point"):
        with_places("9.999", 2)


def test_the_engine_keeps_the_places_and_two_spellings_are_one_message() -> None:
    record = Engine(PRICED).initial_record({})
    first = Engine(PRICED).step(record, {"protocol": PRICED.content_hash, "message": "Quote", "keys": {}, "out": {"orderId": "o-1", "amount": "9.9"}})
    assert first["outcome"]["outcome"] == "accepted"
    assert first["outcome"]["out"] == {"amount": "9.90"}
    assert first["record"]["slots"] == [{"message": "Quote", "keys": {"orderId": "o-1"}, "out": {"amount": "9.90"}}]
    again = {"protocol": PRICED.content_hash, "message": "Quote", "keys": {}, "out": {"orderId": "o-1", "amount": "9.90"}}
    assert Engine(PRICED).decide(first["record"], again) == {"outcome": "duplicate"}
    other = {"protocol": PRICED.content_hash, "message": "Quote", "keys": {}, "out": {"orderId": "o-1", "amount": "9.91"}}
    assert Engine(PRICED).decide(first["record"], other)["outcome"] == "refused"
    too_many = {"protocol": PRICED.content_hash, "message": "Quote", "keys": {}, "out": {"orderId": "o-2", "amount": "9.900"}}
    assert Engine(PRICED).decide(record, too_many)["outcome"] == "malformed"


@pytest.mark.parametrize("case", V["largest"], ids=lambda c: f"Decimal({c['precision']}, {c['scale']})")
def test_the_largest_precision_compiles_and_loads(case: dict[str, Any]) -> None:
    """Record 0032: a precision of 38 is a type in charter and in a document."""
    digits = {"precision": case["precision"], "scale": case["scale"]}
    from_charter = Charters().compile(_charter(f"Decimal({case['precision']}, {case['scale']})"))["Priced"]
    from_document = Protocol.from_body(_document({"type": "scalar", "name": "Decimal", **digits}))
    amount = from_charter.parameter("amount").type
    assert amount == from_document.parameter("amount").type == ScalarType(name=Scalar.DECIMAL, **digits)
    assert json_schema(amount) == case["schema"]


@pytest.mark.parametrize("case", V["charter_refused"], ids=lambda c: c["type"])
def test_a_declaration_with_no_such_digits_is_refused_in_charter(case: dict[str, str]) -> None:
    with pytest.raises(CharterError) as info:
        Charters().compile(_charter(case["type"]))
    # That two whole numbers are written is the charter's form (CONF-8);
    # whether they are a precision and a scale is the model's rule (TYP-2).
    form = "takes two whole numbers" in case["error"]
    assert info.value.rules == (["CONF-8"] if form else ["TYP-2"])
    assert str(info.value).endswith(case["error"])


@pytest.mark.parametrize("case", V["document_refused"], ids=lambda c: json.dumps(c["datatype"]))
def test_a_declaration_with_no_such_digits_is_refused_in_a_document(case: dict[str, Any]) -> None:
    with pytest.raises(ValueError) as info:
        Protocol.from_body(_document(case["datatype"]))
    assert case["error"] in str(info.value)


def test_a_scaled_decimal_aliases_only_the_same_digits() -> None:
    """Section 6.6: identical types only, in either direction."""
    def composed(left: str, right: str) -> str:
        return f"""
            roleType User
            protocol Left {{ roles {{ a: Agent; b: User; }} bindings {{ id: String @key; amount: {left}; }}
              messages {{ a -> b.M {{ out id; out amount; }} }} }}
            protocol Right {{ roles {{ a: Agent; b: User; }} bindings {{ id: String @key; amount: {right}; }}
              messages {{ a -> b.N {{ out id; out amount; }} }} }}
        """
    both = """
        protocol Both {
          include Left as l;
          include Right as r;
          aliases { id: l.id | r.id; amount: l.amount | r.amount; }
        }
    """
    Charters(composed("Decimal(12, 2)", "Decimal(12, 2)")).compile(both)
    for left, right in (("Decimal(12, 2)", "Decimal"), ("Decimal", "Decimal(12, 2)"), ("Decimal(12, 2)", "Decimal(10, 2)")):
        with pytest.raises(CharterError) as info:
            Charters(composed(left, right)).compile(both)
        assert info.value.rules == ["CONF-8"], (left, right)


def test_counting_the_digits_says_what_the_pattern_says() -> None:
    """``has_digits`` is the check of a ``Decimal(p, s)`` and ``digits_pattern``
    is what the published schema carries: the two accept the same strings."""
    import re

    from flint.model.check import has_digits

    texts = ["0", "-0", "1", "12", "123", "1234", "0.1", "0.12", "0.123", "1.0", "12.34", "123.4", "1.234", "-1.5", "00", "01.5",
             "1.", ".5", "", "-", "1e3", "+1", "1.5\n", " 1", "0.0", "0.00", "9999", "99.99", "0.99", "1.00", 1, 1.5, None, True]
    for precision in range(1, 6):
        for scale in range(0, precision + 1):
            pattern = digits_pattern(precision, scale)
            anchored = re.compile(pattern[:-1] + r"\Z")
            for text in texts:
                by_pattern = isinstance(text, str) and anchored.search(text) is not None
                assert has_digits(text, precision, scale) == by_pattern, (precision, scale, text)
