"""Equality of two values.

The rules compare values in many places: a key of a candidate against a key
of a row, a value read against the value produced, an instance against the
instances already held.  This is the one meaning of "equal" for all of
them: two values are equal when they are of the same JSON type and are the
same value.

* ``true`` and ``false`` are equal only to themselves; ``true`` is not ``1``.
* Two numbers are equal when they are the same number: ``1`` and ``1.0`` are.
  A number is an IEEE 754 double (below), so two numbers are equal when
  they are the same double.
* Two strings are equal when they are the same string.
* ``null`` is equal only to ``null``.
* Two arrays are equal when they have the same length and equal items, in
  order.
* Two objects are equal when they have the same member names and equal
  values for each, whatever the order of the members.
* Values of two different JSON types are never equal.

The host language's own equality is not used: Python's takes ``True`` for
``1``, and an engine written in another language would not.  A value is
compared as it is held, after it was normalised on the way in
(:func:`flint.model.normal_form.normalize_value`); nothing is normalised here.

**What a number is.**  Every JSON number in a value is an IEEE 754 double
(binary64): the double nearest to the number that the text writes.  This is
the number model of RFC 8785 (sections 3.1 and 3.2.2.3), and RFC 8259
(section 6) names it as the one that interoperates.  So:

* ``1``, ``1.0`` and ``1e0`` are one number;
* an integer is exact within ±(2^53 − 1) (:data:`MAX_SAFE_INTEGER`), and
  beyond that it is the nearest double: ``9007199254740993`` is
  ``9007199254740992``;
* a text that no finite double is nearest to, such as ``1e400``, is not a
  value, and neither are infinity and not-a-number;
* a value that needs more digits than a double has is carried in a string,
  as a ``Decimal`` is.

The host's integers of any length are not used as such: :func:`double_of`
gives the double of a host number, and :func:`number_form` the one form in
which this implementation holds a double.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from enum import StrEnum
from typing import Any

MAX_SAFE_INTEGER = 2**53 - 1
"""The largest integer that a double holds exactly together with every
integer below it; its negation is the smallest."""


def is_number(value: Any) -> bool:
    """Whether *value* is a number of the host that can stand for a JSON
    number: an integer or a float.  ``true`` and ``false`` are never
    numbers."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def double_of(value: Any) -> float | None:
    """The IEEE 754 double that the number *value* is: the double nearest to
    it.  ``None`` when *value* is not a number, and when no finite double is
    nearest to it (an infinity, not-a-number, or an integer too long for a
    double)."""
    if not is_number(value):
        return None
    try:
        double = float(value)
    except OverflowError:
        return None
    if not math.isfinite(double):
        return None
    return double


def number_form(double: float) -> int | float:
    """The form in which this implementation holds the finite *double*: a
    host integer when it has no fraction and is within ±(2^53 − 1), and a
    host float otherwise.  Minus zero is zero.  The choice changes no
    value: it makes the host write ``1`` where RFC 8785 writes ``1``."""
    if double.is_integer() and -MAX_SAFE_INTEGER <= double <= MAX_SAFE_INTEGER:
        return int(double)
    return double


def same_value(a: Any, b: Any) -> bool:
    """Whether *a* and *b* are equal as JSON values (the module's doc)."""
    if type(a) is str and type(b) is str:
        # A shortcut, for speed only: two strings.  It decides nothing that
        # the cases below would decide another way, and a port can leave it
        # out.
        return a == b
    # One case for each JSON kind, and after it the case of one value of
    # that kind beside a value of another, which is never equal.  ``true``
    # and ``false`` come before the numbers: the host counts them as numbers.
    match a, b:
        case bool(), bool():
            return a is b
        case (bool(), _) | (_, bool()):
            return False
        case None, None:
            return True
        case (None, _) | (_, None):
            return False
        case (int() | float()), (int() | float()):
            # Two numbers are compared as doubles, never as the host's integers.
            first, second = double_of(a), double_of(b)
            if first is None or second is None:
                raise TypeError(f"{a!r} and {b!r} are not both JSON values")
            return first == second
        case ((int() | float()), _) | (_, (int() | float())):
            return False
        case str(), str():
            return a == b
        case (str(), _) | (_, str()):
            return False
        case Mapping(), Mapping():
            return a.keys() == b.keys() and all(same_value(a[name], b[name]) for name in a)
        case (Mapping(), _) | (_, Mapping()):
            return False
        case (list() | tuple()), (list() | tuple()):
            return len(a) == len(b) and all(same_value(x, y) for x, y in zip(a, b, strict=True))
        case _:
            raise TypeError(f"{a!r} and {b!r} are not both JSON values")


def kind_of(value: Any) -> str:
    """The JSON kind of *value*, in the words a refusal uses: ``null``, ``a
    boolean``, ``a number``, ``a string``, ``a list`` or ``an object``.  A
    refusal names the kind this way and never by the host's name for a
    type."""
    match value:
        case None:
            return "null"
        case bool():
            return "a boolean"
        case int() | float():
            return "a number"
        case str():
            return "a string"
        case list() | tuple():
            return "a list"
        case Mapping():
            return "an object"
        case _:
            return "a value that is not JSON"


def among(value: Any, values: Iterable[Any]) -> bool:
    """Whether *value* is equal (:func:`same_value`) to one of *values*."""
    return any(same_value(value, v) for v in values)


