"""Set-valued and ordered history answers on permutations of the same sends."""

import signal

from flint.ail import Charters
from flint.verifier.history import (
    History,
    Instance,
    Refused,
    blockers,
    enactments,
    insert,
    is_done,
    is_enabled,
    unextended,
)
from flint.model.integrity import KeyIntegrity


REPORT_ORDER = """protocol ReportOrder {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; p: String; q: String; }
  messages {
    a -> b.P { in id; out p; }
    a -> b.Q { in id; out q; }
    c -> b.Both { in id; out p; out q; }
  }
}"""
ROUND_ORDER = """protocol RoundOrder {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; r: String @key; s: String @key; }
  messages { a -> b.Round { in id; out r; } a -> b.Leaf { in id; in r; out s; } }
}"""
ECHO = """protocol Echo { roles { a: Agent; b: Agent; } bindings { id: String @key @external; }
  messages { a -> b.Echo { in id; } } }"""


def row(name, **values):
    return Instance(name, {"id": "I", **values})


def replay(protocol, events):
    assert len(events) <= 4
    schema = {m.name: m for m in protocol.messages}
    histories = {role.name: History(initial={"id": "I"}) for role in protocol.roles}
    for event in events:
        m = schema[event.message]
        assert event not in histories[m.sender].instances and is_enabled(protocol, histories[m.sender], event)
        for role in (m.sender, m.receiver):
            histories[role] = insert(protocol, histories[role], event)
    return histories


def report_order():
    p, = Charters().compile(REPORT_ORDER).values()
    assert not KeyIntegrity(p).violations
    make_p, make_q = row("P", p="P0"), row("Q", q="Q0")
    rival = row("Both", p="P1", q="Q1")
    for events in ((make_p, make_q), (make_q, make_p)):
        h = replay(p, events)
        assert not blockers(p, h["c"], rival)
        insert(p, h["c"], rival)
        try:
            insert(p, h["b"], rival)
        except Refused as error:
            assert error.code.value == "Inconsistent" and error.detail == events[0].message
        else:
            raise AssertionError("expected receiver refusal")
        insert(p, h["b"], row("Both", p="P0", q="Q0"))
    print("ReportOrder: the receiver refuses in both orders and names the first offending relation")


def round_order():
    p, = Charters().compile(ROUND_ORDER).values()
    assert not KeyIntegrity(p).violations
    for names in (("r0", "r1"), ("r1", "r0")):
        starts = [row("Round", r=r) for r in names]
        h = replay(p, starts)
        assert not is_done(p, h)
        assert [e["r"] for e in unextended(p, h) if "r" in e] == list(names)
        h = replay(p, [*starts, *(row("Leaf", r=r, s="S") for r in names)])
        assert is_done(p, h) and not unextended(p, h)
        assert [e["r"] for e in enactments(p, h)] == list(names)
    print("RoundOrder: identical done and binding sets; list order reverses")


def already_sent():
    p, = Charters().compile(ECHO).values()
    echo = row("Echo")
    h = replay(p, [echo])
    assert is_enabled(p, h["a"], echo) and echo in h["a"].instances
    assert insert(p, h["b"], echo) is h["b"]
    print("Echo: enabled after its send, no output can double, exact repeat suppressed by C2")


if __name__ == "__main__":
    signal.alarm(10)
    report_order()
    round_order()
    already_sent()
