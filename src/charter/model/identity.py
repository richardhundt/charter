"""Canonical JSON serialization (RFC 8785) and content hashing for protocols.

Provides :func:`canonical_json` and :func:`hash_of` without depending on model
classes. Protocol objects serialize themselves via
:meth:`charter.model.protocol.Protocol.to_body` (schema in :mod:`charter.model.body`)
and compute their ``content_hash`` at construction time.

A protocol's **content hash** (``sha256:<64 lowercase hex>``) uniquely
identifies its executable semantics independent of declaration order, source
formatting, or documentation:

* **Semantic core only (specification section 7):** Includes roles and their
  declared role types, declared role type hierarchies (omitted if empty),
  parameters (adornment, key flag, declared type, participant role, and optional
  ``"private"``, ``"nilable"``, ``"personal"`` flags omitted when false to
  preserve hashes), messages (sender, receiver, adorned parameters), and
  declared reference kinds (omitted if empty). Excludes ``///`` doc comments,
  role type bodies, and charter annotations, which belong in the protocol
  document header (:mod:`charter.protocol`).
* **Order-independent:** Roles, parameters, messages, message parameters, struct
  fields, kinds, and role types are sorted by UTF-16 code units
  (:func:`charter.model.names.sorted_names`). Enum value lists retain their
  declared order because order is semantically significant.
* **Post-composition:** Composed protocols are hashed after flattening so
  equivalent expansions share the same hash regardless of authoring structure.
* **RFC 8785 canonical JSON:** Compact UTF-8 JSON with no whitespace, IEEE 754
  binary64 number formatting (section 3.2.2.3), RFC 8785 string escaping
  (section 3.2.2.2), and UTF-16 code-unit object key sorting (section 3.2.3).
  Non-JSON types, non-finite numbers, and lone surrogates are rejected.
* **Versioned envelope:** Carries ``"form": "charter.protocol/1"`` so future
  canonical formats produce disjoint hashes.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any

from charter.model.names import sorted_names
from charter.model.values import double_of, is_number

FORM = "charter.protocol/1"
"""Canonical protocol body format identifier."""

HASH_PREFIX = "sha256:"


def canonical_json(document: Any) -> bytes:
    """Serialize ``document`` to RFC 8785 canonical JSON UTF-8 bytes.

    Args:
        document: JSON-compatible value (dict, list/tuple, str, bool, int, float, or None).

    Returns:
        UTF-8 encoded canonical JSON bytes.

    Raises:
        TypeError: On unsupported Python types or non-string dict keys.
        ValueError: On non-finite/overflowing numbers or strings containing lone surrogates.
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
    elif is_number(value):
        # Format all numeric values as IEEE 754 doubles per RFC 8785.
        double = double_of(value)
        if double is None:
            raise ValueError(f"canonical JSON does not carry the number {value!r}: no finite double is nearest to it")
        out.append(float_text(double))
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
    """Format ``value`` as an RFC 8785 JSON string literal (section 3.2.2.2).

    Escapes ``"``, ``\\``, control characters U+0008/09/0A/0C/0D using
    two-character escapes, and other characters below U+0020 as lowercase
    ``\\u00xx``. Leaves ``/``, U+007F, and U+2028 unescaped.

    Raises:
        ValueError: If ``value`` contains a lone UTF-16 surrogate (U+D800–U+DFFF).
    """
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


def shortest_digits(value: float) -> tuple[str, int]:
    """Return the shortest round-trip decimal digits and decimal-point exponent for ``value > 0``.

    Returns ``(digits, point)`` with no leading or trailing zeros such that
    ``value == 0.<digits> * 10**point`` (e.g. ``1500.0 -> ("15", 4)``,
    ``0.001 -> ("1", -2)``). Relies on Python's shortest-representation
    ``float.__repr__`` (analogous to Ryu/Grisu/``Number::toString``).
    """
    text = float.__repr__(float(value))     # e.g. "1500.0", "1e+22", or "1.5e-07"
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
    """Format a finite float per RFC 8785 section 3.2.2.3 (ECMAScript ``Number::toString``).

    Uses positional notation in ``[1e-6, 1e21)``, scientific notation outside
    that range, omits trailing decimal points on integers, and renders ``-0.0``
    as ``"0"``.
    """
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


def hash_of(written: bytes) -> str:
    """Return ``"sha256:<64 lowercase hex>"`` for canonical JSON bytes ``written``."""
    return HASH_PREFIX + hashlib.sha256(written).hexdigest()


__all__ = [
    "FORM",
    "HASH_PREFIX",
    "canonical_json",
    "float_text",
    "hash_of",
    "shortest_digits",
    "string_text",
]
