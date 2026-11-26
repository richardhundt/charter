"""Protocol identity: the canonical form of a compiled protocol and its hash.

Two parties can only agree to a protocol if they can name it precisely.
The name alone does not do that (anyone can call a protocol ``Refund``),
and the source text does not either (comments, layout and declaration
order change the text without changing what the protocol means).  The
**content hash** names the protocol by its meaning: it is SHA-256 over a
canonical serialisation of the compiled :class:`~flint.model.models.Protocol`,
keeping exactly what the engine and the verifier act on and dropping
everything that is documentation.

The specification's section 7 is to be the normative description.  It is
not written yet, so for now this text is the description.  In short:

* **Semantic core only.**  Roles with their declared role type, the role
  types the protocol declares with the type each extends (only when it
  declares any), parameters with
  their adornment, key flag, declared type, participant role and
  ``"private": true`` when the parameter is private, ``"nilable": true``
  when it is nilable and ``"personal": true`` when it is personal (each
  absent otherwise, so a protocol without them keeps its hash), messages
  with sender, receiver and adorned parameters, and the kinds the protocol
  declares for its references (only when it declares any).  Message
  instructions (``///`` doc comments), the bodies of role type
  declarations and the annotations a charter declares and passes through
  are not part of it: they travel in the head of the protocol
  document (:mod:`flint.document`), and the canonical form is its body.
* **Order-free.**  Roles, parameters, messages, a message's parameters and
  a record type's fields are sorted by name, so declaration order does
  not change the identity.  An enumeration's values are the exception:
  their order is declared meaning and is kept.
* **After composition.**  A protocol that was composed of others is hashed
  in its flattened form, so two parties that hold the same expansion agree
  on it however the composition was written.
* **Canonical JSON.**  One canonical JSON for everything that is hashed:
  RFC 8785, for the values it is handed.  Those are objects, arrays,
  strings, booleans, ``null``, integers within ±(2^53 − 1) and
  ``Float``-typed values marked :class:`CanonicalFloat`; any other value is
  refused.  No whitespace, UTF-8.  Strings and numbers are written as RFC
  8785 writes them (sections 3.2.2.2 and 3.2.2.3).  The members of an
  object are sorted as RFC 8785 sorts them (section 3.2.3): by the UTF-16
  code units of their names (:func:`sorted_names`).  A protocol's form
  holds no numbers at all.
* **One order of names.**  The lists of the canonical form (roles,
  parameters, messages, the fields of a record, kinds, role types) are
  sorted by name in that same order, and so is every list that the engine
  returns by name.
* **Versioned form.**  The document carries ``"form": "flint.protocol/1"``.
  A later canonical form has another name, so its hashes are distinct.

The hash is written ``sha256:<64 lowercase hex>``.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from flint.model.models import EnumType, ListType, OptionalType, ParamType, Protocol, RecordType, RefType, ScalarType

FORM = "flint.protocol/1"
"""The name of the canonical form this module writes."""

HASH_PREFIX = "sha256:"

MAX_SAFE_INTEGER = 2**53 - 1
"""The largest integer canonical JSON writes as a number (and its negation the smallest)."""

PLAIN_DECIMAL_PATTERN = r"^-?[0-9]+(\.[0-9]+)?$"
"""A decimal as a client may spell it: digits with an optional point and
digits, no exponent.  :func:`normalize_decimal` turns it into the
normalised form."""

_PLAIN_DECIMAL_RE = re.compile(PLAIN_DECIMAL_PATTERN)


def code_units(name: str) -> bytes:
    """The UTF-16 code units of *name*, as bytes that compare as the code
    units do: two bytes for each unit, the high byte first.  A character
    above U+FFFF is two units, a surrogate pair.  Half of a pair that stands
    alone is kept as the one unit it is, so that every string has a place in
    the order.

    Where strings are held as UTF-16 (JavaScript, Java, C#), this is the
    language's own comparison of two strings and no function is needed.
    Python compares strings by code point, which differs when a character
    above U+FFFF meets one from U+E000 to U+FFFF."""
    return name.encode("utf-16-be", "surrogatepass")


def sorted_names(names: Iterable[str]) -> list[str]:
    """*names* in the one order of names: by UTF-16 code units, as RFC 8785
    orders the members of an object (section 3.2.3); the shorter first when
    one name begins the other.  Every sort of names in the canonical form,
    in canonical JSON and in the answers of the engine is this one."""
    return sorted(names, key=code_units)


def _units_of_name(item: Any) -> bytes:
    return code_units(item.name)


def _sorted_by_name(items: Iterable[Any]) -> list[Any]:
    """*items*, each of which has a ``name``, in the order of
    :func:`sorted_names`.  No two have one name (the model refuses that)."""
    return sorted(items, key=_units_of_name)


def canonical_type(t: ParamType) -> dict[str, Any]:
    """The canonical JSON document of a declared parameter type."""
    if isinstance(t, ScalarType):
        scalar: dict[str, Any] = {"kind": "scalar", "name": t.name}
        # The digits are members only when the type declares them.
        if t.precision is not None:
            scalar["precision"] = t.precision
            scalar["scale"] = t.scale
        return scalar
    if isinstance(t, OptionalType):
        return {"kind": "optional", "inner": canonical_type(t.inner)}
    if isinstance(t, ListType):
        return {"kind": "list", "item": canonical_type(t.item)}
    if isinstance(t, RefType):
        return {"kind": "ref", "of": t.of}
    if isinstance(t, EnumType):
        return {"kind": "enum", "values": list(t.values)}
    if isinstance(t, RecordType):
        return {
            "kind": "record",
            "fields": [
                {"name": f.name, "type": canonical_type(f.type)}
                for f in _sorted_by_name(t.fields)
            ],
        }
    raise TypeError(f"unknown parameter type {t!r}")


def canonical_form(protocol: Protocol) -> dict[str, Any]:
    """The canonical JSON document of *protocol*: its semantic core, sorted."""
    parameters: list[dict[str, Any]] = []
    for p in _sorted_by_name(protocol.parameters):
        entry: dict[str, Any] = {
            "name": p.name,
            "is": p.is_.value,
            "key": p.key,
            "type": canonical_type(p.datatype),
        }
        if p.role is not None:
            entry["role"] = p.role
        if p.private:
            entry["private"] = True
        if p.nilable:
            entry["nilable"] = True
        if p.personal:
            entry["personal"] = True
        parameters.append(entry)

    messages: list[dict[str, Any]] = []
    for m in _sorted_by_name(protocol.messages):
        by_adornment: dict[str, list[str]] = {"in": [], "out": [], "nil": []}
        for mp in m.parameters:
            by_adornment[mp.is_.value].append(mp.name)
        messages.append({
            "name": m.name,
            "sender": m.sender,
            "receiver": m.receiver,
            "in": sorted_names(by_adornment["in"]),
            "out": sorted_names(by_adornment["out"]),
            "nil": sorted_names(by_adornment["nil"]),
        })

    document: dict[str, Any] = {
        "form": FORM,
        "name": protocol.name,
        "roles": [
            {"name": r.name, "type": r.type}
            for r in _sorted_by_name(protocol.roles)
        ],
        "parameters": parameters,
        "messages": messages,
    }
    # Absent, not empty, when the protocol declares no role type.
    if len(protocol.role_types) > 0:
        document["roleTypes"] = [
            {"name": t.name, "extends": t.extends}
            for t in _sorted_by_name(protocol.role_types)
        ]
    # Absent, not empty, when the protocol declares no kind.
    if len(protocol.kinds) > 0:
        document["kinds"] = sorted_names(protocol.kinds)
    return document


class CanonicalFloat(float):
    """A float the schema types ``Float``: the one float canonical JSON writes.

    The mark is the class attribute ``__canonical_float__``.  A marked
    value is a ``float`` in every other respect: it compares, hashes and
    serialises as one.
    """

    __canonical_float__ = True

    def __repr__(self) -> str:
        return f"CanonicalFloat({float.__repr__(self)})"


def canonical_json(document: Any) -> bytes:
    """The canonical JSON of *document* (the module's doc), as UTF-8.

    Raises :class:`TypeError` on a value canonical JSON does not carry (a
    bare float, a ``Decimal``, a datetime, bytes, any other object) and on an
    object member whose name is not a string; :class:`ValueError` on an
    integer outside ±(2^53 − 1), on a ``Float`` that is not finite, and on
    a string with half of a surrogate pair, which UTF-8 cannot write.
    """
    out: list[str] = []
    _write(document, out)
    return "".join(out).encode("utf-8")


def _write(value: Any, out: list[str]) -> None:
    if value is None:
        out.append("null")
    elif value is True:
        out.append("true")
    elif value is False:
        out.append("false")
    elif isinstance(value, str):
        out.append(string_text(value))
    elif isinstance(value, int):
        if not -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER:
            raise ValueError(
                f"canonical JSON carries integers within ±(2^53 − 1); {value} is outside it"
            )
        out.append(_integer_text(value))
    elif isinstance(value, float):
        if getattr(type(value), "__canonical_float__", False) is not True:
            raise TypeError(
                "canonical JSON does not carry floats: a Float-typed value is marked "
                "CanonicalFloat by its producer, a Decimal is a decimal string"
            )
        out.append(float_text(value))
    elif isinstance(value, dict):
        out.append("{")
        first = True
        for key in value:
            if not isinstance(key, str):
                raise TypeError("canonical JSON object members must be strings")
        for key in sorted_names(value):
            if not first:
                out.append(",")
            first = False
            out.append(string_text(key))
            out.append(":")
            _write(value[key], out)
        out.append("}")
    elif isinstance(value, (list, tuple)):
        out.append("[")
        for i, item in enumerate(value):
            if i:
                out.append(",")
            _write(item, out)
        out.append("]")
    else:
        raise TypeError(
            f"canonical JSON does not carry {type(value).__name__} values; "
            "the producer converts them first"
        )


_TWO_CHARACTER_ESCAPES = {
    '"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t",
}
_HEX = "0123456789abcdef"


def string_text(value: str) -> str:
    """*value* as canonical JSON writes a string (RFC 8785, section
    3.2.2.2): between two ``"``; ``"`` and ``\\`` each after a ``\\``;
    the five characters U+0008, U+0009, U+000A, U+000C and U+000D as
    ``\\b``, ``\\t``, ``\\n``, ``\\f`` and ``\\r``; every other
    character below U+0020 as ``\\u00`` and its two hexadecimal digits in
    lower case; every other character as it is.  ``/``, U+007F and U+2028
    are not escaped.  Half of a surrogate pair that stands alone is refused
    (``ValueError``): it is no character, and UTF-8 cannot write it."""
    out = ['"']
    for character in value:
        code = ord(character)
        if 0xD800 <= code <= 0xDFFF:
            raise ValueError("a string that holds half of a surrogate pair has no canonical JSON")
        if character in _TWO_CHARACTER_ESCAPES:
            out.append(_TWO_CHARACTER_ESCAPES[character])
        elif code < 0x20:
            out.append("\\u00" + _HEX[code // 16] + _HEX[code % 16])
        else:
            out.append(character)
    out.append('"')
    return "".join(out)


def _integer_text(value: int) -> str:
    """The digits of the integer *value* in base ten, after ``-`` when it is
    negative.  ``int(value)`` first, so that a host type that extends the
    integer and prints itself another way is still written as its digits."""
    return format(int(value), "d")


def shortest_digits(value: float) -> tuple[str, int]:
    """The shortest decimal digits that read back as *value*, a finite
    double above zero, and the place of the point: *value* is ``0.DIGITS``
    times ten to that power.  The digits have no zero at either end.  So
    ``1500.0`` is ``("15", 4)`` and ``0.001`` is ``("1", -2)``.

    This is the one thing here that is asked of the host.  Python's
    ``repr`` of a float writes these digits; elsewhere it is the shortest
    round-trip conversion of the language (Ryu, Grisu, ``Number::toString``).
    The rest of this function only reads the host's text."""
    text = float.__repr__(float(value))     # as "1500.0", "1e+22" or "1.5e-07"
    mantissa, _, power = text.partition("e")
    whole, _, places = mantissa.partition(".")
    digits = whole + places
    point = len(whole)
    if power != "":
        point += int(power)
    while digits.startswith("0"):
        digits = digits[1:]
        point -= 1
    while digits.endswith("0"):
        digits = digits[:-1]
    return digits, point


def float_text(value: float) -> str:
    """RFC 8785's number rule (section 3.2.2.3; ECMAScript
    ``Number::toString``) for *value*: the shortest round-trip digits,
    positional between 1e-7 and 1e21, ``1e+21`` style outside it, integral
    values without a point, ``-0`` as ``0``."""
    if not math.isfinite(value):
        raise ValueError(f"canonical JSON does not carry the number {value!r}")
    if value == 0:
        return "0"
    sign = "-" if value < 0 else ""
    digits, n = shortest_digits(abs(float(value)))
    k = len(digits)
    if k <= n <= 21:
        body = digits + "0" * (n - k)
    elif 0 < n <= 21:
        body = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        body = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        mantissa = digits[0] + ("." + digits[1:] if k > 1 else "")
        body = f"{mantissa}e{'+' if e >= 0 else '-'}{abs(e)}"
    return sign + body


def _positional(digits: str, point: int) -> str:
    """The digits of :func:`shortest_digits` written with no exponent:
    ``("15", 4)`` is ``1500``, ``("15", 1)`` is ``1.5`` and ``("1", -2)`` is
    ``0.001``."""
    if point <= 0:
        return "0." + "0" * (-point) + digits
    if point >= len(digits):
        return digits + "0" * (point - len(digits))
    return digits[:point] + "." + digits[point:]


def _normalized_plain(text: str) -> str:
    """The normalised form of *text*, a plain decimal (an optional ``-``,
    digits, and optionally a point and digits): no zero before the first
    digit but the one before the point, no zero after the last digit behind
    the point, no point with nothing behind it, and zero as ``0`` with no
    sign."""
    negative = text.startswith("-")
    body = text[1:] if negative else text
    whole, _, places = body.partition(".")
    while len(whole) > 1 and whole.startswith("0"):
        whole = whole[1:]
    while places.endswith("0"):
        places = places[:-1]
    if whole == "0" and places == "":
        return "0"
    plain = whole if places == "" else whole + "." + places
    return "-" + plain if negative else plain


def normalize_decimal(value: int | float | Decimal | str) -> str:
    """The normalised decimal string of *value*.

    Optional ``-``, digits, optional ``.`` and digits; no exponent, no
    leading zeros but the one before the point, no trailing zeros after
    it, no trailing point, ``-0`` as ``0``.  A float is written with its
    shortest round-trip digits (:func:`shortest_digits`), so ``9.99`` is
    ``"9.99"``.  A string must already be a plain decimal (digits with an
    optional point and digits); it is normalised as text, never read as a
    float.

    Raises :class:`ValueError` for a non-finite number or a string that is
    not a plain decimal, :class:`TypeError` for a bool or any other type.
    """
    if isinstance(value, bool):
        raise TypeError("a boolean is not a decimal")
    if isinstance(value, str):
        if not _PLAIN_DECIMAL_RE.fullmatch(value):
            raise ValueError(f"{value!r} is not a decimal string")
        return _normalized_plain(value)
    if isinstance(value, int):
        return _integer_text(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{value!r} is not a decimal")
        if value == 0:
            return "0"
        digits, point = shortest_digits(abs(float(value)))
        plain = _positional(digits, point)
        return "-" + plain if value < 0 else plain
    if isinstance(value, Decimal):
        # The host's decimal type.  It is not a JSON value; it is accepted
        # until what a number is here is decided
        # (``docs/portability-review.md``, M3).
        if not value.is_finite():
            raise ValueError(f"{value!r} is not a decimal")
        return _normalized_plain(format(value, "f"))
    raise TypeError(f"{type(value).__name__} is not a decimal")


def marked(value: Any) -> Any:
    """*value* with every float marked :class:`CanonicalFloat`, for canonical
    JSON where no schema is at hand: a binding's text, and a key value's
    form as a lookup key.  Never for a record that is hashed or signed,
    where the schema says which floats are ``Float``."""
    if isinstance(value, float):
        return CanonicalFloat(value)
    if isinstance(value, dict):
        return {k: marked(x) for k, x in value.items()}
    if isinstance(value, list | tuple):
        return [marked(x) for x in value]
    return value


def _days_in(year: int, month: int) -> int:
    """The days of *month* in *year*: February has 29 in a leap year, a
    year divisible by 4 and not by 100 unless by 400."""
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    if month in (4, 6, 9, 11):
        return 30
    return 31


def _padded(number: int, width: int) -> str:
    """*number*, which is not negative, in base ten with zeros before it up
    to *width* digits."""
    return str(number).rjust(width, "0")


def normalize_datetime(value: str) -> str:
    """The normalised form of a ``DateTime``: the instant *value* names, as
    RFC 3339 in UTC with ``Z`` and six fractional digits,
    ``2026-11-04T09:30:00.250000Z``.

    *value* is one the type's pattern accepts (an RFC 3339 ``date-time`` with
    an offset, fractional digits past the sixth only zeros, and in the years
    0001 and 9999 a zero offset), so reading it keeps six fractional digits
    and rounds nothing, and its instant is in the years 0001 to 9999.  A
    *value* of another shape is not checked here; the check of the type
    comes first.

    The steps: read the fields by their places; take the offset from the
    hour and the minute; when that passes midnight, move the date one day,
    and with it the month and the year when the day passes the end of one.
    """
    year, month, day = int(value[0:4]), int(value[5:7]), int(value[8:10])
    hour, minute, second = int(value[11:13]), int(value[14:16]), value[17:19]
    rest = value[19:]
    fraction = ""
    if rest.startswith("."):
        end = 1
        while end < len(rest) and rest[end] in "0123456789":
            end += 1
        fraction = rest[1:end][:6]
        rest = rest[end:]
    fraction = fraction.ljust(6, "0")
    offset = 0      # in minutes, east of UTC
    if rest != "Z":
        offset = int(rest[1:3]) * 60 + int(rest[4:6])
        if rest[0] == "-":
            offset = -offset
    minutes = hour * 60 + minute - offset
    if minutes < 0:
        minutes += 24 * 60
        day -= 1
        if day < 1:
            month -= 1
            if month < 1:
                month = 12
                year -= 1
            day = _days_in(year, month)
    elif minutes >= 24 * 60:
        minutes -= 24 * 60
        day += 1
        if day > _days_in(year, month):
            day = 1
            month += 1
            if month > 12:
                month = 1
                year += 1
    date = _padded(year, 4) + "-" + _padded(month, 2) + "-" + _padded(day, 2)
    time = _padded(minutes // 60, 2) + ":" + _padded(minutes % 60, 2) + ":" + second
    return date + "T" + time + "." + fraction + "Z"


def canonical_bytes(protocol: Protocol) -> bytes:
    """The bytes the content hash is computed over."""
    return canonical_json(canonical_form(protocol))


def content_hash(protocol: Protocol) -> str:
    """The content identity of *protocol*: ``sha256:`` plus 64 hex digits."""
    return HASH_PREFIX + hashlib.sha256(canonical_bytes(protocol)).hexdigest()


__all__ = [
    "FORM",
    "HASH_PREFIX",
    "MAX_SAFE_INTEGER",
    "PLAIN_DECIMAL_PATTERN",
    "CanonicalFloat",
    "canonical_bytes",
    "canonical_form",
    "canonical_json",
    "canonical_type",
    "code_units",
    "content_hash",
    "float_text",
    "marked",
    "normalize_datetime",
    "normalize_decimal",
    "shortest_digits",
    "sorted_names",
    "string_text",
]
