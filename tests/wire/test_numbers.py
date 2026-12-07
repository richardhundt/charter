"""What a JSON number is in a value: an IEEE 754 double (Richard,
2026-11-27; the number model of RFC 8785, sections 3.1 and 3.2.2.3).

The vectors give JSON **texts**, because the rule is about how a text is
read.

* ``read``: a JSON text of one number, and the number it is, written as RFC
  8785 writes a double; or that it is no value.
* ``typed``: a JSON text, a declared type, whether the value is accepted,
  and the form in which it is held, as canonical JSON.
* ``equal``: two JSON texts, and whether the two values are equal.

``vectors/numbers.json`` holds the vectors for an implementation in another
language.  Write it with ``python tests/wire/test_numbers.py --write``.

The last tests run the engine: two messages whose numbers are one double
are one message sent twice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from charter.ail import Charters
from charter.engine import Engine
from charter.model.identity import canonical_json
from charter.model.models import Scalar, ScalarType
from charter.model.check import type_problem
from charter.model.normal_form import normalize_value
from charter.model.values import MAX_SAFE_INTEGER, double_of, number_form, parse_json_text, same_value

VECTORS_PATH = Path(__file__).parent / "vectors" / "numbers.json"

LONG = "12345678901234567890123"

# A JSON text of one number, and the canonical text of the double that it
# is; ``None`` where no finite double is nearest to it.
READ: list[tuple[str, str | None]] = [
    ("1", "1"), ("1.0", "1"), ("1e0", "1"), ("100e-2", "1"), ("-0.0", "0"), ("0.1", "0.1"), ("2.50", "2.5"),
    ("9007199254740991", "9007199254740991"),
    ("9007199254740992", "9007199254740992"),
    ("9007199254740993", "9007199254740992"),             # the nearest double
    (LONG, "1.2345678901234568e+22"),
    (LONG + ".0", "1.2345678901234568e+22"),
    ("1e21", "1e+21"), ("123456789012345680000", "123456789012345680000"), ("1e-7", "1e-7"), ("5e-324", "5e-324"),
    ("1.7976931348623157e308", "1.7976931348623157e+308"),
    ("1e400", None), ("-1e400", None), ("1" + "0" * 400, None),
]

# A JSON text, a declared type, and the canonical JSON of the value as it is
# held; ``None`` where the type refuses the value.
TYPED: list[tuple[str, str, str | None]] = [
    ("1", "Integer", "1"), ("1.0", "Integer", "1"), ("1e0", "Integer", "1"), ("1.5", "Integer", None),
    ("9007199254740991", "Integer", "9007199254740991"), ("-9007199254740991", "Integer", "-9007199254740991"),
    ("9007199254740992", "Integer", None),                 # outside the range in which every integer is exact
    ("9007199254740993", "Integer", None),
    (LONG, "Integer", None),
    ('"1"', "Integer", None), ("true", "Integer", None),
    ("1", "Float", "1"), ("1.0", "Float", "1"), ("0.1", "Float", "0.1"), (LONG, "Float", "1.2345678901234568e+22"),
    ("9007199254740993", "Float", "9007199254740992"),
    ('"0.1"', "Float", None), ("true", "Float", None),
    # A Decimal is a string, never a number: a double cannot carry exact digits.
    ("0.1", "Decimal", None), ("1e2", "Decimal", None), (LONG, "Decimal", None),
    ('"0.10"', "Decimal", '"0.1"'),
    ('"' + LONG + '"', "Decimal", '"' + LONG + '"'),      # exact, to any length
    (LONG, "JSON", "1.2345678901234568e+22"),
    ('{"a": [1.0, 2.50, 9007199254740993]}', "JSON", '{"a":[1,2.5,9007199254740992]}'),
]

# Two JSON texts, and whether the two values are equal.
EQUAL: list[tuple[str, str, bool]] = [
    ("1", "1.0", True), ("1", "1e0", True), ("0", "-0.0", True), ("0.1", "0.10", True), ("1", "2", False),
    ("9007199254740992", "9007199254740993", True),        # one double
    ("9007199254740993", "9007199254740993.0", True),
    ("9007199254740991", "9007199254740992", False),
    (LONG, "1.2345678901234568e22", True),
    ("1", "true", False), ("1", '"1"', False),
    ("[1, 2.0]", "[1.0, 2]", True), ('{"a": 1}', '{"a": 1.0}', True),
]


def build_vectors() -> dict[str, Any]:
    return {
        "description": (
            "Every JSON number in a value is an IEEE 754 double: the double nearest to the number that the text writes "
            "(RFC 8785, sections 3.1 and 3.2.2.3). 'read': a JSON text and the canonical text of its double, or null "
            "where no finite double is nearest to it. 'typed': a JSON text, a declared type and the canonical JSON of the "
            "value as it is held, or null where the type refuses it. 'equal': two JSON texts and whether the values are equal."
        ),
        "read": [{"text": text, "number": number} for text, number in READ],
        "typed": [{"text": text, "type": name, "held": held} for text, name, held in TYPED],
        "equal": [{"a": a, "b": b, "equal": equal} for a, b, equal in EQUAL],
    }


def test_the_vectors_file_is_what_the_cases_build() -> None:
    assert json.loads(VECTORS_PATH.read_text(encoding="utf-8")) == build_vectors()


@pytest.mark.parametrize(("text", "number"), READ, ids=[t[:24] for t, _ in READ])
def test_a_number_is_the_double_nearest_to_its_text(text: str, number: str | None) -> None:
    if number is None:
        with pytest.raises(ValueError, match="no finite double"):
            parse_json_text(text)
        return
    value = parse_json_text(text)
    assert canonical_json(value).decode() == number
    # The number read is in the one form in which a double is held.
    assert value == number_form(double_of(value)) and type(value) is type(number_form(double_of(value)))


@pytest.mark.parametrize(("text", "name", "held"), TYPED, ids=[f"{t[:24]} as {n}" for t, n, _ in TYPED])
def test_a_typed_number_is_checked_and_held_as_a_double(text: str, name: str, held: str | None) -> None:
    value = parse_json_text(text)
    declared = ScalarType(Scalar(name))
    if held is None:
        assert type_problem(value, declared, []) is not None
        return
    assert type_problem(value, declared, []) is None
    assert canonical_json(normalize_value(value, declared)).decode() == held


@pytest.mark.parametrize(("a", "b", "equal"), EQUAL, ids=[f"{a[:20]} and {b[:20]}" for a, b, _ in EQUAL])
def test_two_numbers_are_equal_when_they_are_one_double(a: str, b: str, equal: bool) -> None:
    assert same_value(parse_json_text(a), parse_json_text(b)) is equal
    assert same_value(parse_json_text(b), parse_json_text(a)) is equal


def test_the_host_s_long_integers_are_read_as_doubles_too() -> None:
    """A caller in the host language can hand the engine an integer of any
    length without the parser.  It is the same double."""
    assert same_value(2**53, 2**53 + 1)
    assert not same_value(MAX_SAFE_INTEGER, MAX_SAFE_INTEGER + 1)
    assert type_problem(int(LONG), ScalarType(name=Scalar.FLOAT), []) is None
    assert normalize_value(int(LONG), ScalarType(name=Scalar.FLOAT)) == 1.2345678901234568e22
    assert normalize_value(int(LONG), ScalarType(name=Scalar.JSON)) == 1.2345678901234568e22
    # An integer too long for any double is no value of any type.
    for name in ("Integer", "Float", "Decimal", "JSON"):
        assert type_problem(10**400, ScalarType(Scalar(name)), []) is not None
    with pytest.raises(TypeError, match="not both JSON values"):
        same_value(10**400, 10**400)
    with pytest.raises(ValueError, match="no finite double"):
        canonical_json([10**400])


MEASURE = Charters().compile("""\
protocol Measure {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; reading: Float; count: Integer; any: JSON; }
  messages {
    a -> b.Report { out id; out reading; out count; out any; }
  }
}
""")["Measure"]


def _report(reading: str, count: str, any_: str) -> dict[str, Any]:
    return {
        "protocol": MEASURE.content_hash, "message": "Report", "keys": {},
        "out": {"id": "m-1", "reading": parse_json_text(reading), "count": parse_json_text(count), "any": parse_json_text(any_)},
    }


def test_the_engine_holds_each_number_as_its_double() -> None:
    result = Engine(MEASURE).step(Engine(MEASURE).initial_record({}), _report(LONG, "3.0", "[1.0, 9007199254740993]"))
    assert result["outcome"]["outcome"] == "accepted"
    [cell] = result["record"]["cells"]
    assert canonical_json(cell["values"]).decode() == '{"any":[1,9007199254740992],"count":3,"reading":1.2345678901234568e+22}'


def test_a_message_with_the_same_doubles_is_the_same_message_sent_twice() -> None:
    first = Engine(MEASURE).step(Engine(MEASURE).initial_record({}), _report(LONG, "3", "[9007199254740992]"))
    assert first["outcome"]["outcome"] == "accepted"
    # Other texts, the same doubles: the message is sent twice.
    again = Engine(MEASURE).step(first["record"], _report("1.2345678901234568e22", "3.0", "[9007199254740993]"))
    assert again["outcome"] == {"outcome": "duplicate"}
    # Another double: another message, which would produce what is already known.
    other = Engine(MEASURE).step(first["record"], _report("1.2345678901234570e22", "3", "[9007199254740992]"))
    assert other["outcome"]["outcome"] == "refused"
    assert {"parameter": "reading", "reason": "already known"} in other["outcome"]["reasons"]


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_numbers.py --write")
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {VECTORS_PATH}")
