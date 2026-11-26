"""The verdict: what the verifier says of one protocol, as a record.

Decided on 2026-11-25 (``docs/founding.md``, "The language").  A verdict is
made by the reference verifier and travels in the head of the protocol
document.  It is unsigned: that it is genuine is the caller's claim.

.. code-block:: json

    { "protocol": "sha256:...",
      "verifier": "flint-reference/0.1",
      "budget": 50000,
      "safe": { "shown": true, "by": ["transfer", "mutual visibility", "exposed pairs"] },
      "completes": { "verdict": "proved", "by": "transfer" } }

**safe.**  Whether some check shows the protocol safe on one line, and which
(:mod:`flint.verifier.line_safety`).  When none does: whether key integrity holds,
the pairs of producers that are not mutually visible, and what the search
under LoST found, in a sentence.  Not shown safe is not the same as unsafe.

**completes.**  Whether every line can still reach a done state.  The
borrowed verifier judges that under LoST's model, where each role receives
at its own time, and that does not carry to one line: ``RetryCross``
completes there and never on one line
(``docs/theory/forked_line_proofs.md``, section 2).  ``proved``, by
``transfer``, is said when the protocol is safe and completes under LoST and
one of that section's three conditions holds (hand proofs, not mechanically
checked):

* the protocol has no key below its entry keys, so only finitely many
  messages can be sent in a task;
* no role receives a message that carries a parameter one of its own
  messages forbids (``out`` or ``nil``);
* the same for ``nil`` alone, on a key shape the proofs cover: a chain of
  keys, or two sibling kinds, under one root.

Otherwise ``not established``.  ``refuted``, with a line from which done
cannot be reached, needs a walk of one line that is not built.  The engine
runs a protocol shown safe whatever ``completes`` says.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from flint.verifier.constraints.machine import Covered, coverage
from flint.model.identity import content_hash
from flint.verifier.line_safety import line_safety
from flint.model.models import Designation, Protocol
from flint.verifier.rounds import round_keys
from flint.verifier.search import Life, Liveness, Safety, Verdict, verdicts
from flint.verifier.verify import safety_text

VERIFIER = "flint-reference/0.1"
"""What a verdict made here names as its verifier."""

PROVED, REFUTED, NOT_ESTABLISHED = "proved", "refuted", "not established"
TRANSFER = "transfer"

_MEMBERS = {"protocol", "verifier", "budget", "safe", "completes"}


def forbidden_receipts(protocol: Protocol, *, nil_only: bool = False) -> list[tuple[str, str, str]]:
    """Each (message, parameter, received message) where the sender of the
    message receives another that carries a parameter the message forbids:
    adorned ``out`` or ``nil`` in it, or ``nil`` alone with *nil_only*.  A
    message carries what it adorns ``in`` or ``out``.  Sorted."""
    forbidden = (Designation.NIL,) if nil_only else (Designation.OUT, Designation.NIL)
    found = set()
    for m in protocol.messages:
        for a in m.parameters:
            if a.is_ not in forbidden:
                continue
            for n in protocol.messages:
                if n.receiver == m.sender and any(b.name == a.name and b.is_ is not Designation.NIL for b in n.parameters):
                    found.add((m.name, a.name, n.name))
    return sorted(found)


def completes(protocol: Protocol, safety: Safety, liveness: Liveness) -> dict[str, str]:
    """The ``completes`` member of a verdict (the module's doc), given the
    protocol's two verdicts under LoST."""
    if safety.verdict is Verdict.SAFE and liveness.verdict is Life.LIVE:
        carries = (
            not round_keys(protocol)
            or not forbidden_receipts(protocol)
            or (isinstance(coverage(protocol), Covered) and not forbidden_receipts(protocol, nil_only=True))
        )
        if carries:
            return {"verdict": PROVED, "by": TRANSFER}
    return {"verdict": NOT_ESTABLISHED}


def verdict(protocol: Protocol, *, max_states: int) -> dict[str, Any]:
    """The verdict of the reference verifier on *protocol*, each of its
    searches trying at most *max_states* (the module's doc).  Raises
    :class:`~flint.verifier.search.NoVerdict` when a search under LoST reaches none."""
    safety, liveness = verdicts(protocol, max_states=max_states)
    line = line_safety(protocol, safety, max_states=max_states)
    safe: dict[str, Any]
    if line.shown:
        safe = {"shown": True, "by": [check.value for check in line.shown_by]}
    else:
        safe = {
            "shown": False,
            "key_integrity": line.key_integrity,
            "exposed": [[e.first, e.second, e.parameter] for e in line.exposed],
            "under_lost": safety_text(safety, round_keys(protocol), max_states=max_states),
        }
    return {
        "protocol": content_hash(protocol),
        "verifier": VERIFIER,
        "budget": max_states,
        "safe": safe,
        "completes": completes(protocol, safety, liveness),
    }


def verdict_problem(record: Any) -> str | None:
    """What is wrong with the form of a verdict *record*, or ``None``.  The
    members ``safe`` may hold beside ``shown``, and ``by``, are a verifier's
    own; only what a loader reads is checked."""
    if not isinstance(record, Mapping):
        return f"a verdict is an object, not {record!r}"
    missing = sorted(_MEMBERS - set(record))
    if missing:
        return f"a verdict has '{missing[0]}'"
    extra = sorted(str(name) for name in set(record) - _MEMBERS)
    if extra:
        return f"a verdict has no '{extra[0]}'"
    if not isinstance(record["protocol"], str) or not isinstance(record["verifier"], str):
        return "a verdict names its protocol and its verifier, each a string"
    if isinstance(record["budget"], bool) or not isinstance(record["budget"], int):
        return "a verdict's budget is a whole number"
    safe, done = record["safe"], record["completes"]
    if not isinstance(safe, Mapping) or not isinstance(safe.get("shown"), bool):
        return "a verdict's 'safe' is an object whose 'shown' is true or false"
    if safe["shown"] and not (isinstance(safe.get("by"), list) and safe["by"] and all(isinstance(c, str) for c in safe["by"])):
        return "a verdict that shows a protocol safe names the checks that show it, in 'by'"
    if not isinstance(done, Mapping) or done.get("verdict") not in (PROVED, REFUTED, NOT_ESTABLISHED):
        return f"a verdict's 'completes' says '{PROVED}', '{REFUTED}' or '{NOT_ESTABLISHED}'"
    return None


def shows_safe(record: Mapping[str, Any], protocol_hash: str) -> bool:
    """Whether the verdict *record* is about the protocol of *protocol_hash*
    and shows it safe."""
    return record["protocol"] == protocol_hash and record["safe"]["shown"] is True


__all__ = [
    "NOT_ESTABLISHED", "PROVED", "REFUTED", "TRANSFER", "VERIFIER", "completes", "forbidden_receipts", "shows_safe",
    "verdict", "verdict_problem",
]
