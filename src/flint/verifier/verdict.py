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
      "safe": { "shown": true, "by": ["transfer"] },
      "completes": { "verdict": "proved", "by": ["one enactment"] } }

The verdict is for agents that each keep a record (the specification's
section 9; ``docs/section-8-for-peers.md``): each role decides with the
messages that it sent or received, and a message can arrive late.  That is
LoST, and the two members come from one series of searches with the
histories of LoST (:func:`flint.verifier.search.verdicts`).

**safe.**  Whether the search shows that no second production is reached.
One check, ``transfer``.  When it does not: what the search found, in a
sentence, under ``under_lost``.  Not shown safe is not the same as unsafe.

**completes.**  For a protocol that is shown safe: whether, from each state
that the agents reach, a state is reached in which the sent messages make a
done record.  ``proved`` names in ``by`` the way that decided
(:class:`~flint.verifier.search.LivenessBy`).  ``refuted`` has ``by`` too,
the ``seed`` of the first records, and a ``run`` to a state from which no
done state is reached: a list of steps, each a ``send`` (a transaction
without its member ``protocol``) or a ``receive`` (the message and its
keys).  The run is made with an engine before it is written: each agent has
its own record.  ``not established`` has ``why``, a sentence.

The search judges the states in which a message was sent.  The first
records, before any message, are judged here: when the search finds no
failure, the protocol completes if the first record is done or some role
can send a message from it; when neither is so, the verdict is ``refuted``
by ``first record``, with an empty run.

