"""JSON protocol verdict construction for the reference verifier.

A verdict is produced by the reference verifier and embedded in a protocol
document header. It is unsigned; authenticity is asserted by the caller. The
schema and safety-acceptance predicates live in :mod:`charter.document.verdict`;
this module builds verdict payloads conforming to that schema:

.. code-block:: json

    { "protocol": "sha256:...",
      "verifier": "charter-reference/0.1",
      "budget": 50000,
      "safe": { "shown": true, "by": ["transfer"] },
      "completes": { "verdict": "proved", "by": ["one enactment"] } }

Verdicts assume peer agents that each maintain an independent local record
(Specification section 9; ``docs/section-8-for-peers.md``): each role acts on
messages it has sent or received, and messages may arrive arbitrarily late.
This corresponds to LoST semantics, so both ``safe`` and ``completes`` derive
from a single call to :func:`charter.verifier.search.verdicts`.

* ``safe``: reports whether LoST verification established the absence of
  duplicate parameter production (method ``transfer``). If not proved safe,
  ``under_lost`` contains a one-sentence diagnostic. Failing to prove safety
  does not imply the protocol is unsafe.
* ``completes``: evaluated only for protocols proved safe. Reports whether
  every reachable state can still reach a state whose sent messages form a
  done record. ``proved`` names the decision method in ``by``
  (:class:`~charter.verifier.search.LivenessBy`). ``refuted`` also includes the
  initial ``seed`` and a counterexample ``run`` of ``send`` (transaction
  without ``protocol``) and ``receive`` (message name and keys) steps,
  replayed through :class:`charter.engine.Engine` with per-agent records before
  serialization. ``not established`` provides a diagnostic ``why`` string.

Because the LoST search only judges states after at least one message has been
sent, the initial record is checked here: if the search finds no liveness
failure, the protocol completes iff the initial record is already done or some
role has an enabled message; otherwise ``completes`` is ``refuted`` by
``first record`` with an empty run.

Runtime engines execute any protocol proved safe regardless of ``completes``.
"""

from __future__ import annotations

from typing import Any

from charter.document.types import Completes
from charter.document.verdict import NOT_ESTABLISHED, PROVED, REFUTED
from charter.engine import Engine
from charter.engine.types import Record, SentMessage
from charter.model.normal_form import normalize_value
from charter.model.protocol import Protocol
from charter.model.values import same_value
from charter.verifier.rounds import round_keys
from charter.verifier.runs import Move, Step, Witness
from charter.verifier.safety_text import safety_text
from charter.verifier.search import Life, Liveness, Reason, Safety, Verdict, verdicts
from charter.verifier.synthetic import synthetic_value

VERIFIER = "charter-reference/0.1"
"""Identifier written to the ``verifier`` field of generated verdicts."""

TRANSFER = "transfer"
"""Safety method identifier recorded when LoST verification finds no duplicate production."""

FIRST_RECORD = "first record"
"""Refutation method identifier recorded when the initial record is neither done nor able to send."""

NOT_SHOWN_SAFE = "The protocol is not shown safe. Completion is decided for a protocol that is shown safe."
WHY = {
    Reason.BUDGET: "A search did not finish within the budget.",
    Reason.ARGUED_NUMBER: "No failure was found up to a number of rounds that is argued and not proved.",
    Reason.NO_NUMBER: "The verifier has no number of rounds that decides completion for this protocol.",
    Reason.NOT_SAFE: NOT_SHOWN_SAFE,
}
"""Human-readable ``why`` message for each bounded-liveness :class:`Reason`."""


class RunNotReplayed(RuntimeError):
    """Raised when a liveness counterexample cannot be replayed by the engine.

    Prevents emitting a ``refuted`` verdict with an invalid trace.
    """


def verdict(protocol: Protocol, *, max_states: int) -> dict[str, Any]:
    """Compute the full reference-verifier verdict object for ``protocol``.

    Args:
        protocol: Protocol to verify.
        max_states: Per-search state or candidate-support budget.

    Returns:
        JSON-serializable verdict dictionary containing ``protocol``,
        ``verifier``, ``budget``, ``safe``, and ``completes``.

    Raises:
        charter.verifier.search.NoVerdict: If LoST verification encounters an
            unexpected refusal prior to any safety conflict.
        RunNotReplayed: If a liveness counterexample fails engine replay.
    """
    safety, liveness = verdicts(protocol, max_states=max_states)
    return {
        "protocol": protocol.content_hash,
        "verifier": VERIFIER,
        "budget": max_states,
        "safe": _safe(protocol, safety, max_states),
        "completes": _completes(protocol, safety, liveness),
    }


