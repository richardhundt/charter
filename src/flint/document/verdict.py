"""The form of a verdict, as the head of a protocol document holds one, and
whether a verdict shows a protocol safe.

A verdict is what a verifier says of one protocol, as a JSON object::

    { "protocol": "sha256:...",
      "verifier": "flint-reference/0.1",
      "budget": 50000,
      "safe": { "shown": true, "by": ["transfer", "mutual visibility", "exposed pairs"] },
      "completes": { "verdict": "proved", "by": "transfer" } }

This module says what a loader reads of it: the five members, the type of
each, and the three words of ``completes``.  What a verifier puts in
``safe`` beside ``shown`` and ``by`` is the verifier's own and is not read
here.  How a verdict is made is the verifier's
(:mod:`flint.verifier.verdict`), which writes verdicts in this form.

The form lives with the document because a verdict travels in the head of
one, and the loader, which must read it, is a conformance class.  This
module imports nothing of the verifier, and neither does the rest of
:mod:`flint.document`.

A verdict is unsigned: that it is genuine is the caller's claim.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from flint.document.types import Verdict
from flint.model.values import double_of, kind_of

PROVED = "proved"
REFUTED = "refuted"
NOT_ESTABLISHED = "not established"
"""The three words that the member ``verdict`` of ``completes`` can hold."""

MEMBERS = frozenset({"protocol", "verifier", "budget", "safe", "completes"})
"""The members of a verdict: exactly these."""


def verdict_problem(verdict: object) -> str | None:
    """What is wrong with the form of *verdict*, or ``None``.  The members
    ``safe`` may hold beside ``shown``, and ``by``, are a verifier's own;
    only what a loader reads is checked."""
    if not isinstance(verdict, Mapping):
        return f"a verdict is an object, not {kind_of(verdict)}"
    missing = sorted(MEMBERS - set(verdict))
    if missing:
        return f"a verdict: '{missing[0]}' is missing"
    extra = sorted(str(name) for name in set(verdict) - MEMBERS)
    if extra:
        return f"a verdict: '{extra[0]}' is not one of its members"
    match verdict["protocol"], verdict["verifier"]:
        case str(), str():
            pass
        case _:
            return "a verdict names its protocol and its verifier, each a string"
    # A number is a double, however it is written: 3000, 3000.0 and 3e3 are
    # one whole number.
    budget = double_of(verdict["budget"])
    if budget is None or not budget.is_integer():
        return "a verdict's budget is a whole number"
    match verdict["safe"]:
        case {"shown": True, "by": list() as checks} if len(checks) > 0 and _all_strings(checks):
            pass
        case {"shown": True}:
            return "a verdict that shows a protocol safe names the checks that show it, in 'by'"
        case {"shown": False}:
            pass
        case _:
            return "a verdict's 'safe' is an object whose 'shown' is true or false"
    match verdict["completes"]:
        case {"verdict": str() as word} if word in (PROVED, REFUTED, NOT_ESTABLISHED):
            pass
        case _:
            return f"a verdict's 'completes' says '{PROVED}', '{REFUTED}' or '{NOT_ESTABLISHED}'"
    return None


def _all_strings(values: list[Any]) -> bool:
    for value in values:
        if not isinstance(value, str):
            return False
    return True


def shows_safe(verdict: Verdict, protocol_hash: str) -> bool:
    """Whether *verdict* is about the protocol of *protocol_hash* and shows
    it safe."""
    return verdict["protocol"] == protocol_hash and verdict["safe"]["shown"] is True


__all__ = ["MEMBERS", "NOT_ESTABLISHED", "PROVED", "REFUTED", "shows_safe", "verdict_problem"]
