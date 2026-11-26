"""Protocol identity: the canonical form of a compiled protocol and its hash.

Two parties can only agree to a protocol if they can name it precisely.
The name alone does not do that (anyone can call a protocol ``Refund``),
and the source text does not either (comments, layout and declaration
order change the text without changing what the protocol means).  The
**content hash** names the protocol by its meaning: it is SHA-256 over a
canonical serialisation of the compiled :class:`~flint.model.models.Protocol`,
keeping exactly what the engine and the verifier act on and dropping
everything that is documentation.

Spec v0.3, appendix C, is the normative description.  In short:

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
* **Post-normalization.**  A composite protocol (spec section 16) hashes by
  its flattened form, so two parties holding the same expansion agree on
  it however they spelled the ``include`` clauses.
* **Canonical JSON.**  The one canonical JSON of appendix C.4, shared by
  every content-addressed record: RFC 8785 restricted to objects, arrays,
  strings, booleans, ``null``, integers within ±(2^53 − 1) and
  ``Float``-typed values marked :class:`CanonicalFloat`; members sorted by
  code point, no whitespace, UTF-8.  It is :mod:`flint.core.identity`'s,
  copied byte for byte so this package stays dependency-free.  A protocol's
  form holds no numbers at all.
* **Versioned form.**  The document carries ``"form": "flint.protocol/1"``;
  a later canonical form yields distinct hashes rather than silent
  collisions.

The hash is written ``sha256:<64 lowercase hex>``.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from flint.model.models import EnumType, ListType, OptionalType, ParamType, Protocol, RecordType, RefType, ScalarType

FORM = "flint.protocol/1"
"""``flint.protocol/1`` since 2026-11-24.  It is the platform's ``verilon.protocol/2``
with a role's type as the name the charter declares (``Agent``, or a declared
type) and the declared role types listed as `roleTypes`."""
"""Identifier of the canonical form this module produces."""

HASH_PREFIX = "sha256:"

# The canonical JSON below (and canonical_timestamp) is flint.core.identity's,
# copied byte for byte so flint-wire stays dependency-free; tests/core/test_canonical_json.py runs
# both over the shared vectors (spec appendix C.4).

MAX_SAFE_INTEGER = 2**53 - 1
"""The largest integer canonical JSON writes as a number (and its negation the smallest)."""

DECIMAL_PATTERN = r"^-?(0|[1-9][0-9]*)(\.[0-9]*[1-9])?$"
"""The normalised decimal string: no exponent, no redundant zeros, no ``-0``."""

PLAIN_DECIMAL_PATTERN = r"^-?[0-9]+(\.[0-9]+)?$"
"""A decimal as a client may spell it: digits with an optional point and
digits, no exponent.  :func:`normalize_decimal` turns it into the
normalised form."""

_DECIMAL_RE = re.compile(DECIMAL_PATTERN)
_PLAIN_DECIMAL_RE = re.compile(PLAIN_DECIMAL_PATTERN)


def canonical_type(t: ParamType) -> dict[str, Any]:
    """The canonical JSON document of a declared parameter type."""
    if isinstance(t, ScalarType):
        # Digits only when declared, so a type without them keeps its form
        # and every protocol without them its hash (record 0030).
        digits = {} if t.precision is None else {"precision": t.precision, "scale": t.scale}
        return {"kind": "scalar", "name": t.name, **digits}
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
                for f in sorted(t.fields, key=lambda f: f.name)
            ],
        }
    raise TypeError(f"unknown parameter type {t!r}")


def canonical_form(protocol: Protocol) -> dict[str, Any]:
    """The canonical JSON document of *protocol*: its semantic core, sorted."""
    parameters: list[dict[str, Any]] = []
    for p in sorted(protocol.parameters, key=lambda p: p.name):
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
    for m in sorted(protocol.messages, key=lambda m: m.name):
        by_adornment: dict[str, list[str]] = {"in": [], "out": [], "nil": []}
        for mp in m.parameters:
            by_adornment[mp.is_.value].append(mp.name)
        messages.append({
            "name": m.name,
            "sender": m.sender,
            "receiver": m.receiver,
            "in": sorted(by_adornment["in"]),
            "out": sorted(by_adornment["out"]),
            "nil": sorted(by_adornment["nil"]),
        })

    document: dict[str, Any] = {
        "form": FORM,
        "name": protocol.name,
        "roles": [
            {"name": r.name, "type": r.type}
            for r in sorted(protocol.roles, key=lambda r: r.name)
        ],
        "parameters": parameters,
        "messages": messages,
    }
    # Absent rather than empty, as kinds are: a protocol whose roles are all
    # Agent declares no role type.
    if protocol.role_types:
        document["roleTypes"] = [
            {"name": t.name, "extends": t.extends}
            for t in sorted(protocol.role_types, key=lambda t: t.name)
        ]
    # Absent rather than empty, so a protocol without declared kinds hashes
    # as it did before kinds were declared.
    if protocol.kinds:
        document["kinds"] = sorted(protocol.kinds)
    return document


class CanonicalFloat(float):
    """A float the schema types ``Float``: the one float canonical JSON writes.

    The marker is the class attribute ``__canonical_float__``, not the class,
    so flint-wire's twin (:class:`flint.model.identity.CanonicalFloat`) is
    accepted here and this one there.  It is a ``float`` in every other
    respect, so a marked value compares, hashes and serialises as one.
    """

    __canonical_float__ = True

    def __repr__(self) -> str:
        return f"CanonicalFloat({float.__repr__(self)})"


def canonical_json(document: Any) -> bytes:
    """RFC 8785 canonical JSON of *document* (appendix C.4).

    Raises :class:`TypeError` on a value canonical JSON does not carry (a
    bare float, a ``Decimal``, a datetime, bytes, any other object) and on an
    object member whose name is not a string; :class:`ValueError` on an
    integer outside ±(2^53 − 1) and on a non-finite ``Float``.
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
        out.append(json.dumps(value, ensure_ascii=False))
    elif isinstance(value, int):
        if not -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER:
            raise ValueError(
                f"canonical JSON carries integers within ±(2^53 − 1); {value} is outside it"
            )
        out.append(int.__repr__(value))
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
        for key in sorted(value):
            if not isinstance(key, str):
                raise TypeError("canonical JSON object members must be strings")
            if not first:
                out.append(",")
            first = False
            out.append(json.dumps(key, ensure_ascii=False))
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
            "the producer converts them first (appendix C.4)"
        )


