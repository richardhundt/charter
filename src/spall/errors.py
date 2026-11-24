"""The wire's refusals.

Every refusal is a :class:`WireError`, and a ``WireError`` is a
:class:`ValueError`.  The subclasses name what was refused, so a caller
that maps refusals to a status (the team engine, the HTTP surface) can
tell them apart without parsing the text.
"""

from __future__ import annotations


class WireError(ValueError):
    """A refusal by the protocol engine."""


class NotEnabled(WireError):
    """The message is not enabled at the key scope it was sent at."""


class InvalidValues(WireError):
    """The ``out`` values are not accepted by the message schema (spec 6.10)."""


__all__ = [
    "InvalidValues",
    "NotEnabled",
    "WireError",
]
