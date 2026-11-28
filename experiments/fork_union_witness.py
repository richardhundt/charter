"""Directed fork / union controls. Run with _venv/bin/python -B."""

import signal
from collections.abc import Sequence

if __name__ == "__main__":
    signal.alarm(20)

from flint.ail import compile_charter
from flint.verifier.history import Block, Blocker, History, Instance, Refusal, Refused, blockers, insert, is_enabled
from flint.model.integrity import check_key_integrity
from flint.model.protocol import Protocol
from flint.verifier.search import verdicts


CONFLICT = """protocol ForkConflict {
  roles { c: Agent; e: Agent; a: Agent; b: Agent; }
  bindings { t: String @key; r: "one" @key; p: String @nilable; q: String; z: String; }
  messages {
    c -> e.Open  { out t; out q; out z; }
    c -> a.Round { in t; out r; }
    c -> a.Teach { in t; in r; in q; }
    a -> b.A     { in t; out p; nil q; }
    a -> b.B     { in t; in r; in q; nil p; }
    b -> a.C     { in t; in p; in q; out z; }
    c -> b.TellZ { in t; in r; in z; }
  }
}"""

MINT = """protocol MissingMint {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key; r: "one" @key; s: "two" @key; p: String; }
  messages {
    a -> b.Open { out t; }
    a -> c.Set { in t; out p; }
    a -> b.R { in t; in p; out r; }
    b -> a.Ack { in t; in r; in p; }
    b -> c.S { in t; nil p; out s; }
  }
}"""

SIBLING_CONFLICT = CONFLICT.replace("ForkConflict", "SiblingConflict").replace(
    'r: "one" @key;', 'r: "one" @key; s: "other" @key;'
).replace("c -> e.Open", "c -> a.Other { in t; out s; }\n    c -> e.Open")


def verified(text: str) -> Protocol:
    [p] = compile_charter(text).values()
    assert not check_key_integrity(p)
    safe, life = verdicts(p, max_states=2_500)
    assert safe.verdict == "safe", (p.name, safe)
    print(p.name, safe.verdict, life.verdict)
    return p


def view(p: Protocol, line: Sequence[Instance], role: str) -> History:
    schemas = {m.name: m for m in p.messages}
    return History(tuple(row for row in line if role in (schemas[row.message].sender, schemas[row.message].receiver)))


def step(protocol: Protocol, line: list[Instance], schema: str, **values: str) -> Instance:
    event = Instance(schema, values)
    m = next(m for m in protocol.messages if m.name == schema)
    assert is_enabled(protocol, view(protocol, line, m.sender), event), event
    # Stronger controls: sender and receiver insertions on this line both work.
    for role in (m.sender, m.receiver):
        insert(protocol, view(protocol, line, role), event)
    line.append(event)
    return event


def union(p: Protocol, destination: list[Instance], source: list[Instance]) -> list[Instance]:
    result = list(destination)
    for event in source:
        if event in result:
            continue
        m = next(m for m in p.messages if m.name == event.message)
        for role in (m.sender, m.receiver):
            insert(p, view(p, result, role), event)
        result.append(event)
    return result


def refusing_union(p: Protocol, destination: list[Instance], source: list[Instance], old: str) -> None:
    try:
        union(p, destination, source)
    except Refused as e:
        assert (e.code, e.detail) == (Refusal.INCONSISTENT, old), e
    else:
        raise AssertionError("unexpected consistent union")


def fork_conflict(charter: str) -> None:
    p = verified(charter)
    root: list[Instance] = []
    step(p, root, "Open", t="T", q="Q", z="Z0")
    step(p, root, "Round", t="T", r="one")
    child = root.copy()
    step(p, child, "Teach", t="T", r="one", q="Q")
    step(p, child, "B", t="T", r="one", q="Q")
    step(p, root, "A", t="T", p="P")
    root = union(p, root, child)
    first = step(p, child, "TellZ", t="T", r="one", z="Z0")
    again = Instance("C", {"t": "T", "p": "P", "q": "Q", "z": "Z1"})
    b_history = view(p, root, "b")
    assert not blockers(p, b_history, again)
    assert blockers(p, insert(p, b_history, first), again) == [Blocker("z", Block.UNEXPECTED_OUTPUT)]
    step(p, root, again.message, **again.values)
    refusing_union(p, root, child, "C")
    refusing_union(p, child, root, "TellZ")


def missing_mint() -> None:
    p = verified(MINT)
    root: list[Instance] = []
    step(p, root, "Open", t="T")
    step(p, root, "Set", t="T", p="P")
    old_parent = root.copy()
    step(p, root, "R", t="T", r="one", p="P")
    child = root.copy()
    step(p, child, "Ack", t="T", r="one", p="P")
    new_s = Instance("S", {"t": "T", "s": "two"})
    assert blockers(p, view(p, root, "b"), new_s) == [Blocker("p", Block.UNEXPECTED_NIL)]
    assert blockers(p, view(p, child, "b"), new_s) == [Blocker("p", Block.UNEXPECTED_NIL)]
    step(p, old_parent, "S", **new_s.values)


if __name__ == "__main__":
    fork_conflict(CONFLICT)
    fork_conflict(SIBLING_CONFLICT)
    missing_mint()
    print("Both refused unions, stale out and omitted-mint controls passed.")
