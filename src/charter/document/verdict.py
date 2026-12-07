"""Verdict schema validation (spec section 8.1, ``VER-1`` through ``VER-5``).

A verdict records a verifier's findings for a single protocol as a JSON object::

    { "protocol": "sha256:...",
      "verifier": "charter-reference/0.1",
      "budget": 50000,
      "safe": { "shown": true, "by": ["transfer", "mutual visibility", "exposed pairs"] },
      "completes": { "verdict": "proved", "by": ["transfer"] } }

:func:`check_verdict` enforces the five loader-visible rules (``VER-1`` to
``VER-5``): required top-level keys, field types, completion verdict literals,
and non-empty ``by`` check lists for positive claims. Extra verifier-specific
members inside ``safe`` and ``completes`` are ignored. Verdict construction
lives in :mod:`charter.verifier.verdict`; keeping schema validation here allows
:mod:`charter.document` and conformant loaders to remain decoupled from the
verifier.

Verdicts are unsigned; authenticity is established outside this module.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from charter.document.types import Verdict
from charter.model.models import RuleBroken
from charter.model.names import first_name
from charter.model.values import double_of, kind_of

PROVED = "proved"
REFUTED = "refuted"
NOT_ESTABLISHED = "not established"
"""Valid values for ``completes["verdict"]``."""

MEMBERS = frozenset({"protocol", "verifier", "budget", "safe", "completes"})
"""Exact set of required top-level keys in a verdict object."""


def check_verdict(verdict: object) -> None:
    """Validate ``verdict`` against ``VER-1`` through ``VER-5`` in order.

    Only loader-visible fields are checked; extra verifier-specific keys inside
    ``safe`` and ``completes`` are permitted.

    Args:
        verdict: Candidate JSON object representing a verifier verdict.

    Raises:
        RuleBroken: With the first violated rule among ``VER-1``..``VER-5``.
    """
    members = _check_ver_1(verdict)
    _check_ver_2(members)
    _check_ver_3(members)
    _check_ver_4(members)
    _check_ver_5(members)


def _check_ver_1(verdict: object) -> Mapping[str, Any]:
    """``VER-1``: Verdict must be a JSON object with exactly :data:`MEMBERS`."""
    if not isinstance(verdict, Mapping):
        raise RuleBroken("VER-1", f"a verdict is an object, not {kind_of(verdict)}")
    missing = first_name(name for name in MEMBERS if name not in verdict)
    if missing is not None:
        raise RuleBroken("VER-1", f"a verdict: '{missing}' is missing")
    extra = first_name(str(name) for name in verdict if name not in MEMBERS)
    if extra is not None:
        raise RuleBroken("VER-1", f"a verdict: '{extra}' is not one of its members")
    return verdict


def _check_ver_2(verdict: Mapping[str, Any]) -> None:
    """``VER-2``: ``protocol`` and ``verifier`` must both be strings."""
    match verdict["protocol"], verdict["verifier"]:
        case str(), str():
            return
        case _:
            raise RuleBroken("VER-2", "a verdict names its protocol and its verifier, each a string")


def _check_ver_3(verdict: Mapping[str, Any]) -> None:
    """``VER-3``: ``budget`` must be a non-negative integer value (any JSON
    number representation whose IEEE-754 double value is integral, e.g. ``3000``,
    ``3000.0``, or ``3e3``)."""
    budget = double_of(verdict["budget"])
    if budget is None or not budget.is_integer() or budget < 0:
        raise RuleBroken("VER-3", "a verdict's budget is a whole number, 0 or more")


def _check_ver_4(verdict: Mapping[str, Any]) -> None:
    """``VER-4``: ``safe`` must be an object with boolean ``shown``, plus a
    non-empty string list ``by`` when ``shown`` is ``True``."""
    match verdict["safe"]:
        case {"shown": True, "by": list() as checks} if len(checks) > 0 and _all_strings(checks):
            return
        case {"shown": True}:
            raise RuleBroken("VER-4", "a verdict that shows a protocol safe names the checks that show it, in 'by'")
        case {"shown": False}:
            return
        case _:
            raise RuleBroken("VER-4", "a verdict's 'safe' is an object whose 'shown' is true or false")


def _check_ver_5(verdict: Mapping[str, Any]) -> None:
    """``VER-5``: ``completes`` must have ``verdict`` in ``(PROVED, REFUTED,
    NOT_ESTABLISHED)``, plus a non-empty string list ``by`` when ``PROVED``."""
    match verdict["completes"]:
        case {"verdict": str() as word, "by": list() as checks} if word == PROVED and len(checks) > 0 and _all_strings(checks):
            return
        case {"verdict": str() as word} if word == PROVED:
            raise RuleBroken("VER-5", "a verdict that says a protocol completes names the checks that prove it, in 'by'")
        case {"verdict": str() as word} if word in (REFUTED, NOT_ESTABLISHED):
            return
        case _:
            raise RuleBroken("VER-5", f"a verdict's 'completes' says '{PROVED}', '{REFUTED}' or '{NOT_ESTABLISHED}'")


def _all_strings(values: list[Any]) -> bool:
    for value in values:
        if not isinstance(value, str):
            return False
    return True


def shows_safe(verdict: Verdict, protocol_hash: str) -> bool:
    """Return ``True`` if ``verdict`` targets ``protocol_hash`` and attests
    ``safe.shown is True``."""
    return verdict["protocol"] == protocol_hash and verdict["safe"]["shown"] is True


__all__ = ["MEMBERS", "NOT_ESTABLISHED", "PROVED", "REFUTED", "check_verdict", "shows_safe"]
