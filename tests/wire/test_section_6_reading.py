"""The specification's section 6, read literally, gives what the reference gives.

``Reading6`` is the text of sections 6.1 and 6.3 to 6.7 of
``docs/specification.md`` written out as it reads: when a JSON value is a
value of a type, the first problem of one that is not, the normal form, and
the equality of two values.  It uses the six patterns as the specification
prints them, read from its text, and nothing of ``flint.model.check``,
``flint.model.normal_form`` or the equality of ``flint.model.values``.  The
instant of a ``DateTime`` is worked out with the host's calendar and not
with the reference's arithmetic.

The test compares the two on every pair of a type and a value from a list
of types and a list of values, and on the vectors of the string scalars and
of numbers.  So a change of the reference that the text does not have, or
a change of the text that the reference does not have, fails here.
"""

from __future__ import annotations

import datetime
import json
import math
import re
from pathlib import Path
from typing import Any

from flint.model.check import type_problem
from flint.model.models import (
    EnumType,
    ListType,
    OptionalType,
    ParamType,
    RefType,
    Scalar,
    ScalarType,
    StructField,
    StructType,
)
from flint.model.names import sorted_names
from flint.model.normal_form import normalize_value
from flint.model.patterns import STRING_PATTERNS
from flint.model.values import same_value

ROOT = Path(__file__).parents[2]
SPECIFICATION = (ROOT / "docs" / "specification.md").read_text(encoding="utf-8")
VECTORS = Path(__file__).parent / "vectors"
MAX = 2**53 - 1


def _patterns_of_the_specification() -> dict[str, str]:
    """Each pattern that section 6.4 prints, by the name of its scalar."""
    section = SPECIFICATION[SPECIFICATION.index("### 6.4 The patterns of six scalars"):SPECIFICATION.index("### 6.5 The first problem of a value")]
    found = re.findall(r"^`([A-Za-z]+)` \[[^\n]*\]:\n\n```\n([^\n]+)\n```$", section, flags=re.MULTILINE)
    return dict(found)


PATTERNS = _patterns_of_the_specification()


def test_the_specification_prints_the_six_patterns_of_the_reference() -> None:
    assert sorted(PATTERNS) == ["Bytes", "Date", "DateTime", "Duration", "URI", "UUID"]
    assert PATTERNS == {scalar.value: pattern for scalar, pattern in STRING_PATTERNS.items()}


