"""Replay fork witnesses and exhaust all LoST send/delivery schedules for their target sets."""

import signal
from collections import deque
from collections.abc import Sequence
from itertools import permutations

if __name__ == "__main__":
    signal.alarm(45)

from flint.ail import Charters
from flint.verifier.history import Block, History, Instance, Refused, agrees, blockers, insert, is_enabled
from flint.model.integrity import KeyIntegrity
from flint.model.models import Adornment
from flint.model.protocol import Protocol
from flint.verifier.search import Verdict, verdicts


STOP = """protocol StopAbove {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; ask: String; bid: String; counter: String; stop: String; }
  messages {
    a -> b.Open { out id; out ask; }
    b -> a.Round { in id; out r; in ask; out bid; }
    a -> b.Counter { in id; in r; in bid; out counter; nil stop; }
    a -> b.Stop { in id; out stop; }
  }
}"""

LEARNED = """protocol LearnedBelow {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; p: String; note: String; g: String; }
  messages {
    a -> c.Open { out id; }
    a -> c.Set { in id; out p; }
    c -> b.Round { in id; out r; }
    c -> b.Tell { in id; in r; in p; out note; }
    b -> a.Guess { in id; out g; nil p; }
  }
}"""

ACK = LEARNED.replace("LearnedBelow", "Acknowledged").replace(
    "b -> a.Guess", "b -> a.Ack { in id; in r; in p; } b -> a.Guess"
)

CYCLE = """protocol ForkCycle {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; p: String; g: String; }
  messages {
    a -> c.Open { out id; out p; }
    a -> b.Round { in id; out r; }
    a -> b.Tell { in id; in r; in p; }
    b -> a.X { in id; in r; in p; nil g; }
    b -> a.Guess { in id; out g; nil p; }
  }
}"""

SIBLING = """protocol SiblingGuard {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; s: String @key; p: String; g: String; }
  messages {
    a -> c.Open { out id; out p; }
    a -> b.R { in id; out r; }
    a -> b.S { in id; out s; }
    a -> b.Tell { in id; in r; in p; }
    b -> a.Ack { in id; in r; in p; }
    b -> a.Guess { in id; in s; out g; nil p; }
  }
}"""

HOME_CYCLE = CYCLE.replace("ForkCycle", "HomeCycle").replace("g: String;", "g: String; x: String;").replace(
    "b -> a.X { in id; in r; in p; nil g; }",
    "b -> a.Ack { in id; in r; in p; out x; } b -> a.X { in id; in r; in x; nil g; }",
)

STATE_CAP = 2_000
Key = tuple[tuple[str, str], ...]


def event(name: str, **values: str) -> Instance:
    return Instance(name, {"id": "I", **values})


def view(p: Protocol, rows: Sequence[Instance], role: str) -> History:
    touching = {m.name for m in p.messages if role in (m.sender, m.receiver)}
    return History(tuple(x for x in rows if x.message in touching))


def fork_prefix(p: Protocol, rows: Sequence[Instance]) -> dict[Key, list[Instance]]:
    """The three emission rules. None of the witnesses executes Down or Join."""
    keys = {k.name for k in p.key_parameters()}
    schemas = {m.name: m for m in p.messages}
    lines: dict[Key, list[Instance]] = {}
    for instance in rows:
        m = schemas[instance.message]
        taken = tuple(sorted((x.name, instance.values[x.name]) for x in m.parameters
                             if x.name in keys and x.adornment == Adornment.IN))
        whole = tuple(sorted((k, v) for k, v in instance.values.items() if k in keys))
        if not taken:
            assert not lines and is_enabled(p, History(), instance)
            lines[whole] = [instance]
            continue
        current = lines[taken]
        assert is_enabled(p, view(p, current, m.sender), instance), instance
        current.append(instance)
        if whole != taken:
            assert whole not in lines
            lines[whole] = list(current)
    assert all(any(x in line for line in lines.values()) for x in rows)
    return lines


def l_orders(p: Protocol, rows: Sequence[Instance], *, ordered: bool) -> tuple[int, bool]:
    """All schedules of exactly these instances, with arbitrary delivery delay.

    A state records the sent and received bits. Receipts can always be delayed. The
    target is the union of emitted instances; adding successful final deliveries is
    immaterial to that union. Instances in these examples are distinct.
    """
    schemas = {m.name: m for m in p.messages}
    target = (1 << len(rows)) - 1
    frontier = deque([(0, 0)])
    seen = {(0, 0)}
    reached = False
    while frontier:
        sent, got = frontier.popleft()
        reached |= sent == target
        histories = {}
        for r in p.roles:
            histories[r.name] = History(tuple(x for i, x in enumerate(rows)
                if ((sent & (1 << i) and schemas[x.message].sender == r.name)
                    or (got & (1 << i) and schemas[x.message].receiver == r.name))))
        for i, x in enumerate(rows):
            bit = 1 << i
            m = schemas[x.message]
            if not sent & bit:
                if ordered and sent != bit - 1:
                    continue
                local = histories[m.sender]
                if not is_enabled(p, local, x):
                    continue
                nxt = (sent | bit, got)
            elif not got & bit:
                local = histories[m.receiver]
                nxt = (sent, got | bit)
            else:
                continue
            try:
                insert(p, local, x)
            except Refused:
                continue
            if nxt not in seen:
                assert len(seen) < STATE_CAP, "bounded schedule search did not finish"
                seen.add(nxt)
                frontier.append(nxt)
    return len(seen), reached


