"""The patterns of the string scalars and of a decimal.

Each pattern is all of its type's validity: a value is exactly a string the
pattern accepts, and nothing is checked beside it.  They are written for
every regular-expression dialect a validator or a constrained decoder
speaks: character classes, groups, alternation and counted repetition; no
lookaround, no backreference, no inline flag, no shorthand class (``\\d`` is
Unicode in some engines).  ``tests/wire/vectors/scalars.json`` holds the
final text of each pattern, for every implementation.

The check of a value reads them (:mod:`flint.model.check`).  Nothing is
compiled here.
"""

from __future__ import annotations

from flint.model.models import Scalar

_YEAR = "(000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})"
_INNER_YEAR = "(000[2-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-8][0-9]{3}|9[0-8][0-9]{2}|99[0-8][0-9]|999[0-8])"
"""The years 0002 to 9998, in which any offset keeps the instant in the
years 0001 to 9999."""
_MONTH_DAY = "((0[1-9]|1[0-2])-(0[1-9]|1[0-9]|2[0-8])|(0[13-9]|1[0-2])-(29|30)|(0[13578]|1[02])-31)"
_LEAP_YEAR = "([0-9]{2}(0[48]|[2468][048]|[13579][26])|(0[48]|[2468][048]|[13579][26])00)"
_DATE = f"({_YEAR}-{_MONTH_DAY}|{_LEAP_YEAR}-02-29)"
"""A real calendar date of the years 0001 to 9999: February has its 29th in
a leap year, a year divisible by 4 and not by 100 unless by 400."""
_INNER_DATE = f"({_INNER_YEAR}-{_MONTH_DAY}|{_LEAP_YEAR}-02-29)"
"""A real calendar date of the years 0002 to 9998.  The years 0001 and 9999
are not leap years, so a date of theirs is ``(0001|9999)-`` and a month and
day."""
_TIME = r"([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](\.[0-9]{1,6}0*)?"
"""No leap second; fractional digits past the sixth only zeros, so a value
is never rounded."""
_OFFSET = "(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])"

_DUR_TIME = "T([0-9]+H([0-9]+M([0-9]+S)?)?|[0-9]+M([0-9]+S)?|[0-9]+S)"
_DUR_DATE = f"([0-9]+D|[0-9]+M([0-9]+D)?|[0-9]+Y([0-9]+M([0-9]+D)?)?)({_DUR_TIME})?"

_PCT = "%[0-9A-Fa-f]{2}"
_UNRESERVED_SUB = "A-Za-z0-9._~!$&'()*+,;="
"""RFC 3986's ``unreserved`` and ``sub-delims`` but ``-``, which each class
below puts last."""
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
"""``[userinfo "@"] host [":" port]``.  A host is an IP literal or a
registered name; an IPv4 address is spelled as a registered name is, so it
needs no alternative of its own."""
_QUERY = f"([{_UNRESERVED_SUB}:@/?-]|{_PCT})*"

DATE_PATTERN = f"^{_DATE}$"
"""A ``Date``: ``YYYY-MM-DD``, a real calendar date, years 0001 to 9999."""

DATETIME_PATTERN = f"^({_INNER_DATE}T{_TIME}{_OFFSET}|(0001|9999)-{_MONTH_DAY}T{_TIME}(Z|[+-]00:00))$"
"""A ``DateTime``: an RFC 3339 ``date-time`` with ``T``, and ``Z`` or a
numeric offset; a value without one names no instant.  In the years 0001
and 9999 the offset is zero, so every value's instant is in the years 0001
to 9999 and it has a normalised form."""

DURATION_PATTERN = f"^P({_DUR_DATE}|{_DUR_TIME}|[0-9]+W)$"
"""A ``Duration``: RFC 3339 appendix A, ``P3D``, ``PT1H30M``, ``P2W``."""

URI_PATTERN = (
    f"^[A-Za-z][A-Za-z0-9+.-]*:(//{_AUTHORITY}{_SEGMENTS}|/({_SEGMENT_NZ}{_SEGMENTS})?|{_SEGMENT_NZ}{_SEGMENTS})?"
    rf"(\?{_QUERY})?(#{_QUERY})?$"
)
"""A ``URI``: RFC 3986's ``URI``, a scheme and its hierarchical part (an
authority and a path, an absolute, rootless or empty path), an optional
query and fragment; ASCII."""

UUID_PATTERN = "^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$"
"""A ``UUID``: ``8-4-4-4-12`` hexadecimal digits in either case."""

BYTES_PATTERN = "^([A-Za-z0-9_-]{4})*([A-Za-z0-9_-]{2}[AEIMQUYcgkosw048]|[A-Za-z0-9_-][AQgw])?$"
"""``Bytes``: base64url without padding (RFC 4648 section 5), in its one
spelling: the bits a last group leaves over are zero (section 3.5)."""

STRING_PATTERNS: dict[Scalar, str] = {
    Scalar.DATE: DATE_PATTERN,
    Scalar.DATETIME: DATETIME_PATTERN,
    Scalar.DURATION: DURATION_PATTERN,
    Scalar.URI: URI_PATTERN,
    Scalar.UUID: UUID_PATTERN,
    Scalar.BYTES: BYTES_PATTERN,
}
"""The patterns of the six string scalars, each its type's whole validity."""

PLAIN_DECIMAL_PATTERN = r"^-?[0-9]+(\.[0-9]+)?$"
"""A ``Decimal`` as a sender may write it, in a string: digits with an
optional point and digits, no exponent.
:func:`flint.model.normal_form.normalize_decimal` turns it into the
normalised form."""


def digits_pattern(precision: int, scale: int) -> str:
    """The pattern of ``Decimal(precision, scale)``: an optional ``-``, at most ``precision - scale`` digits before the point and
    at most ``scale`` after it; ``0`` before the point when the two are equal,
    and no point at all when the scale is 0."""
    if scale == 0:
        return f"^-?[0-9]{{1,{precision}}}$"
    whole = "0" if scale == precision else f"[0-9]{{1,{precision - scale}}}"
    return rf"^-?{whole}(\.[0-9]{{1,{scale}}})?$"
