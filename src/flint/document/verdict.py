"""The form of a verdict, as the head of a protocol document holds one, and
whether a verdict shows a protocol safe.

A verdict is what a verifier says of one protocol, as a JSON object::

    { "protocol": "sha256:...",
      "verifier": "flint-reference/0.1",
      "budget": 50000,
      "safe": { "shown": true, "by": ["transfer", "mutual visibility", "exposed pairs"] },
      "completes": { "verdict": "proved", "by": ["transfer"] } }

This module says what a loader reads of it: the five members, the type of
each, the three words of ``completes``, and the checks that a positive
answer names in ``by``.  That is the specification's
section 8.1, and each of its rules, ``VER-1`` to ``VER-5``, has one check
here (:func:`check_verdict`).  What a verifier puts in ``safe`` and in
``completes`` beside these members is the verifier's own and is not read
here.  How a
verdict is made is the verifier's (:mod:`flint.verifier.verdict`), which
writes verdicts in this form.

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
from flint.model.models import RuleBroken
from flint.model.names import first_name
from flint.model.values import double_of, kind_of

PROVED = "proved"
REFUTED = "refuted"
NOT_ESTABLISHED = "not established"
"""The three words that the member ``verdict`` of ``completes`` can hold."""

MEMBERS = frozenset({"protocol", "verifier", "budget", "safe", "completes"})
"""The members of a verdict: exactly these."""


def check_verdict(verdict: object) -> None:
    """Refuse *verdict* (:class:`~flint.model.models.RuleBroken`) unless it
    has the form of a verdict: the rules ``VER-1`` to ``VER-5``, in that
    order.  The members ``safe`` may hold beside ``shown``, and ``by``, are
    a verifier's own; only what a loader reads is checked."""
    members = _check_ver_1(verdict)
    _check_ver_2(members)
    _check_ver_3(members)
    _check_ver_4(members)
    _check_ver_5(members)


def _check_ver_1(verdict: object) -> Mapping[str, Any]:
    """A verdict is an object with exactly its five members."""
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
    """The protocol and the verifier are strings."""
    match verdict["protocol"], verdict["verifier"]:
        case str(), str():
            return
        case _:
            raise RuleBroken("VER-2", "a verdict names its protocol and its verifier, each a string")


def _check_ver_3(verdict: Mapping[str, Any]) -> None:
    """The budget is a whole number, 0 or more.  A number is a double,
    however it is written: 3000, 3000.0 and 3e3 are one whole number."""
    budget = double_of(verdict["budget"])
    if budget is None or not budget.is_integer() or budget < 0:
        raise RuleBroken("VER-3", "a verdict's budget is a whole number, 0 or more")


def _check_ver_4(verdict: Mapping[str, Any]) -> None:
    """``safe`` says whether safety is shown, and by which checks when it
    is."""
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
    """``completes`` says one of the three words, and by which checks when
    the word is ``proved``."""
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
    """Whether *verdict* is about the protocol of *protocol_hash* and shows
    it safe."""
    return verdict["protocol"] == protocol_hash and verdict["safe"]["shown"] is True


__all__ = ["MEMBERS", "NOT_ESTABLISHED", "PROVED", "REFUTED", "check_verdict", "shows_safe"]