def earliest_legal_deliveries(p: Protocol, rows: Sequence[Instance]) -> bool:
    """Decide a concrete send order for safe L using the last negative guard at each receiver."""
    schemas = {m.name: m for m in p.messages}
    deliver_after: list[list[Instance]] = [[] for _ in rows]
    for send_at, row in enumerate(rows):
        receiver = schemas[row.message].receiver
        earliest = send_at
        for j in range(send_at + 1, len(rows)):
            candidate = rows[j]
            outgoing = schemas[candidate.message]
            if receiver != outgoing.sender:
                continue
            if not any(mp.name in row.values and mp.adornment in (Adornment.OUT, Adornment.NIL)
                       for mp in outgoing.parameters):
                continue
            if agrees(p, row, candidate):
                earliest = j
        deliver_after[earliest].append(row)
    histories = {r.name: History() for r in p.roles}
    for i, row in enumerate(rows):
        sender = schemas[row.message].sender
        if not is_enabled(p, histories[sender], row):
            return False
        histories[sender] = insert(p, histories[sender], row)
        for delivery in deliver_after[i]:
            receiver = schemas[delivery.message].receiver
            histories[receiver] = insert(p, histories[receiver], delivery)
    return True


def experiment(source: str, rows: Sequence[Instance], hidden: str, ordered: bool, unordered: bool) -> None:
    p, = Charters().compile(source).values()
    assert not KeyIntegrity(p).violations
    safety, _ = verdicts(p, max_states=STATE_CAP)
    assert safety.verdict == Verdict.SAFE, safety
    fork_prefix(p, rows)
    sender = next(m.sender for m in p.messages if m.name == rows[-1].message)
    full = blockers(p, view(p, rows[:-1], sender), rows[-1])
    assert [(b.parameter, b.reason) for b in full] == [(hidden, Block.UNEXPECTED_NIL)], full
    same = l_orders(p, rows, ordered=True)
    any_order = l_orders(p, rows, ordered=False)
    assert (same[1], any_order[1]) == (ordered, unordered)
    accepted = rejected = 0
    for ordering in permutations(rows):
        _states, possible = l_orders(p, ordering, ordered=True)
        assert earliest_legal_deliveries(p, ordering) == possible, ordering
        if possible:
            accepted += 1
        else:
            rejected += 1
    print(p.name, "safe, F enabled; immediate final blocker", hidden,
          "L (states, success) fixed/any", same, any_order, "checked words accepted/rejected", accepted, rejected)


def dual_line_guard() -> None:
    """A nil step reads the union of its two lines and appends its instance to both."""
    p, = Charters().compile(HOME_CYCLE).values()
    assert not KeyIntegrity(p).violations and verdicts(p, max_states=STATE_CAP)[0].verdict == Verdict.SAFE
    rows = [event("Open", p="P"), event("Round", r="R"), event("Tell", r="R", p="P"),
            event("Ack", r="R", p="P", x="X0")]
    lines = fork_prefix(p, rows)
    root = lines[(("id", "I"),)]
    child = lines[(("id", "I"), ("r", "R"))]
    x = event("X", r="R", x="X0")
    assert is_enabled(p, view(p, root + child, "b"), x)
    root.append(x)
    child.append(x)
    guess = event("Guess", g="G")
    assert is_enabled(p, view(p, root, "b"), guess)
    root.append(guess)
    unrestricted = l_orders(p, rows + [x, guess], ordered=False)
    assert not unrestricted[1]
    print(p.name, "safe, dual-line guard passes; L (states, success) any", unrestricted)


if __name__ == "__main__":
    experiment(STOP, [event("Open", ask="A"), event("Round", r="R", ask="A", bid="B"),
                      event("Stop", stop="S"), event("Counter", r="R", bid="B", counter="C")],
               "stop", False, True)
    learned = [event("Open"), event("Set", p="P"), event("Round", r="R"),
               event("Tell", r="R", p="P", note="N")]
    experiment(LEARNED, [*learned, event("Guess", g="G")], "p", True, True)
    experiment(ACK, [*learned, event("Ack", r="R", p="P"), event("Guess", g="G")], "p", False, True)
    cycle = [event("Open", p="P"), event("Round", r="R"), event("Tell", r="R", p="P"),
             event("Guess", g="G"), event("X", r="R", p="P")]
    experiment(CYCLE, cycle, "g", False, False)
    experiment(SIBLING, [event("Open", p="P"), event("R", r="R"), event("S", s="S"),
                         event("Tell", r="R", p="P"), event("Ack", r="R", p="P"),
                         event("Guess", s="S", g="G")], "p", False, True)
    dual_line_guard()