def float_text(value: float) -> str:
    """RFC 8785's number rule (ECMAScript ``Number::toString``) for *value*:
    the shortest round-trip digits, positional between 1e-7 and 1e21,
    ``1e+21`` style outside it, integral values without a point, ``-0`` as ``0``."""
    if not math.isfinite(value):
        raise ValueError(f"canonical JSON does not carry the number {value!r}")
    if value == 0:
        return "0"
    sign = "-" if value < 0 else ""
    shortest = Decimal(float.__repr__(abs(float(value)))).normalize()
    _, digit_tuple, exponent = shortest.as_tuple()
    assert isinstance(exponent, int), "a finite value's exponent is an int"
    digits = "".join(str(d) for d in digit_tuple)
    k = len(digits)
    n = exponent + k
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


def normalize_decimal(value: int | float | Decimal | str) -> str:
    """The normalised decimal string of *value* (spec 6.1).

    Optional ``-``, digits, optional ``.`` and digits; no exponent, no
    leading zeros but the one before the point, no trailing zeros after
    it, no trailing point, ``-0`` as ``0``.  A float converts through its
    shortest round-trip text (``Decimal(repr(f))``), so ``9.99`` is
    ``"9.99"``.  A string must already be a plain decimal (digits with an
    optional point and digits); it is normalised, never parsed as a float.

    Raises :class:`ValueError` for a non-finite number or a string that is
    not a plain decimal, :class:`TypeError` for a bool or any other type.
    """
    if isinstance(value, bool):
        raise TypeError("a boolean is not a decimal")
    if isinstance(value, str):
        if not _PLAIN_DECIMAL_RE.fullmatch(value):
            raise ValueError(f"{value!r} is not a decimal string")
        number = Decimal(value)
    elif isinstance(value, int):
        number = Decimal(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{value!r} is not a decimal")
        number = Decimal(float.__repr__(value))
    elif isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"{value!r} is not a decimal")
        number = value
    else:
        raise TypeError(f"{type(value).__name__} is not a decimal")
    try:
        text = format(number, "f")
    except InvalidOperation as err:  # pragma: no cover - finite decimals always format
        raise ValueError(f"{value!r} is not a decimal") from err
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text == "-0":
        text = "0"
    return text


def is_normalized_decimal(value: object) -> bool:
    """Is *value* a decimal string in the normalised form?"""
    return isinstance(value, str) and _DECIMAL_RE.fullmatch(value) is not None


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


def canonical_timestamp(value: datetime) -> str:
    """*value* as RFC 3339 in UTC with a ``Z`` suffix and six fractional
    digits, ``2026-11-04T09:30:00.250000Z``.  A naive datetime is refused:
    it names no instant."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"a canonical timestamp needs a timezone; {value.isoformat()} has none")
    # Not ``strftime``: the C library decides whether ``%Y`` pads a year
    # below 1000, and a ``DateTime`` has those years (record 0029).
    return value.astimezone(timezone.utc).replace(tzinfo=None).isoformat(timespec="microseconds") + "Z"


def normalize_datetime(value: str) -> str:
    """The normalised form of a ``DateTime`` (record 0029): the instant
    *value* names, as :func:`canonical_timestamp` writes it.

    *value* is one the type's pattern accepts (an RFC 3339 ``date-time`` with
    an offset, fractional digits past the sixth only zeros, and in the years
    0001 and 9999 a zero offset), so reading it keeps six fractional digits
    and rounds nothing, and its instant is in the years 0001 to 9999 (record
    0031).
    """
    return canonical_timestamp(datetime.fromisoformat(value))


def canonical_bytes(protocol: Protocol) -> bytes:
    """The bytes the content hash is computed over."""
    return canonical_json(canonical_form(protocol))


def content_hash(protocol: Protocol) -> str:
    """The content identity of *protocol*: ``sha256:`` plus 64 hex digits."""
    return HASH_PREFIX + hashlib.sha256(canonical_bytes(protocol)).hexdigest()


def is_content_hash(value: str) -> bool:
    """Is *value* spelled like a content hash?"""
    if not value.startswith(HASH_PREFIX) or len(value) != len(HASH_PREFIX) + 64:
        return False
    digits = value[len(HASH_PREFIX):]
    return all(c in "0123456789abcdef" for c in digits)


def short_hash(value: str, digits: int = 12) -> str:
    """A display form: the first *digits* hex digits after the prefix."""
    body = value[len(HASH_PREFIX):] if value.startswith(HASH_PREFIX) else value
    return body[:digits]


__all__ = [
    "DECIMAL_PATTERN",
    "FORM",
    "HASH_PREFIX",
    "MAX_SAFE_INTEGER",
    "PLAIN_DECIMAL_PATTERN",
    "CanonicalFloat",
    "canonical_bytes",
    "canonical_form",
    "canonical_json",
    "canonical_timestamp",
    "canonical_type",
    "content_hash",
    "float_text",
    "is_content_hash",
    "is_normalized_decimal",
    "marked",
    "normalize_datetime",
    "normalize_decimal",
    "short_hash",
]
