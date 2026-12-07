"""How many values a type has (:mod:`charter.verifier.domain`; the
specification's section 6.3).

The decision of completion walks every value of a round key of finite type,
so the count has to be right.  Until 2026-11-30 the only helper was the one
of the searches under LoST, which answers "no limit" for a ``Decimal`` with
digits; the proof reader's ninth answer shows a wrong ``proved`` from that
(``DecimalLessons``).
"""

from __future__ import annotations

import pytest

from charter.model.check import type_problem
from charter.model.models import EnumType, ListType, OptionalType, ParamType, RefType, Scalar, ScalarType, StructField, StructType
from charter.model.normal_form import normalize_value
from charter.verifier.domain import Domain, NotEnoughValues, distinct_values, domain
from charter.verifier.synthetic import domain_size, synthetic_value


def _scalar(name: Scalar, precision: int | None = None, scale: int | None = None) -> ScalarType:
    return ScalarType(name=name, precision=precision, scale=scale)


BOOLEAN = _scalar(Scalar.BOOLEAN)
STRING = _scalar(Scalar.STRING)
ONE_DIGIT = _scalar(Scalar.DECIMAL, 1, 0)
SIDES = EnumType(values=["left", "right", "both"])


@pytest.mark.parametrize("name", [Scalar.STRING, Scalar.URI, Scalar.BYTES, Scalar.JSON, Scalar.DURATION, Scalar.DECIMAL])
def test_a_scalar_of_infinitely_many_values(name: Scalar) -> None:
    assert domain(_scalar(name), 100) == Domain(True, None)


@pytest.mark.parametrize("name", [Scalar.INTEGER, Scalar.FLOAT, Scalar.DATE, Scalar.DATETIME, Scalar.UUID])
def test_a_scalar_of_finitely_many_values_that_are_too_many_to_list(name: Scalar) -> None:
    assert domain(_scalar(name), 100) == Domain(False, None)


def test_each_scalar_has_an_answer() -> None:
    for name in Scalar:
        domain(_scalar(name), 4)


def test_the_values_of_a_decimal_with_digits() -> None:
    """``Decimal(1, 0)`` has the 19 whole numbers from -9 to 9.  The older
    helper says "no limit", and the values that it makes repeat from the
    tenth (the ninth answer, section 4)."""
    found = domain(ONE_DIGIT, 100)
    assert found.infinite is False
    assert found.values == tuple(str(n) for n in range(-9, 10))
    assert domain_size(ONE_DIGIT) is None
    assert synthetic_value(ONE_DIGIT, "r", 0) == synthetic_value(ONE_DIGIT, "r", 9)


def test_a_decimal_with_a_scale_has_one_zero() -> None:
    """``Decimal(2, 1)``: -9.9 to 9.9 in steps of a tenth, 199 values; ``-0.0`` is ``0.0``."""
    found = domain(_scalar(Scalar.DECIMAL, 2, 1), 1000)
    assert found.values is not None and len(found.values) == 199
    assert "0.0" in found.values and "-0.0" not in found.values
    assert found.values[0] == "-9.9" and found.values[-1] == "9.9"


def test_more_values_than_were_asked_for_are_not_listed() -> None:
    assert domain(ONE_DIGIT, 18) == Domain(False, None)
    assert domain(_scalar(Scalar.DECIMAL, 38, 0), 1_000_000) == Domain(False, None)
    assert domain(SIDES, 2) == Domain(False, None)


def test_the_types_that_are_made_of_others() -> None:
    assert domain(BOOLEAN, 10).values == (False, True)
    assert domain(SIDES, 10).values == ("left", "right", "both")
    assert domain(OptionalType(inner=BOOLEAN), 10).values == (None, False, True)
    assert domain(OptionalType(inner=OptionalType(inner=BOOLEAN)), 10).values == (None, False, True)
    assert domain(OptionalType(inner=STRING), 10) == Domain(True, None)
    assert domain(ListType(item=BOOLEAN), 10) == Domain(True, None)
    assert domain(RefType(of="Order"), 10) == Domain(True, None)
    pair = StructType(fields=[StructField(name="flag", type=BOOLEAN), StructField(name="side", type=SIDES)])
    assert domain(pair, 10).values == tuple({"flag": flag, "side": side} for flag in (False, True) for side in ("left", "right", "both"))
    assert domain(pair, 5) == Domain(False, None)
    assert domain(StructType(fields=[]), 10).values == ({},)
    assert domain(StructType(fields=[StructField(name="flag", type=BOOLEAN), StructField(name="text", type=STRING)]), 10) == Domain(True, None)


TYPES: list[ParamType] = [BOOLEAN, SIDES, ONE_DIGIT, _scalar(Scalar.DECIMAL, 2, 2), OptionalType(inner=SIDES), StructType(fields=[])]


@pytest.mark.parametrize("t", TYPES, ids=[str(n) for n in range(len(TYPES))])
def test_each_listed_value_is_a_value_of_the_type_in_normal_form_and_no_two_are_equal(t: ParamType) -> None:
    values = domain(t, 1000).values
    assert values is not None and len(values) > 0
    for value in values:
        assert type_problem(value, t, []) is None
        assert normalize_value(value, t) == value
    assert len({repr(value) for value in values}) == len(values)


def test_different_values_for_the_rounds_of_a_run() -> None:
    assert distinct_values(STRING, "r", 3) == ["r_0", "r_1", "r_2"]
    assert distinct_values(ONE_DIGIT, "r", 19) == [str(n) for n in range(-9, 10)]
    assert len(set(distinct_values(_scalar(Scalar.INTEGER), "r", 40))) == 40
    assert len(set(distinct_values(_scalar(Scalar.UUID), "r", 40))) == 40
    with pytest.raises(NotEnoughValues):
        distinct_values(ONE_DIGIT, "r", 20)
    with pytest.raises(NotEnoughValues):
        distinct_values(BOOLEAN, "r", 3)
