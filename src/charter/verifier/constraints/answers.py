"""Round-to-task export analysis, round retirement, and shared completion-query caching.

Implements the reductions proved in ``docs/theory/verifying_by_constraints_proofs.md``
(record 0021): "The interface between a round and the rest of the task",
"Retiring a round at a reachable cut", "Incomplete rounds and one common
continuation", "The retirement test and the outer equivalence", and "Sharing
an anchored answer". Used by :mod:`.histories` on a safe, covered single-round-key
protocol machine.

Guard facts:
    For every non-impossible, non-minting task message, each parameter it
    carries (``in``, ``out``, or ``nil``) outside initial knowledge paired with
    its sender defines a *guard fact*. A fact becomes true at a cut once that
    role observes the parameter (via any send or receipt, in any round); because
    home integrity fixes the parameter's value, observation alone suffices. A
    fact is *missing* if it is currently false and some still-viable task message
    reads it (not yet sent, not permanently disabled by a forbidden observation,
    and not excluded by a rival mint).

Retirement test:
    Over-approximates the missing facts a begun round can still export to the
    task. Only receipts of task-level ``in`` parameters can first teach a new
    fact (a round binds no task-level parameter, and the sender already knows
    it). Every unreceived slot of the round contributes unless it is unsent and
    is a start slot (the round already started), impossible, permanently
    disabled, or excluded.

Round-local completion:
    A round is locally complete iff no required parameter carried exclusively by
    messages with the round key remains unbound in its enactment
    (:func:`~charter.verifier.history.unbound_parameters`), evaluated from the
    task slots and that round alone.

Round retirement:
    A begun round with nothing in flight is *retirable* once it is locally
    complete and can teach no missing fact. Past observations remain recorded,
    and future moves in that round are not explored.

Shared anchored completion answers (:meth:`Answers.good`):
    For a fully received base state, each begun round profile receives a quota:
    ``0`` if locally complete and unable to teach any missing fact, else
    ``max(1, d)`` where ``d`` is the number of missing facts it can still teach.
    Up to the quota copies of each profile remain active; excess copies are
    frozen (and if the quota is nonzero, shadow the first copy as a template).
    The cache key consists of the base's task slots, the true guard facts, the
    begun-round count, and the kept-copy multiplicity per profile. Bases with
    identical keys share the same completion verdict ("Sharing an anchored
    answer"), computed once via :meth:`.sets.Sets.completes`.
"""

from __future__ import annotations

from typing import Any

from charter.verifier.history import unbound_parameters
from charter.verifier.synthetic import synthetic_value
from charter.verifier.constraints.machine import Machine, indices
from charter.verifier.constraints.sets import Groups, Sets, histories


