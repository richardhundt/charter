"""Bounded controls for the difference between global and ordered-pair safety."""

import signal
from collections import deque
from unittest.mock import patch

from flint.ail import Charters
from flint.verifier.constraints import safety as safety_module
from flint.verifier.constraints.machine import Machine
from flint.verifier.history import History, Instance, insert, is_enabled
from flint.model.integrity import check_key_integrity
from flint.model.models import Designation
from flint.model.protocol import Protocol
from flint.verifier.runs import Move
from flint.verifier.search import _Search

CAP = 300

MIXED = """protocol MixedPairs {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; p: String; pa: String @nilable; pb: String @nilable; q: String; }
  messages {
    a -> b.Open { out id; }
    a -> b.Pa   { in id; out p; out pa; }
    b -> a.Pb   { in id; out p; out pb; }
    a -> c.Qa   { in id; in pa; out q; }
    b -> c.Qb   { in id; in pb; out q; }
  }
}"""

FRESH = """protocol FreshChoice {
  roles { a: Agent; b: Agent; }
  bindings { t: String @key @external; r: String @key; }
  messages { a -> b.A { in t; out r; } b -> a.B { in t; out r; } }
}"""

COINCIDENT = """protocol Coincident {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key @external; r: String @key; p: String; }
  messages {
    a -> c.M1 { in t; out r; }
    a -> b.P  { in t; in r; out p; }
    c -> a.M2 { in t; out r; out p; }
  }
}"""


def walk(protocol: Protocol, expected: set[tuple[str, str, str]]) -> None:
    # One value per key and one canonical payload per parameter. Up to the first
    # double no sender can distinguish a different fresh payload at a home.
    events = [Instance(m.name, {p.name: p.name for p in m.parameters}) for m in protocol.messages]
    receivers = [m.receiver for m in protocol.messages]
    senders = [m.sender for m in protocol.messages]
    outs = [{p.name for p in m.parameters if p.is_ == Designation.OUT} for m in protocol.messages]
    seed = {p.name: p.name for p in protocol.parameters if p.is_ == Designation.IN}
    for synchronous in (False, True):
        pending = deque([(0, 0)])
        seen = set(pending)
        hits = set()
        while pending:
            sent, received = pending.popleft()
            views = {
                role.name: History(tuple(
                    e for i, e in enumerate(events)
                    if (senders[i] == role.name and sent & (1 << i))
                    or (receivers[i] == role.name and received & (1 << i))
                ), seed)
                for role in protocol.roles
            }
            for i, event in enumerate(events):
                bit = 1 << i
                if sent & bit:
                    if received & bit:
                        continue
                    insert(protocol, views[receivers[i]], event)
                    new = (sent, received | bit)
                elif is_enabled(protocol, views[senders[i]], event):
                    at_send = {
                        (earlier.message, event.message, parameter)
                        for j, earlier in enumerate(events) if sent & (1 << j)
                        for parameter in outs[j] & outs[i]
                    }
                    if at_send:
                        hits.update(at_send)
                        continue
                    insert(protocol, views[senders[i]], event)
                    if synchronous:
                        insert(protocol, views[receivers[i]], event)
                    new = (sent | bit, received | bit if synchronous else received)
                else:
                    continue
                if new not in seen:
                    assert len(seen) < CAP
                    seen.add(new)
                    pending.append(new)
        assert hits == (set() if synchronous else expected)
        print(f"{protocol.name} {'S' if synchronous else 'L'}: {len(seen)} prefix states, {sorted(hits)}")


def mixed() -> None:
    protocol, = Charters().compile(MIXED).values()
    assert not check_key_integrity(protocol)
    walk(protocol, {("Pa", "Pb", "p"), ("Pb", "Pa", "p")})

    # Make exactly the proposed list-only change in the experiment's process.
    # It should report p despite being called with only q queries.
    all_pairs = safety_module._pairs

    def q_rivals(machine):
        return [
            pair for pair in all_pairs(machine)
            if machine.slots[pair.first].message.name in {"Qa", "Qb"}
        ]

    with patch.object(safety_module, "_pairs", q_rivals):
        result = safety_module.safety(protocol, None, rounds=1, max_states=CAP)
    conflict = result.conflict
    assert result.finished and conflict is not None and conflict.parameter == "p"
    print(f"MixedPairs with only q queries: {conflict.first.message}, {conflict.second.message} on p"
          f" ({result.tried} supports)")


def fresh() -> None:
    protocol, = Charters().compile(FRESH).values()
    assert not check_key_integrity(protocol)
    search = _Search(protocol, rounds=2, max_states=CAP, reduced=False, graph=False)
    outcome = search.run()
    assert outcome.finished
    state = next(
        i for i, (held, flight) in enumerate(search.order)
        if len(flight) == 1 and search.instances[next(iter(flight))].message == "A"
        and set.union(set(), *held) == set(flight)
    )
    _, flight = search.order[state]
    old = search.instances[next(iter(flight))]
    mine = History((), search.initial)
    alias = Instance("B", dict(old.values))
    alternative = Instance("B", {**old.values, "r": "another-key"})
    assert is_enabled(protocol, mine, alias) and is_enabled(protocol, mine, alternative)
    insert(protocol, mine, alternative)
    assert not any(step.move == Move.SEND and step.message == "B" for step, _ in search._successors(state))
    machine = Machine(protocol, "r", 2)
    order = [2 * next(
        j for j, slot in enumerate(machine.slots)
        if slot.message.name == name and slot.position == (("r", copy),)
    ) for name, copy in (("A", 0), ("B", 1))]
    conflict = machine.replay(order)
    assert conflict.first.message == "A" and conflict.second.message == "B"
    assert conflict.first.values["r"] == conflict.second.values["r"]
    print("FreshChoice at two keys: old B and fresh B both enabled after A is sent, "
          "search omits fresh B; replay of A(0), B(1) reports B(0)")


def coincident() -> None:
    protocol, = Charters().compile(COINCIDENT).values()
    assert not check_key_integrity(protocol)
    walk(protocol, {("M1", "M2", "r"), ("M2", "M1", "r"), ("P", "M2", "p")})
    machine = Machine(protocol, "r", 1)
    slots = {slot.message.name: i for i, slot in enumerate(machine.slots)}
    all_pairs = safety_module._pairs
    pairs = {tuple(machine.slots[i].message.name for i in (pair.first, pair.second)): pair
             for pair in all_pairs(machine)}
    support = sum(1 << (2 * i) for i in slots.values())
    target = pairs["P", "M2"]
    assert not target.key and not safety_module._admissible(machine, support, target)
    assert not (machine.key_observed[slots["M2"]] & support)
    # Both tags are first conflicts on the very same physical last send.
    order = [2 * slots[name] for name in ("M1", "P", "M2")]
    conflict = machine.replay(order)
    assert (conflict.first.message, conflict.second.message, conflict.parameter) == ("M1", "M2", "r")
    for names in (("P", "M2"), ("M2", "P")):
        with patch.object(safety_module, "_pairs", return_value=[pairs[names]]):
            outcome = safety_module.safety(protocol, "r", rounds=1, max_states=CAP)
        assert outcome.finished and outcome.conflict is None
        print(f"Coincident single query {names}: finished with none ({outcome.tried} supports)")


if __name__ == "__main__":
    signal.alarm(15)
    mixed()
    fresh()
    coincident()
