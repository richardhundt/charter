"""Control cases for the single-line conjecture, using concrete message instances."""

import signal

if __name__ == "__main__":
    signal.alarm(15)

from collections import deque
from collections.abc import Iterator

from flint.ail import Charters
from flint.verifier.history import Block, Blocker, History, Instance, blockers, insert, is_done, is_enabled
from flint.model.integrity import KeyIntegrity
from flint.model.protocol import Protocol
from flint.verifier.search import verdicts


CROSSING = """protocol Crossing {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; p: String; q: String; }
  messages {
    a -> b.Open { out id; }
    a -> b.E { in id; out p; nil q; }
    b -> a.F { in id; out q; nil p; }
  }
}"""

RETRY_CROSS = """protocol RetryCross {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key; r: String @key; p: String @nilable; q: String @nilable; g: String; }
  messages {
    a -> b.Open   { out t; }
    a -> b.Start  { in t; out r; }
    a -> b.E      { in t; in r; out p; nil q; }
    b -> a.F      { in t; in r; out q; nil p; }
    a -> c.Win    { in t; in r; in p; in q; }
    c -> a.Finish { in t; out g; }
  }
}"""

DUPLICATE = """protocol Echo {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; }
  messages { a -> b.Echo { in id; } }
}"""

EXTERNAL_ROOT = """protocol SeedOnly {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; v: String; }
  messages { a -> b.Send { in id; out v; } }
}"""

UNGUARDED_OPEN = """protocol BlockedOpen {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; p: String; }
  messages { a -> b.Open { out id; in p; } a -> b.Make { in id; out p; } }
}"""

CAP = 400
EVENTS = (
    Instance("Open", {"id": "I"}),
    Instance("E", {"id": "I", "p": "P"}),
    Instance("F", {"id": "I", "q": "Q"}),
)


def safe(source: str) -> Protocol:
    protocol, = Charters().compile(source).values()
    assert not KeyIntegrity(protocol).violations
    safety, _life = verdicts(protocol, max_states=CAP)
    assert safety.verdict == "safe"
    return protocol


type CrossingState = tuple[int, int]  # bit masks of sent and received instances


def views(p: Protocol, state: CrossingState) -> dict[str, History]:
    sent, received = state
    schemas = {m.name: m for m in p.messages}
    return {
        role.name: History(tuple(
            event for i, event in enumerate(EVENTS)
            if (sent >> i & 1 and schemas[event.message].sender == role.name)
            or (received >> i & 1 and schemas[event.message].receiver == role.name)
        ))
        for role in p.roles
    }


def steps(p: Protocol, state: CrossingState, synchronous: bool) -> Iterator[CrossingState]:
    sent, received = state
    h = views(p, state)
    schemas = {m.name: m for m in p.messages}
    for i, event in enumerate(EVENTS):
        m = schemas[event.message]
        bit = 1 << i
        if not sent & bit and is_enabled(p, h[m.sender], event):
            insert(p, h[m.sender], event)
            if synchronous:
                insert(p, h[m.receiver], event)
            yield sent | bit, received | bit if synchronous else received
        if not synchronous and sent & bit and not received & bit:
            insert(p, h[m.receiver], event)
            yield sent, received | bit


def crossing() -> None:
    p = safe(CROSSING)
    for synchronous in (False, True):
        start = (0, 0)
        seen = {start}
        pending = deque([start])
        while pending:
            state = pending.popleft()
            for target in steps(p, state, synchronous):
                if target not in seen:
                    assert len(seen) < CAP
                    pending.append(target)
                    seen.add(target)
        complete = sum(is_done(p, views(p, state)) for state in seen)
        assert bool(complete) == (not synchronous)
        assert ((7, 7) in seen) == (not synchronous)
        print("S" if synchronous else "L", len(seen), "states,", complete, "done")


def retry_cross() -> None:
    p, = Charters().compile(RETRY_CROSS).values()
    assert not KeyIntegrity(p).violations
    safety, life = verdicts(p, max_states=2_000)
    assert (safety.verdict, life.verdict) == ("safe", "live")
    schemas = {m.name: m for m in p.messages}
    h = {role.name: History() for role in p.roles}
    flight: list[Instance] = []

    def send(name: str, **values: str) -> Instance:
        event = Instance(name, {"t": "T", **values})
        role = schemas[name].sender
        assert is_enabled(p, h[role], event)
        h[role] = insert(p, h[role], event)
        flight.append(event)
        return event

    def deliver(event: Instance) -> None:
        flight.remove(event)
        role = schemas[event.message].receiver
        h[role] = insert(p, h[role], event)

    deliver(send("Open"))
    deliver(send("Start", r="old"))
    deliver(send("E", r="old", p="P0"))
    assert blockers(p, h["b"], Instance("F", {"t": "T", "r": "old", "q": "Q0"})) == [
        Blocker("p", Block.UNEXPECTED_NIL)
    ]
    assert not is_done(p, h)
    deliver(send("Start", r="fresh"))
    e = send("E", r="fresh", p="P1")
    f = send("F", r="fresh", q="Q1")
    deliver(e)
    deliver(f)
    deliver(send("Win", r="fresh", p="P1", q="Q1"))
    deliver(send("Finish", g="G"))
    assert not flight and is_done(p, h)
    print("RetryCross", safety.verdict, life.verdict, [s.states for s in life.searches], "repair: checked")


def boundary_cases() -> None:
    seed = {"id": "I"}
    p = safe(DUPLICATE)
    event = Instance("Echo", seed)
    sender = History(initial=seed)
    for _ in range(2):
        assert is_enabled(p, sender, event)
        after = insert(p, sender, event)
        assert (after is sender) == bool(sender.instances)
        sender = after
    assert sender.instances == (event,)
    p = safe(EXTERNAL_ROOT)
    assert is_enabled(p, History(initial=seed), Instance("Send", seed | {"v": "V"}))
    p = safe(UNGUARDED_OPEN)
    event = Instance("Open", {"id": "I", "p": "P"})
    assert blockers(p, History(), event) == [Blocker("p", Block.UNSATISFIED_INPUT)]
    print("duplicate, external root and disabled first mint: checked")


if __name__ == "__main__":
    crossing()
    retry_cross()
    boundary_cases()
