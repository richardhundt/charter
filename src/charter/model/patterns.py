"""Portable regular-expression patterns for string scalars and ``Decimal``.

Each pattern completely defines syntactic validity for its scalar type with no
out-of-band checks. Patterns use only the portable regex subset common to JSON
Schema validators and constrained decoders (character classes, groups,
alternation, and counted repetition—no lookarounds, backreferences, inline
flags, or shorthand classes such as ``\\d``). Final pattern strings are pinned
in ``tests/wire/vectors/scalars.json``.

Compiled by :mod:`charter.model.check`; this module exports raw pattern strings only.
"""

from __future__ import annotations

from charter.model.models import Scalar

_YEAR = "(000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})"
_INNER_YEAR = "(000[2-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-8][0-9]{3}|9[0-8][0-9]{2}|99[0-8][0-9]|999[0-8])"
"""Years 0002–9998, where any valid UTC offset leaves the instant within 0001–9999."""
_MONTH_DAY = "((0[1-9]|1[0-2])-(0[1-9]|1[0-9]|2[0-8])|(0[13-9]|1[0-2])-(29|30)|(0[13578]|1[02])-31)"
_LEAP_YEAR = "([0-9]{2}(0[48]|[2468][048]|[13579][26])|(0[48]|[2468][048]|[13579][26])00)"
_DATE = f"({_YEAR}-{_MONTH_DAY}|{_LEAP_YEAR}-02-29)"
"""Valid Gregorian calendar date in years 0001–9999, including leap-year February 29."""
_INNER_DATE = f"({_INNER_YEAR}-{_MONTH_DAY}|{_LEAP_YEAR}-02-29)"
"""Valid Gregorian calendar date in years 0002–9998 (0001 and 9999 are non-leap years)."""
_TIME = r"([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](\.[0-9]{1,6}0*)?"
"""Time of day without leap seconds; fractional digits past microsecond must be zero."""
_OFFSET = "(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])"

_DUR_TIME = "T([0-9]+H([0-9]+M([0-9]+S)?)?|[0-9]+M([0-9]+S)?|[0-9]+S)"
_DUR_DATE = f"([0-9]+D|[0-9]+M([0-9]+D)?|[0-9]+Y([0-9]+M([0-9]+D)?)?)({_DUR_TIME})?"

_PCT = "%[0-9A-Fa-f]{2}"
_UNRESERVED_SUB = "A-Za-z0-9._~!$&'()*+,;="
"""RFC 3986 ``unreserved`` and ``sub-delims`` excluding ``-`` (placed last in character classes)."""
_PCHAR = f"([{_UNRESERVED_SUB}:@-]|{_PCT})"
_SEGMENT_NZ = f"{_PCHAR}+"
_SEGMENTS = f"(/{_PCHAR}*)*"
_H16 = "[0-9A-Fa-f]{1,4}"
_DEC_OCTET = "(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])"
_IPV4 = rf"{_DEC_OCTET}\.{_DEC_OCTET}\.{_DEC_OCTET}\.{_DEC_OCTET}"
_LS32 = f"({_H16}:{_H16}|{_IPV4})"
_IPV6 = "(" + "|".join((
    f"({_H16}:){{6}}{_LS32}",
    f"::({_H16}:){{5}}{_LS32}",
    f"({_H16})?::({_H16}:){{4}}{_LS32}",
    f"(({_H16}:)?{_H16})?::({_H16}:){{3}}{_LS32}",
    f"(({_H16}:){{0,2}}{_H16})?::({_H16}:){{2}}{_LS32}",
    f"(({_H16}:){{0,3}}{_H16})?::{_H16}:{_LS32}",
    f"(({_H16}:){{0,4}}{_H16})?::{_LS32}",
    f"(({_H16}:){{0,5}}{_H16})?::{_H16}",
    f"(({_H16}:){{0,6}}{_H16})?::",
)) + ")"
_IP_LITERAL = rf"\[({_IPV6}|[Vv][0-9A-Fa-f]+\.[{_UNRESERVED_SUB}:-]+)\]"
_AUTHORITY = f"(([{_UNRESERVED_SUB}:-]|{_PCT})*@)?({_IP_LITERAL}|([{_UNRESERVED_SUB}-]|{_PCT})*)(:[0-9]*)?"
"""RFC 3986 authority ``[userinfo "@"] host [":" port]`` (IPv4 is matched by reg-name)."""
_QUERY = f"([{_UNRESERVED_SUB}:@/?-]|{_PCT})*"

DATE_PATTERN = f"^{_DATE}$"
"""``Date`` pattern: ``YYYY-MM-DD`` Gregorian calendar date in years 0001–9999."""

DATETIME_PATTERN = f"^({_INNER_DATE}T{_TIME}{_OFFSET}|(0001|9999)-{_MONTH_DAY}T{_TIME}(Z|[+-]00:00))$"
"""``DateTime`` pattern: RFC 3339 timestamp with ``T`` and ``Z`` or numeric offset.

Restricts boundary years 0001 and 9999 to zero offset so every valid timestamp
normalizes to a UTC instant within years 0001–9999.
"""

DURATION_PATTERN = f"^P({_DUR_DATE}|{_DUR_TIME}|[0-9]+W)$"
"""``Duration`` pattern per RFC 3339 appendix A (e.g. ``P3D``, ``PT1H30M``, ``P2W``)."""

URI_PATTERN = (
    f"^[A-Za-z][A-Za-z0-9+.-]*:(//{_AUTHORITY}{_SEGMENTS}|/({_SEGMENT_NZ}{_SEGMENTS})?|{_SEGMENT_NZ}{_SEGMENTS})?"
    rf"(\?{_QUERY})?(#{_QUERY})?$"
)
"""``URI`` pattern: ASCII RFC 3986 URI (scheme, hierarchical part, optional query and fragment)."""

UUID_PATTERN = "^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$"
"""``UUID`` pattern: canonical ``8-4-4-4-12`` hexadecimal digits in either case."""

BYTES_PATTERN = "^([A-Za-z0-9_-]{4})*([A-Za-z0-9_-]{2}[AEIMQUYcgkosw048]|[A-Za-z0-9_-][AQgw])?$"
"""``Bytes`` pattern: canonical unpadded base64url (RFC 4648 sections 3.5 and 5; zero trailing bits)."""

STRING_PATTERNS: dict[Scalar, str] = {
    Scalar.DATE: DATE_PATTERN,
    Scalar.DATETIME: DATETIME_PATTERN,
    Scalar.DURATION: DURATION_PATTERN,
    Scalar.URI: URI_PATTERN,
    Scalar.UUID: UUID_PATTERN,
    Scalar.BYTES: BYTES_PATTERN,
}
"""Validity regex patterns for the six patterned string scalars."""

PLAIN_DECIMAL_PATTERN = r"^-?[0-9]+(\.[0-9]+)?$"
"""Unconstrained ``Decimal`` string pattern (optional sign, digits, optional fraction, no exponent)."""


def digits_pattern(precision: int, scale: int) -> str:
    """Return the regex pattern for ``Decimal(precision, scale)``.

    Allows an optional ``-``, up to ``precision - scale`` integer digits (or
    exactly ``0`` when ``scale == precision``), and up to ``scale`` fractional
    digits (omitting the decimal point when ``scale == 0``).
    """
    if scale == 0:
        return f"^-?[0-9]{{1,{precision}}}$"
    whole = "0" if scale == precision else f"[0-9]{{1,{precision - scale}}}"
    return rf"^-?{whole}(\.[0-9]{{1,{scale}}})?$"