class Reading6:
    """Section 6, read literally."""

    # -- 6.1 ------------------------------------------------------------------
    @staticmethod
    def double(value: Any) -> float | None:
        """The double that a number is, or ``None`` for what is no number."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        try:
            double = float(value)
        except OverflowError:
            return None
        return double if math.isfinite(double) else None

    # -- 6.4 ------------------------------------------------------------------
    @staticmethod
    def matches(name: str, value: Any) -> bool:
        return isinstance(value, str) and re.fullmatch(PATTERNS[name], value) is not None

    # -- 6.3 ------------------------------------------------------------------
    def is_decimal(self, value: Any) -> bool:
        return isinstance(value, str) and re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", value) is not None

    def has_digits(self, value: str, precision: int, scale: int) -> bool:
        body = value[1:] if value.startswith("-") else value
        before, point, after = body.partition(".")
        if scale == 0:
            return point == "" and len(before) <= precision
        if scale == precision:
            return before == "0" and len(after) <= scale
        return len(before) <= precision - scale and len(after) <= scale

    def is_json(self, value: Any) -> bool:
        if value is None or isinstance(value, (bool, str)):
            return True
        if isinstance(value, (int, float)):
            return self.double(value) is not None
        if isinstance(value, list):
            return all(self.is_json(item) for item in value)
        if isinstance(value, dict):
            return all(isinstance(name, str) and self.is_json(member) for name, member in value.items())
        return False

    def is_value(self, value: Any, t: ParamType) -> bool:
        match t:
            case ScalarType(name=Scalar.STRING):
                return isinstance(value, str)
            case ScalarType(name=Scalar.BOOLEAN):
                return value is True or value is False
            case ScalarType(name=Scalar.INTEGER):
                double = self.double(value)
                return double is not None and double == math.floor(double) and -MAX <= double <= MAX
            case ScalarType(name=Scalar.FLOAT):
                return self.double(value) is not None
            case ScalarType(name=Scalar.DECIMAL, precision=None):
                return self.is_decimal(value)
            case ScalarType(name=Scalar.DECIMAL, precision=precision, scale=scale):
                return self.is_decimal(value) and self.has_digits(value, precision, scale)
            case ScalarType(name=Scalar.JSON):
                return value is not None and self.is_json(value)
            case ScalarType(name=name):
                return self.matches(name.value, value)
            case OptionalType(inner=inner):
                return value is None or self.is_value(value, inner)
            case ListType(item=item):
                return isinstance(value, list) and all(self.is_value(entry, item) for entry in value)
            case StructType(fields=fields):
                return (isinstance(value, dict) and set(value) == {f.name for f in fields}
                        and all(self.is_value(value[f.name], f.type) for f in fields))
            case RefType():
                return self.matches("URI", value)
            case EnumType(values=values):
                return isinstance(value, str) and value in values
        raise AssertionError(t)

    # -- 6.5 ------------------------------------------------------------------
    def first_problem(self, value: Any, t: ParamType, at: list[Any]) -> dict[str, Any] | None:
        match t:
            case OptionalType(inner=inner):
                return None if value is None else self.first_problem(value, inner, at)
            case ListType(item=item):
                if not isinstance(value, list):
                    return {"problem": "wrong type", "at": at}
                for position, entry in enumerate(value):
                    found = self.first_problem(entry, item, [*at, position])
                    if found is not None:
                        return found
                return None
            case StructType(fields=fields):
                if not isinstance(value, dict):
                    return {"problem": "wrong type", "at": at}
                names = sorted_names(f.name for f in fields)
                for name in names:
                    if name not in value:
                        return {"problem": "missing", "at": [*at, name]}
                for name in sorted_names(str(member) for member in value):
                    if name not in names:
                        return {"problem": "not expected", "at": [*at, name]}
                types = {f.name: f.type for f in fields}
                for name in names:
                    found = self.first_problem(value[name], types[name], [*at, name])
                    if found is not None:
                        return found
                return None
            case _:
                return None if self.is_value(value, t) else {"problem": "wrong type", "at": at}

    # -- 6.6 ------------------------------------------------------------------
    @staticmethod
    def decimal_normal(value: str) -> str:
        negative = value.startswith("-")
        before, _, after = (value[1:] if negative else value).partition(".")
        before = before.lstrip("0") or "0"
        after = after.rstrip("0")
        text = before if after == "" else before + "." + after
        return "-" + text if negative and text != "0" else text

    @staticmethod
    def datetime_normal(value: str) -> str:
        found = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)", value)
        assert found is not None, value
        year, month, day, hour, minute, second = (int(found.group(i)) for i in range(1, 7))
        fraction = (found.group(7) or "")[:6].ljust(6, "0")
        offset = 0
        if found.group(8) != "Z":
            offset = int(found.group(8)[1:3]) * 60 + int(found.group(8)[4:6])
            if found.group(8)[0] == "-":
                offset = -offset
        instant = datetime.datetime(year, month, day, hour, minute, second) - datetime.timedelta(minutes=offset)
        return (f"{instant.year:04d}-{instant.month:02d}-{instant.day:02d}T"
                f"{instant.hour:02d}:{instant.minute:02d}:{instant.second:02d}.{fraction}Z")

    def json_normal(self, value: Any) -> Any:
        if isinstance(value, list):
            return [self.json_normal(item) for item in value]
        if isinstance(value, dict):
            return {name: self.json_normal(member) for name, member in value.items()}
        double = self.double(value)
        return value if double is None else double

    def normal(self, value: Any, t: ParamType) -> Any:
        match t:
            case ScalarType(name=Scalar.DECIMAL, scale=None):
                return self.decimal_normal(value)
            case ScalarType(name=Scalar.DECIMAL, scale=scale):
                before, _, after = self.decimal_normal(value).partition(".")
                return before if scale == 0 else before + "." + after.ljust(scale, "0")
            case ScalarType(name=Scalar.DATETIME):
                return self.datetime_normal(value)
            case ScalarType(name=Scalar.UUID):
                return value.lower()
            case ScalarType(name=Scalar.INTEGER | Scalar.FLOAT):
                return self.double(value)
            case ScalarType(name=Scalar.JSON):
                return self.json_normal(value)
            case OptionalType(inner=inner):
                return None if value is None else self.normal(value, inner)
            case ListType(item=item):
                return [self.normal(entry, item) for entry in value]
            case StructType(fields=fields):
                types = {f.name: f.type for f in fields}
                return {name: self.normal(member, types[name]) for name, member in value.items()}
            case _:
                return value

    # -- 6.7 ------------------------------------------------------------------
    def equal(self, a: Any, b: Any) -> bool:
        def kind(value: Any) -> str:
            if value is None:
                return "null"
            if isinstance(value, bool):
                return "boolean"
            if isinstance(value, (int, float)):
                return "number"
            if isinstance(value, str):
                return "string"
            return "list" if isinstance(value, list) else "object"

        if kind(a) != kind(b):
            return False
        match kind(a):
            case "null":
                return True
            case "boolean":
                return a is b
            case "number":
                return self.double(a) == self.double(b)
            case "string":
                return a == b
            case "list":
                return len(a) == len(b) and all(self.equal(x, y) for x, y in zip(a, b, strict=True))
            case _:
                return set(a) == set(b) and all(self.equal(a[name], b[name]) for name in a)


READING = Reading6()


def _string(name: Scalar) -> ScalarType:
    return ScalarType(name)


TYPES: list[ParamType] = [
    *[_string(scalar) for scalar in Scalar],
    ScalarType(Scalar.DECIMAL, 8, 2), ScalarType(Scalar.DECIMAL, 5, 0), ScalarType(Scalar.DECIMAL, 3, 3), ScalarType(Scalar.DECIMAL, 38, 38),
    OptionalType(_string(Scalar.STRING)), OptionalType(_string(Scalar.INTEGER)), OptionalType(OptionalType(_string(Scalar.BOOLEAN))),
    ListType(_string(Scalar.INTEGER)), ListType(OptionalType(_string(Scalar.DATE))), ListType(ListType(_string(Scalar.STRING))),
    StructType([StructField("a", _string(Scalar.INTEGER)), StructField("b", OptionalType(_string(Scalar.STRING)))]),
    StructType([]),
    StructType([StructField("box", StructType([StructField("w", _string(Scalar.INTEGER))])), StructField("items", ListType(_string(Scalar.INTEGER)))]),
    StructType([StructField("when", _string(Scalar.DATETIME)), StructField("price", ScalarType(Scalar.DECIMAL, 8, 2))]),
    RefType("Draft"), EnumType(["a", "b"]), EnumType([""]), OptionalType(EnumType(["a", "b"])),
    ListType(_string(Scalar.JSON)), OptionalType(StructType([StructField("a", _string(Scalar.FLOAT))])),
]


def _values() -> list[Any]:
    scalars = json.loads((VECTORS / "scalars.json").read_text(encoding="utf-8"))["types"]
    strings = ["", "a", "b", "1", "89.9", "007.50", "-0.0", "0", "-0", "12345678.12", "123456.78", "0.123", "0.1234", ".5", "5.", "-", "1e3",
               "+1", "12345", "123456", "1.0", "true", "null", " 1", "1 ", "٣", "0.000", "-000.500"]
    for held in scalars.values():
        strings += [case["value"] for case in held["accepted"]] + [case["value"] for case in held["refused"]]
    numbers = [0, 1, -1, 1.0, -0.0, 1.5, MAX, MAX + 1, -MAX, -MAX - 1, 2**60, 1e308, 1e-320, float("inf"), float("-inf"), float("nan"), 10**400]
    others = [None, True, False, [], [1], [1, 2.0], ["a"], [None], [1, "a"], [[1]], [["a", "b"], []], ["2024-02-29", None],
              {}, {"a": 1}, {"a": 1, "b": "x"}, {"a": 1, "b": None}, {"a": "x"}, {"b": "x"}, {"a": 1, "c": 2}, {"a": None}, {"a": 1.0},
              {"box": {"w": 1}, "items": [1, 2]}, {"box": {"w": "wide"}, "items": [1]}, {"box": {}, "items": []}, {"box": {"w": 1}, "items": [1, "x"]},
              {"when": "2026-11-04T10:30:00+01:00", "price": "7.5"}, {"when": "2026-11-04T10:30:00", "price": "7.5"}, {"a": float("nan")},
              [float("inf")], {"n": {"deep": [1.0, {"x": 2**60}]}}]
    return [*strings, *numbers, *others]


VALUES = _values()


def test_a_value_of_a_type_its_first_problem_and_its_normal_form_are_as_the_text_says() -> None:
    compared = accepted = 0
    for t in TYPES:
        for value in VALUES:
            compared += 1
            expected = type_problem(value, t, ["x"])
            assert READING.first_problem(value, t, ["x"]) == expected, (t, value)
            assert READING.is_value(value, t) == (expected is None), (t, value)
            if expected is None:
                accepted += 1
                held, read = normalize_value(value, t), READING.normal(value, t)
                assert same_value(held, read) and READING.equal(held, read), (t, value, held, read)
    assert compared == len(TYPES) * len(VALUES) and compared > 6000 and accepted > 500, (compared, accepted)


def test_two_values_are_equal_as_the_text_says() -> None:
    plain = [value for value in VALUES if READING.is_json(value)]
    assert len(plain) > 150, len(plain)
    equal = 0
    for a in plain:
        for b in plain:
            assert READING.equal(a, b) == same_value(a, b), (a, b)
            equal += READING.equal(a, b)
    assert equal > len(plain)      # more than each value with itself: 1 and 1.0, 0 and -0.0


def test_the_vectors_of_the_string_scalars_are_as_the_text_says() -> None:
    scalars = json.loads((VECTORS / "scalars.json").read_text(encoding="utf-8"))["types"]
    for name, held in scalars.items():
        t = ScalarType(Scalar(name))
        for case in held["accepted"]:
            assert READING.is_value(case["value"], t), (name, case)
            assert READING.normal(case["value"], t) == case["normalised"], (name, case)
        for case in held["refused"]:
            assert not READING.is_value(case["value"], t), (name, case)


def test_the_vectors_of_numbers_are_as_the_text_says() -> None:
    numbers = json.loads((VECTORS / "numbers.json").read_text(encoding="utf-8"))
    for case in numbers["equal"]:
        a, b = json.loads(case["a"]), json.loads(case["b"])
        assert READING.equal(a, b) == case["equal"], case
    for value, same in ((1, 1.0), (0, -0.0), (MAX + 1, float(MAX + 1))):
        assert READING.equal(value, same)
    assert not READING.equal(True, 1) and not READING.equal("1", 1) and not READING.equal(None, False)
