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
      "completes": { "verdict": "proved", "by": ["one round"] } }

**safe.**  Whether some check shows the protocol safe on one line, and which
(:mod:`flint.verifier.line_safety`).  When none does: the pairs of producers that are not mutually visible,
and what the search under LoST found, in a sentence.  Not shown safe is not the same as unsafe.

**completes.**  Whether each reached record can still reach a done record
(the specification's section 8.3), decided on one record by
:mod:`flint.verifier.completion` for two shapes of protocol.  ``proved``
names the way that decided in ``by``.  ``refuted`` has ``by`` too, and a
run to a record from which no done record is reached: ``seed``, and ``run``,
a list of transactions without their member ``protocol``.  ``not
established`` has ``why``, a sentence.  The verdict under LoST on liveness
is not used: it does not carry to one record (``RetryCross`` completes there
and never on one record; ``docs/theory/forked_line_proofs.md``, section 2).
The engine runs a protocol shown safe whatever ``completes`` says.

:func:`forbidden_receipts` is what is left of the three conditions under
which the verdict under LoST was carried over until 2026-11-30.  No verdict
uses it.  ``experiments/section8_completion.py``, the proof reader's, calls
it.
"""

from __future__ import annotations

from typing import Any

from flint.document.types import Completes
from flint.document.verdict import NOT_ESTABLISHED, PROVED, REFUTED
from flint.verifier.completion import Completion, completion
from flint.verifier.line_safety import line_safety
from flint.model.models import Adornment
from flint.model.protocol import Protocol
from flint.verifier.rounds import round_keys
from flint.verifier.search import verdicts
from flint.verifier.verify import safety_text

VERIFIER = "flint-reference/0.1"
"""What a verdict made here names as its verifier."""


def forbidden_receipts(protocol: Protocol, *, nil_only: bool = False) -> list[tuple[str, str, str]]:
    """Each (message, parameter, received message) where the sender of the
    message receives another that carries a parameter the message forbids:
    adorned ``out`` or ``nil`` in it, or ``nil`` alone with *nil_only*.  A
    message carries what it adorns ``in`` or ``out``.  Sorted."""
    forbidden = (Adornment.NIL,) if nil_only else (Adornment.OUT, Adornment.NIL)
    found = set()
    for m in protocol.messages:
        for a in m.parameters:
            if a.adornment not in forbidden:
                continue
            for n in protocol.messages:
                if n.receiver == m.sender and any(b.name == a.name and b.adornment is not Adornment.NIL for b in n.parameters):
                    found.add((m.name, a.name, n.name))
    return sorted(found)


def completes(protocol: Protocol, *, max_states: int) -> Completes:
    """The ``completes`` member of a verdict (the module's doc), holding at
    most *max_states* sets."""
    return _as_member(completion(protocol, max_states=max_states))


def _as_member(found: Completion) -> Completes:
    """*found* in the form of the member ``completes``."""
    match found:
        case Completion(verdict=word, by=by) if word == PROVED and by is not None:
            return {"verdict": PROVED, "by": [by.value]}
        case Completion(verdict=word, by=by, run=run) if word == REFUTED and by is not None and run is not None:
            sent = [{"message": s.message, "keys": s.keys, "out": s.out} for s in run.sent]
            return {"verdict": REFUTED, "by": [by.value], "seed": run.seed, "run": sent}
        case Completion(verdict=word, why=why) if word == NOT_ESTABLISHED and why is not None:
            return {"verdict": NOT_ESTABLISHED, "why": why}
        case other:
            raise ValueError(f"{other!r} is not a decision of completion")


def verdict(protocol: Protocol, *, max_states: int) -> dict[str, Any]:
    """The verdict of the reference verifier on *protocol*, each of its
    searches trying at most *max_states* (the module's doc).  Raises
    :class:`~flint.verifier.search.NoVerdict` when a search under LoST reaches none."""
    safety, _ = verdicts(protocol, max_states=max_states)
    line = line_safety(protocol, safety, max_states=max_states)
    safe: dict[str, Any]
    if line.shown:
        safe = {"shown": True, "by": [check.value for check in line.shown_by]}
    else:
        safe = {
            "shown": False,
            "exposed": [[e.first, e.second, e.parameter] for e in line.exposed],
            "under_lost": safety_text(safety, round_keys(protocol), max_states=max_states),
        }
    return {
        "protocol": protocol.content_hash,
        "verifier": VERIFIER,
        "budget": max_states,
        "safe": safe,
        "completes": completes(protocol, max_states=max_states),
    }


__all__ = [
    "VERIFIER", "completes", "forbidden_receipts", "verdict",
]