class Answers:
    """Guard-fact tracker, round-retirement oracle, and memoized completion cache.

    Attributes:
        machine: Single-round-key constraint machine for one round limit.
        sets: Sent-set engine used to answer anchored completion queries.
        guards: ``(slot_index, fact_mask)`` pairs for viable task-level messages.
        observations: Per-fact event bitmask of observations establishing that fact.
        exports: Per-slot fact bitmask exported when that slot is received.
        local: Parameter names whose carrying messages all include the round key.
        enactment: Synthetic total key binding for round 0.
        completed: Memoized round-local completion flag per round slot profile.
        answers: Memoized completion verdicts keyed by anchored equivalence class.
    """

    machine: Machine
    sets: Sets
    guards: list[tuple[int, int]]
    """``(slot_index, fact_mask)`` pairs for non-minting, non-impossible task slots."""
    observations: list[int]
    """Per-fact bitmask of events establishing the fact."""
    exports: list[int]
    """Per-slot bitmask of facts established upon receiving that slot."""
    local: frozenset[str]
    """Parameters carried exclusively by messages that also carry the round key."""
    enactment: dict[str, Any]
    """Synthetic key binding for round 0 used to check local completion."""
    completed: dict[int, bool]
    """Cached local-completion result per round slot profile."""
    answers: dict[tuple[int, int, int, tuple[tuple[int, int], ...]], bool]
    """Cached anchored completion verdicts by equivalence key."""

    def __init__(self, machine: Machine, sets: Sets) -> None:
        if machine.inner is None:
            raise ValueError("a question from a fixed history with rounds needs a round key")
        self.machine = machine
        self.sets = sets
        facts: dict[tuple[str, str], int] = {}
        self.guards = []
        for i in indices(machine.task):
            slot = machine.slots[i]
            if slot.outs & machine.keys or machine.impossible >> i & 1:
                continue
            mask = 0
            for p in sorted((slot.ins | slot.outs | slot.nils) - machine.initial.keys()):
                mask |= facts.setdefault((slot.message.sender, p), 1 << len(facts))
            self.guards.append((i, mask))
        self.observations = [0] * len(facts)
        self.exports = []
        for i, slot in enumerate(machine.slots):
            export = 0
            for p in slot.ins | slot.outs:
                for side, role in enumerate((slot.message.sender, slot.message.receiver)):
                    bit = facts.get((role, p), 0)
                    if bit:
                        self.observations[bit.bit_length() - 1] |= 1 << (2 * i + side)
                        if side and p in slot.ins:
                            export |= bit
            self.exports.append(export)
        inner = machine.inner
        self.local = frozenset(
            p.name for p in machine.protocol.parameters
            if all(any(mp.name == inner for mp in m.parameters)
                   for m in machine.protocol.messages if any(mp.name == p.name for mp in m.parameters))
        )
        self.enactment = {k: synthetic_value(machine.types[k], k, 0) for k in machine.keys}
        self.completed = {}
        self.answers = {}

    def facts(self, sent: int, events: int) -> tuple[int, int]:
        """Return ``(known, missing)`` guard-fact bitmasks at the given cut."""
        m = self.machine
        known = sum(1 << j for j, observed in enumerate(self.observations) if observed & events)
        relevant = 0
        for i, mask in self.guards:
            if not sent >> i & 1 and not m.forbid[i] & events and not m.exclusive[i] & sent:
                relevant |= mask
        return known, relevant & ~known

    def teaches(self, sent: int, events: int, c: int, missing: int) -> int:
        """Return the bitmask of ``missing`` facts that begun round ``c`` may still export."""
        if not missing:
            return 0
        m = self.machine
        found = 0
        for i in indices(m.copy(c)):
            export = self.exports[i] & missing
            if not export or events >> (2 * i + 1) & 1:
                continue
            if not sent >> i & 1 and (
                m.starting >> i & 1 or m.impossible >> i & 1 or m.forbid[i] & events or m.exclusive[i] & sent
            ):
                continue
            found |= export
        return found

    def complete(self, sent: int, c: int) -> bool:
        """Return whether begun round ``c`` has bound all round-local required parameters."""
        m = self.machine
        profile = m.profile(sent, c)
        found = self.completed.get(profile)
        if found is None:
            held = histories(m, sent & m.task | profile << m.offset(0))
            missing = unbound_parameters(m.protocol, held, self.enactment)
            found = self.completed[profile] = not any(p in self.local for p in missing)
        return found

    def retirable(self, sent: int, events: int, c: int, missing: int) -> bool:
        """Return whether begun round ``c`` (with nothing in flight) can be retired."""
        return self.complete(sent, c) and not self.teaches(sent, events, c, missing)

    def good(self, base: int) -> bool:
        """Return whether fully received slot set ``base`` can be completed, reusing cached equivalence answers."""
        m = self.machine
        events = self.sets.events(base)
        known, missing = self.facts(base, events)
        quotas: dict[int, int] = {}
        first: dict[int, int] = {}
        kept: dict[int, int] = {}
        begun = frozen = 0
        shadows: list[tuple[int, int]] = []
        for c in range(m.limit):
            profile = m.profile(base, c)
            if not profile:
                continue
            begun += 1
            if profile not in quotas:
                d = self.teaches(base, events, c, missing).bit_count()
                quotas[profile] = 0 if d == 0 and self.complete(base, c) else max(1, d)
                first[profile] = c
            if kept.get(profile, 0) < quotas[profile]:
                kept[profile] = kept.get(profile, 0) + 1
            else:
                frozen |= 1 << c
                if quotas[profile]:
                    shadows.append((c, first[profile]))
        key = (base & m.task, known, begun, tuple(sorted(kept.items())))
        found = self.answers.get(key)
        if found is None:
            groups: dict[int, list[int]] = {}
            for c in range(m.limit):
                if not frozen >> c & 1:
                    groups.setdefault(m.profile(base, c), []).append(c)
            together: Groups = tuple(tuple(g) for g in groups.values())
            found = self.answers[key] = self.sets.completes(base, together, tuple(shadows))
        return found