def completes(protocol: Protocol, *, max_states: int) -> Completes:
    """Compute only the ``completes`` member of the verdict for ``protocol``.

    Args:
        protocol: Protocol to verify.
        max_states: Per-search state or candidate-support budget.

    Returns:
        Serialized ``completes`` verdict payload.

    Raises:
        charter.verifier.search.NoVerdict: If LoST verification fails to reach a verdict.
        RunNotReplayed: If a liveness counterexample fails engine replay.
    """
    safety, liveness = verdicts(protocol, max_states=max_states)
    return _completes(protocol, safety, liveness)


def _safe(protocol: Protocol, safety: Safety, max_states: int) -> dict[str, Any]:
    """Build the ``safe`` verdict member from a LoST safety result."""
    if safety.verdict is Verdict.SAFE:
        return {"shown": True, "by": [TRANSFER]}
    return {"shown": False, "under_lost": safety_text(safety, round_keys(protocol), max_states=max_states)}


def _completes(protocol: Protocol, safety: Safety, liveness: Liveness) -> Completes:
    """Build the ``completes`` verdict member from LoST safety and liveness results."""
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
    """Construct the initial external-parameter seed using each parameter's first normalized synthetic value."""
    seed: dict[str, Any] = {}
    for parameter in protocol.parameters:
        if parameter.external:
            seed[parameter.name] = normalize_value(synthetic_value(parameter.type, parameter.name, 0), parameter.type)
    return seed


def _can_begin(protocol: Protocol) -> bool:
    """Return whether the initial record is already done or enables at least one role to send."""
    engine = Engine(protocol)
    first = engine.initial_record(_seed(protocol))
    if engine.done(first):
        return True
    for role in protocol.roles:
        if len(engine.enabled(first, role.name)) > 0:
            return True
    return False


def _run(protocol: Protocol, witness: Witness) -> list[dict[str, Any]]:
    """Replay ``witness.run`` through :class:`Engine` with per-agent records and serialize its steps.

    Verifies that every send is accepted by its sender, every receipt is
    accepted by its receiver, and the combined sent messages do not form a done
    record.

    Raises:
        RunNotReplayed: If the engine rejects any step or if the resulting
            aggregate record is done.
    """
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
    """Construct the engine transaction for a verifier send step.

    Includes taken keys, minted keys, and synthetic values for each produced
    non-key parameter indexed by the message's ordinal position among that
    parameter's producers.
    """
    rules = engine.rules
    message = rules.messages[step.message]
    out: dict[str, Any] = {key: step.keys[key] for key in message.minted}
    for produced in message.produced:
        producers = [name for name in rules.message_names if produced in rules.messages[name].produced]
        out[produced] = synthetic_value(rules.types[produced], produced, producers.index(step.message))
    return {"protocol": rules.hash, "message": step.message, "keys": {key: step.keys[key] for key in message.taken}, "out": out}


def _the_sent_message(engine: Engine, sent: list[SentMessage], step: Step) -> SentMessage:
    """Locate the previously sent message matching ``step``'s message name and normalized keys."""
    rules = engine.rules
    keys = {key: normalize_value(value, rules.types[key]) for key, value in step.keys.items()}
    for message in sent:
        if message["message"] == step.message and same_value(message["keys"], keys):
            return message
    raise RunNotReplayed(f"protocol '{rules.protocol.name}': the run receives {step.message} at {dict(step.keys)}, which was not sent")


def _accepted(message: SentMessage) -> Any:
    """Reconstruct the accepted-outcome dict corresponding to ``message`` for sequential ``Engine.apply`` replay."""
    return {"outcome": "accepted", "message": message["message"], "keys": message["keys"], "in": message["in"], "out": message["out"]}


__all__ = [
    "FIRST_RECORD", "TRANSFER", "VERIFIER", "RunNotReplayed", "completes", "verdict",
]
