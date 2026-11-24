"""The wire's refusals.

Every refusal is a :class:`WireError`, and a ``WireError`` is a
:class:`ValueError`.  The subclasses name what was refused, so a caller
that maps refusals to a status (the team engine, the HTTP surface) can
tell them apart without parsing the text.
"""

from __future__ import annotations

from collections.abc import Sequence


class WireError(ValueError):
    """A refusal by the protocol engine."""


class NotEnabled(WireError):
    """The message is not enabled at the key scope it was sent at."""


class InvalidValues(WireError):
    """The ``out`` values are not accepted by the message schema (spec 6.10)."""


class MissingKey(WireError):
    """An entry key of the protocol is absent from the key frame an
    enactment id is computed from: the id names every entry key, so a
    frame lacking one is refused rather than given the id of a smaller
    frame (issue 52)."""

    def __init__(self, protocol_name: str, missing: Sequence[str], given: Sequence[str]) -> None:
        super().__init__(
            f"enactment id of {protocol_name!r} needs {', '.join(missing)}; given: {', '.join(given) or 'none'}"
        )
        self.protocol_name = protocol_name
        self.missing = tuple(missing)
        self.given = tuple(given)


__all__ = [
    "InvalidValues",
    "MissingKey",
    "NotEnabled",
    "WireError",
]
