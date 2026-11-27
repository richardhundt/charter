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

PROVED = "proved"
REFUTED = "refuted"
NOT_ESTABLISHED = "not established"
"""The three words that the member ``verdict`` of ``completes`` can hold."""

MEMBERS = frozenset({"protocol", "verifier", "budget", "safe", "completes"})
"""The members of a verdict: exactly these."""


def verdict_problem(verdict: Any) -> str | None:
    """What is wrong with the form of *verdict*, or ``None``.  The members
    ``safe`` may hold beside ``shown``, and ``by``, are a verifier's own;
    only what a loader reads is checked."""
    if not isinstance(verdict, Mapping):
        return f"a verdict is an object, not {verdict!r}"
    missing = sorted(MEMBERS - set(verdict))
    if missing:
        return f"a verdict: '{missing[0]}' is missing"
    extra = sorted(str(name) for name in set(verdict) - MEMBERS)
    if extra:
        return f"a verdict: '{extra[0]}' is not one of its members"
    if not isinstance(verdict["protocol"], str) or not isinstance(verdict["verifier"], str):
        return "a verdict names its protocol and its verifier, each a string"
    if isinstance(verdict["budget"], bool) or not isinstance(verdict["budget"], int):
        return "a verdict's budget is a whole number"
    safe, done = verdict["safe"], verdict["completes"]
    if not isinstance(safe, Mapping) or not isinstance(safe.get("shown"), bool):
        return "a verdict's 'safe' is an object whose 'shown' is true or false"
    if safe["shown"] and not (isinstance(safe.get("by"), list) and safe["by"] and all(isinstance(c, str) for c in safe["by"])):
        return "a verdict that shows a protocol safe names the checks that show it, in 'by'"
    if not isinstance(done, Mapping) or done.get("verdict") not in (PROVED, REFUTED, NOT_ESTABLISHED):
        return f"a verdict's 'completes' says '{PROVED}', '{REFUTED}' or '{NOT_ESTABLISHED}'"
    return None


def shows_safe(verdict: Mapping[str, Any], protocol_hash: str) -> bool:
    """Whether *verdict* is about the protocol of *protocol_hash* and shows
    it safe."""
    return verdict["protocol"] == protocol_hash and verdict["safe"]["shown"] is True


__all__ = ["MEMBERS", "NOT_ESTABLISHED", "PROVED", "REFUTED", "shows_safe", "verdict_problem"]
