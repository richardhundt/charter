"""What a round can still teach the task, and the answer to a question of
completion shared by the bases that cannot tell it apart (record 0021; the
proofs' "The interface between a round and the rest of the task", "Retiring
a round at a reachable cut", "Incomplete rounds and one common
continuation", "The retirement test and the outer equivalence" and "Sharing
an anchored answer").

Section names are those of ``docs/theory/verifying_by_constraints_proofs.md``
("the proofs").  The Rust plane has the same module
(``flint_wire::constraints::answers``).  It is used by :mod:`.histories`, on
the machine of one limit of a safe covered protocol with a round key.

**The guard facts.**  For each message of the task that mints no key and is
not impossible, each parameter it carries ``in``, ``out`` or ``nil`` that the
initial knowledge does not, with the message's sender: a *fact*, true at a
cut once that role has observed the parameter (sent or received an instance
carrying it, in any round).  Its value is fixed by its home, so whether it
is observed is all there is to know.  A fact is *missing* when it is not true
and some message of the task that reads it is still *viable*: not sent, not
blocked for good by an observation of one of its forbidden parameters, not
excluded by a key minted in its stead.

**What a begun round can still teach** (the retirement test): the missing
facts it could first make true, an overestimate.  Only a receipt makes one
true, of an ``in`` parameter of the task, at the receiver: a round sends no
value of the task, and its sender knew it already.  Each slot of the round
that is not yet received contributes, unless it is not sent and is a start
(the round has one), impossible, blocked for good, or excluded.

**Complete** (a round's own part): no required parameter whose every
carrier carries the round key is unbound in the round's enactment
(:func:`~flint.verifier.history.unbound_parameters`), read from the histories of
the task's slots and the round's alone.  A parameter of the task still
missing is the task's, not the round's.

**A round set aside** ("retired"): complete, nothing left to teach, nothing
of it in flight.  Its past observations stay; its future is not explored.

**The shared answer** (:meth:`Answers.good`).  For a base, a set reached
with every slot received, each profile of its begun rounds has a *quota*:
none when such a round is complete and can teach nothing, otherwise
``max(1, d)``, ``d`` how many facts it can still teach.  The first copies of
a profile up to its quota keep taking more; the rest are frozen, and of
those, a profile with a quota follows its first copy (its template).  The
*key* is the task's slots of the base, the true facts, the number of begun
rounds, and the profiles with how many copies of each are kept.  Two bases of
one machine with the same key have the same answer ("Sharing an anchored
answer"), which the first asked computes (:meth:`.sets.Sets.completes`) and
the next takes.
"""

from __future__ import annotations

from typing import Any

from flint.verifier.history import unbound_parameters
from flint.verifier.synthetic import synthetic_value
from flint.verifier.constraints.machine import Machine, indices
from flint.verifier.constraints.sets import Groups, Sets, histories


class Answers:
    """The guard facts of one machine, the retirement test, and the answers
    shared by bases with one key (the module's doc)."""

    machine: Machine
    sets: Sets
    guards: list[tuple[int, int]]
    """For each viable-to-be message of the task, its slot and its facts."""
    observations: list[int]
    """For each fact, the events that make it true."""
    exports: list[int]
    """For each slot, the facts its receipt makes true."""
    local: frozenset[str]
    """The parameters every carrier of which carries the round key."""
    enactment: dict[str, Any]
    """The enactment of round 0."""
    completed: dict[int, bool]
    """Whether a round of each profile is complete."""
    answers: dict[tuple[int, int, int, tuple[tuple[int, int], ...]], bool]
    """The answer of each key asked."""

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
        """The facts true at a cut, and those missing (the module's doc)."""
        m = self.machine
        known = sum(1 << j for j, observed in enumerate(self.observations) if observed & events)
        relevant = 0
        for i, mask in self.guards:
            if not sent >> i & 1 and not m.forbid[i] & events and not m.exclusive[i] & sent:
                relevant |= mask
        return known, relevant & ~known

    def teaches(self, sent: int, events: int, c: int, missing: int) -> int:
        """The missing facts begun round *c* can still make true (the module's
        doc)."""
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
        """Whether begun round *c* is complete (the module's doc)."""
        m = self.machine
        profile = m.profile(sent, c)
        found = self.completed.get(profile)
        if found is None:
            held = histories(m, sent & m.task | profile << m.offset(0))
            missing = unbound_parameters(m.protocol, held, self.enactment)
            found = self.completed[profile] = not any(p in self.local for p in missing)
        return found

    def retirable(self, sent: int, events: int, c: int, missing: int) -> bool:
        """Whether begun round *c*, with nothing in flight, can be set aside
        (the module's doc)."""
        return self.complete(sent, c) and not self.teaches(sent, events, c, missing)

    def good(self, base: int) -> bool:
        """Whether *base* can be completed, the answer shared by its key (the
        module's doc)."""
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

