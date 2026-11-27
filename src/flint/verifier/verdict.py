"""The verdict: what the verifier says of one protocol, as a JSON object.

A verdict is made by the reference verifier and travels in the head of the
protocol document.  It is unsigned: that it is genuine is the caller's claim.
The form of a verdict, and whether one shows a protocol safe, are the
document's (:mod:`flint.document.verdict`); this module makes verdicts in
that form.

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

from typing import Any

from flint.document.verdict import NOT_ESTABLISHED, PROVED
from flint.verifier.constraints.machine import Covered, coverage
from flint.model.identity import content_hash
from flint.verifier.line_safety import line_safety
from flint.model.models import Designation, Protocol
from flint.verifier.rounds import round_keys
from flint.verifier.search import Life, Liveness, Safety, Verdict, verdicts
from flint.verifier.verify import safety_text

VERIFIER = "flint-reference/0.1"
"""What a verdict made here names as its verifier."""

TRANSFER = "transfer"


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


__all__ = [
    "TRANSFER", "VERIFIER", "completes", "forbidden_receipts", "verdict",
]