class TextFault(StrEnum):
    """Why a text is refused as a JSON value (:func:`parse_json_text`)."""

    NOT_JSON = "the text is not JSON"
    MEMBER_TWICE = "a member is written twice in one object"
    NO_NUMBER = "a number is not a finite double"
    HALF_OF_A_PAIR = "a string holds half of a surrogate pair"
    TOO_DEEP = "the text is nested too deep"


class TextRefused(ValueError):
    """A text that :func:`parse_json_text` refuses.  ``fault`` says why, so
    that a caller can name the rule that the text breaks; the text of the
    error is a sentence for a person."""

    fault: TextFault

    def __init__(self, fault: TextFault, sentence: str) -> None:
        super().__init__(sentence)
        self.fault = fault


def _no_member_twice(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for name, value in pairs:
        if name in seen:
            raise TextRefused(TextFault.MEMBER_TWICE, f"the member '{name}' is written twice in one object")
        seen[name] = value
    return seen


def _no_constant(name: str) -> Any:
    raise TextRefused(TextFault.NO_NUMBER, f"{name} is not a JSON value")


def _number_of_text(text: str) -> int | float:
    """The number that the JSON *text* writes: the double nearest to it, in
    the form of :func:`number_form`."""
    double = float(text)
    if not math.isfinite(double):
        raise TextRefused(TextFault.NO_NUMBER, f"the number {text} is not a JSON value here: no finite double is nearest to it")
    return number_form(double)


HALF_OF_A_PAIR = "a string holds half of a surrogate pair, which is no character"
"""The words of a refusal of a string with half of a surrogate pair."""

TOO_DEEP = "the text is nested deeper than this reader reads"
"""The words of a refusal of a text that is nested too deep."""


def has_half_of_a_pair(text: str) -> bool:
    """Whether the string *text* holds half of a surrogate pair that stands
    alone: a code point from U+D800 to U+DFFF.  It is no character, and
    UTF-8 cannot write it.  In a string that a JSON text wrote, the two
    halves of a pair are one character already, so a half that is left
    stood alone."""
    for character in text:
        if 0xD800 <= ord(character) <= 0xDFFF:
            return True
    return False


def holds_half_of_a_pair(value: Any) -> bool:
    """Whether a string in the JSON value *value*, at any depth, holds half
    of a surrogate pair.  The name of a member is a string too."""
    match value:
        case str():
            return has_half_of_a_pair(value)
        case list() | tuple():
            for item in value:
                if holds_half_of_a_pair(item):
                    return True
            return False
        case Mapping():
            for name, member in value.items():
                if isinstance(name, str) and has_half_of_a_pair(name):
                    return True
                if holds_half_of_a_pair(member):
                    return True
            return False
        case _:
            return False


def nests_deeper_than(value: Any, limit: int) -> bool:
    """Whether the depth of nesting of the JSON value *value* is more than
    *limit*.  The depth of a value that is not a list and not an object is
    0; that of an empty list or object is 1; that of any other list or
    object is 1 more than the largest depth of a value in it.

    It stops as soon as the answer is known, so it never goes deeper into
    *value* than *limit* and one more."""
    match value:
        case list() | tuple():
            members: Iterable[Any] = value
        case Mapping():
            members = value.values()
        case _:
            return False
    if limit == 0:
        return True
    for member in members:
        if nests_deeper_than(member, limit - 1):
            return True
    return False


def parse_json_text(text: str) -> Any:
    """The JSON value that *text* writes, or a :class:`TextRefused`, which
    is a ``ValueError`` that says why.

    Every number is read as a double (the module's doc), so ``1.0`` is the
    number ``1`` and a long integer is the double nearest to it.  A number
    that no finite double is nearest to is refused.

    Three things that many JSON parsers let through are refused here, and a
    port has to ask the same of its parser or check them itself: a member
    written twice in one object; the words ``NaN``, ``Infinity`` and
    ``-Infinity``, which are not JSON; and a string, or the name of a
    member, with half of a surrogate pair.

    A text that is nested deeper than the host's parser reads is refused
    too, and is not an error of the host.  That limit is the host's.  The
    limit of the specification is for the text of a protocol document, and
    the reader of a document counts it (:func:`nests_deeper_than`)."""
    try:
        value = json.loads(
            text, object_pairs_hook=_no_member_twice, parse_constant=_no_constant,
            parse_int=_number_of_text, parse_float=_number_of_text,
        )
        broken = holds_half_of_a_pair(value)
    except RecursionError:
        raise TextRefused(TextFault.TOO_DEEP, TOO_DEEP) from None
    except json.JSONDecodeError as err:
        raise TextRefused(TextFault.NOT_JSON, f"the text is not JSON: {err}") from None
    if broken:
        raise TextRefused(TextFault.HALF_OF_A_PAIR, HALF_OF_A_PAIR)
    return value


__all__ = [
    "HALF_OF_A_PAIR", "MAX_SAFE_INTEGER", "TOO_DEEP", "TextFault", "TextRefused", "among", "double_of", "has_half_of_a_pair",
    "holds_half_of_a_pair", "is_number", "kind_of", "nests_deeper_than", "number_form", "parse_json_text", "same_value",
]