The engine runs a protocol shown safe whatever ``completes`` says.
"""

from __future__ import annotations

from typing import Any

from flint.document.types import Completes
from flint.document.verdict import NOT_ESTABLISHED, PROVED, REFUTED
from flint.engine import Engine
from flint.engine.types import Record, SentMessage
from flint.model.normal_form import normalize_value
from flint.model.protocol import Protocol
from flint.model.values import same_value
from flint.verifier.rounds import round_keys
from flint.verifier.runs import Move, Step, Witness
from flint.verifier.safety_text import safety_text
from flint.verifier.search import Life, Liveness, Reason, Safety, Verdict, verdicts
from flint.verifier.synthetic import synthetic_value

VERIFIER = "flint-reference/0.1"
"""What a verdict made here names as its verifier."""

TRANSFER = "transfer"
"""The one check that shows a protocol safe: the search with the histories
of LoST found no second production."""

FIRST_RECORD = "first record"
"""What ``refuted`` names in ``by`` when nothing can be sent from the first
record and it is not done."""

NOT_SHOWN_SAFE = "The protocol is not shown safe. Completion is decided for a protocol that is shown safe."
WHY = {
    Reason.BUDGET: "A search did not finish within the budget.",
    Reason.ARGUED_NUMBER: "No failure was found up to a number of rounds that is argued and not proved.",
    Reason.NO_NUMBER: "The verifier has no number of rounds that decides completion for this protocol.",
    Reason.NOT_SAFE: NOT_SHOWN_SAFE,
}
"""The sentence of ``not established`` for each reason that the search gives."""


class RunNotReplayed(RuntimeError):
    """A run that the search gave for ``refuted`` is not a run of the
    engine.  The verifier writes no verdict with such a run."""


def verdict(protocol: Protocol, *, max_states: int) -> dict[str, Any]:
    """The verdict of the reference verifier on *protocol*, each of its
    searches trying at most *max_states* (the module's doc).  Raises
    :class:`~flint.verifier.search.NoVerdict` when a search under LoST reaches none."""
    safety, liveness = verdicts(protocol, max_states=max_states)
    return {
        "protocol": protocol.content_hash,
        "verifier": VERIFIER,
        "budget": max_states,
        "safe": _safe(protocol, safety, max_states),
        "completes": _completes(protocol, safety, liveness),
    }


def completes(protocol: Protocol, *, max_states: int) -> Completes:
    """The ``completes`` member of the verdict on *protocol*."""
    safety, liveness = verdicts(protocol, max_states=max_states)
    return _completes(protocol, safety, liveness)


def _safe(protocol: Protocol, safety: Safety, max_states: int) -> dict[str, Any]:
    """The member ``safe``: shown by ``transfer``, or not shown, with what
    the search found."""
    if safety.verdict is Verdict.SAFE:
        return {"shown": True, "by": [TRANSFER]}
    return {"shown": False, "under_lost": safety_text(safety, round_keys(protocol), max_states=max_states)}


def _completes(protocol: Protocol, safety: Safety, liveness: Liveness) -> Completes:
    """The member ``completes``, from the two verdicts of the search."""
    if safety.verdict is not Verdict.SAFE:
        return {"verdict": NOT_ESTABLISHED, "why": NOT_SHOWN_SAFE}
    match liveness.verdict:
        case Life.LIVE:
            if _can_begin(protocol):
                return {"verdict": PROVED, "by": [liveness.by.value]}
            return {"verdict": REFUTED, "by": [FIRST_RECORD], "seed": _seed(protocol), "run": []}
        case Life.NOT_LIVE:
            if liveness.witness is None:
                raise RunNotReplayed(f"protocol '{protocol.name}': the search says not live and gives no run")
            return {"verdict": REFUTED, "by": [liveness.by.value], "seed": _seed(protocol), "run": _run(protocol, liveness.witness)}
        case _:
            if liveness.reason is None:
                raise ValueError(f"protocol '{protocol.name}': a bounded verdict with no reason")
            return {"verdict": NOT_ESTABLISHED, "why": WHY[liveness.reason]}


def _seed(protocol: Protocol) -> dict[str, Any]:
    """The seed of the first records of a run: the first value that the
    search makes for each external parameter, in its normal form."""
    seed: dict[str, Any] = {}
    for parameter in protocol.parameters:
        if parameter.external:
            seed[parameter.name] = normalize_value(synthetic_value(parameter.type, parameter.name, 0), parameter.type)
    return seed


def _can_begin(protocol: Protocol) -> bool:
    """Whether the first record is done, or some role can send a message
    from it.  The search judges no state before the first message."""
    engine = Engine(protocol)
    first = engine.initial_record(_seed(protocol))
    if engine.done(first):
        return True
    for role in protocol.roles:
        if len(engine.enabled(first, role.name)) > 0:
            return True
    return False


def _run(protocol: Protocol, witness: Witness) -> list[dict[str, Any]]:
    """The run of *witness* as steps of agents that each keep a record,
    made with an engine: each send is accepted for the record of its
    sender, each receipt for the record of its receiver, and at the end the
    sent messages do not make a done record.  A run that an engine does not
    accept is an error (:class:`RunNotReplayed`)."""
    engine = Engine(protocol)
    first = engine.initial_record(_seed(protocol))
    records: dict[str, Record] = {role.name: first for role in protocol.roles}
    sent: list[SentMessage] = []
    steps: list[dict[str, Any]] = []
    for step in witness.run:
        message = engine.rules.messages[step.message]
        match step.move:
            case Move.SEND:
                transaction = _transaction(engine, step)
                outcome = engine.decide(records[message.sender], transaction)
                if outcome["outcome"] != "accepted":
                    raise RunNotReplayed(f"protocol '{protocol.name}': the engine answers {outcome} for the send of {step.message} at {dict(step.keys)}")
                records[message.sender] = engine.apply(records[message.sender], outcome)
                sent.append(engine.sent_message(outcome))
                steps.append({"move": "send", "message": step.message, "keys": transaction["keys"], "out": transaction["out"]})
            case Move.RECEIVE:
                arrived = _the_sent_message(engine, sent, step)
                outcome = engine.receive(records[message.receiver], arrived)
                if outcome["outcome"] != "accepted":
                    raise RunNotReplayed(f"protocol '{protocol.name}': the engine answers {outcome} for the receipt of {step.message} at {dict(step.keys)}")
                records[message.receiver] = engine.apply(records[message.receiver], outcome)
                steps.append({"move": "receive", "message": step.message, "keys": arrived["keys"]})
    whole: Record = first
    for message in sent:
        whole = engine.apply(whole, _accepted(message))
    if engine.done(whole):
        raise RunNotReplayed(f"protocol '{protocol.name}': the run of the search ends in a done state")
    return steps


def _transaction(engine: Engine, step: Step) -> dict[str, Any]:
    """The transaction of a send of the search: the keys that the message
    reads, the keys that it mints, and for each non-key that it produces
    the value that the search gives it, which is the value of the place of
    the message among the producers of the parameter."""
    rules = engine.rules
    message = rules.messages[step.message]
    out: dict[str, Any] = {key: step.keys[key] for key in message.minted}
    for produced in message.produced:
        producers = [name for name in rules.message_names if produced in rules.messages[name].produced]
        out[produced] = synthetic_value(rules.types[produced], produced, producers.index(step.message))
    return {"protocol": rules.hash, "message": step.message, "keys": {key: step.keys[key] for key in message.taken}, "out": out}


def _the_sent_message(engine: Engine, sent: list[SentMessage], step: Step) -> SentMessage:
    """The sent message that *step* receives: the one of that message with
    those keys."""
    rules = engine.rules
    keys = {key: normalize_value(value, rules.types[key]) for key, value in step.keys.items()}
    for message in sent:
        if message["message"] == step.message and same_value(message["keys"], keys):
            return message
    raise RunNotReplayed(f"protocol '{rules.protocol.name}': the run receives {step.message} at {dict(step.keys)}, which was not sent")


def _accepted(message: SentMessage) -> Any:
    """The accepted outcome that a sent message was made from.  The next
    record of it is the record with the message: a record that has each
    sent message of a run is made with the engine, one message after the
    other."""
    return {"outcome": "accepted", "message": message["message"], "keys": message["keys"], "in": message["in"], "out": message["out"]}


__all__ = [
    "FIRST_RECORD", "TRANSFER", "VERIFIER", "RunNotReplayed", "completes", "verdict",
]
