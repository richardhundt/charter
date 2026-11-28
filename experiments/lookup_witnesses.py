"""Directed, physically replayed controls for the local history lookup proof.

Run with _venv/bin/python -B experiments/lookup_witnesses.py.
Only the two small verdict queries explore a graph (cap 2,000 states).
"""

from dataclasses import fields, replace
import signal
from collections import Counter

from flint.ail import compile_charter
from flint.verifier.history import Block, Blocker, History, Instance, enabled_candidates, insert, is_enabled
from flint.model.integrity import check_key_integrity
from flint.model.models import Designation
from flint.model.protocol import Protocol
from flint.verifier.search import Verdict, verdicts
from history_lookups import answers, key_first


TWO_TELLERS = """protocol TwoTellers {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings { id: String @key; r: String @key; q: String; p: String;
             x: String; y: String; z: String; }
  messages {
    a -> d.Open { out id; out p; }  a -> d.SetA { in id; out q; }
    d -> c.Tell { in id; }          c -> d.SetC { in id; out q; }
    a -> b.R { in id; out r; in p; in q; out x; }
    c -> b.S { in id; out r; in q; out y; }
    b -> a.T { in id; in p; in q; out z; }
  }
}"""

SAME_FACTS = """protocol SameFacts {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings { id: String @key; r: String @key; q: String; p: String; z: String; }
  messages {
    a -> d.Open { out id; out p; }  a -> d.SetA { in id; out q; }
    d -> c.Tell { in id; }          c -> d.SetC { in id; out q; }
    a -> d.Mint { in id; out r; }   c -> b.S { in id; out r; in q; }
    a -> b.All { in id; in r; in p; in q; }
    a -> b.IdOnly { in id; in r; }
    a -> b.POnly { in id; in r; in p; }
    a -> b.QOnly { in id; in r; in q; }
    b -> a.T { in id; in p; in q; out z; }
    b -> d.Forward { in id; in r; in q; }
    b -> a.Avoid { in id; in q; nil p; }
  }
}"""

SEEDED = """protocol Seeded {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; q: String @external; }
  messages { a -> b.Test { in id; in q; } }
}"""

JOIN = """protocol JoinKeys {
  roles { a: Agent; b: Agent; }
  bindings { u: String @key; v: String @key; }
  messages {
    a -> b.U { out u; }  a -> b.V { out v; }
    b -> a.Both { in u; in v; }
  }
}"""


def protocol(charter):
    [p] = compile_charter(charter).values()
    assert not check_key_integrity(p)
    return p


def send(p, histories, name, values, *, deliver=True):
    m = next(m for m in p.messages if m.name == name)
    event = Instance(name, values)
    sender = histories.get(m.sender, History())
    assert is_enabled(p, sender, event), event
    histories[m.sender] = insert(p, sender, event)
    if deliver:
        histories[m.receiver] = insert(p, histories.get(m.receiver, History()), event)


def prefix(p):
    h = {}
    send(p, h, "Open", {"id": "t1", "p": "1"})
    send(p, h, "Tell", {"id": "t1"})
    send(p, h, "SetA", {"id": "t1", "q": "a"}, deliver=False)
    send(p, h, "SetC", {"id": "t1", "q": "b"}, deliver=False)
    return h


def check_candidate(p, h, candidate, real, unary):
    observed = answers(p, h, candidate)
    assert tuple(observed) == (real, real, unary), (candidate, observed)


def missing(*parameters):
    return [Blocker(p, Block.UNSATISFIED_INPUT) for p in parameters]


def key_assignments(p, h, role, name):
    def as_set(candidates):
        return {(c.message, tuple(sorted(c.inputs.items())), c.outputs, c.nils) for c in candidates}

    reference = enabled_candidates(p, h, role)
    assert as_set(key_first(p, h, role)) == as_set(reference)
    return [c.inputs for c in reference if c.message == name]


def two_tellers():
    p = protocol(TWO_TELLERS)
    assert verdicts(p, max_states=2_000)[0].verdict == Verdict.UNSAFE
    h = prefix(p)
    send(p, h, "R", {"id": "t1", "r": "r1", "p": "1", "q": "a", "x": "x"})
    send(p, h, "S", {"id": "t1", "r": "r2", "q": "b", "y": "y"})
    check_candidate(p, h["b"], Instance("T", {"id": "t1", "p": "1", "q": "b"}), missing("p"), [])
    assert key_assignments(p, h["b"], "b", "T") == [{"id": "t1", "p": "1", "q": "a"}]


def fact_multiset(p, h):
    keys = {param.name for param in p.key_parameters()}
    facts = Counter()
    for row in (h.initial, *(s.values for s in h.instances)):
        carrying_key = tuple(sorted((k, row[k]) for k in keys if k in row))
        facts.update((name, value, carrying_key) for name, value in row.items())
    return facts


def same_facts():
    p = protocol(SAME_FACTS)
    h = prefix(p)
    row = {"id": "t1", "r": "r1"}
    send(p, h, "Mint", row)
    send(p, h, "S", {"id": "t1", "r": "r2", "q": "b"})
    together, apart = h.copy(), h.copy()
    send(p, together, "All", row | {"p": "1", "q": "a"})
    send(p, together, "IdOnly", row)
    send(p, apart, "POnly", row | {"p": "1"})
    send(p, apart, "QOnly", row | {"q": "a"})
    assert fact_multiset(p, together["b"]) == fact_multiset(p, apart["b"])
    t = Instance("T", {"id": "t1", "p": "1", "q": "b"})
    check_candidate(p, together["b"], t, missing("p"), [])
    check_candidate(p, apart["b"], t, [], [])
    avoid = Instance("Avoid", {"id": "t1", "q": "b"})
    check_candidate(p, together["b"], avoid, [], [Blocker("p", Block.UNEXPECTED_NIL)])
    assert {c["q"] for c in key_assignments(p, together["b"], "b", "T")} == {"a"}
    assert {c["q"] for c in key_assignments(p, apart["b"], "b", "T")} == {"a", "b"}
    # Even within one named relation at d, insert compares both carrying keys.
    send(p, apart, "Forward", row | {"q": "a"})
    send(p, apart, "Forward", {"id": "t1", "r": "r2", "q": "b"})
    assert [(s.message, s.values["q"]) for s in apart["d"].instances if "q" in s.values] == [
        ("Forward", "a"), ("Forward", "b")
    ]
    # Deliver the real SetA that prefix() left in flight. Forward contains one
    # agreeing row, so Algorithm 1 admits it. R-9.2-1's pairwise wording is
    # violated by SetA and the *other* Forward: their only shared key is id.
    delayed = next(s for s in apart["a"].instances if s.message == "SetA")
    other = next(s for s in apart["d"].instances if s.values.get("q") == "b")
    after = insert(p, apart["d"], delayed)
    shared_keys = {k.name for k in p.key_parameters()} & delayed.values.keys() & other.values.keys()
    assert delayed in after.instances and shared_keys == {"id"}
    assert delayed.values["id"] == other.values["id"] and delayed.values["q"] != other.values["q"]


def seeded():
    p = protocol(SEEDED)
    assert verdicts(p, max_states=2_000)[0].verdict == Verdict.SAFE
    h = History(initial={"id": "t1", "q": "a"})
    check_candidate(p, h, Instance("Test", {"id": "t1", "q": "b"}), missing("id", "q"), missing("q"))
    check_candidate(p, h, Instance("Test", h.initial), [], [])
    assert key_assignments(p, h, "a", "Test") == [h.initial]


def join_keys():
    p = protocol(JOIN)
    h = {}
    send(p, h, "U", {"u": "u0"})
    send(p, h, "V", {"v": "v0"})
    assert not any({"u", "v"} <= s.values.keys() for s in h["b"].instances)
    assert key_assignments(p, h["b"], "b", "Both") == [{"u": "u0", "v": "v0"}]


def unchecked_nil_key():
    # The compiler and validated model refuse nil keys. Exercise _agrees
    # itself on an unchecked model in which U still carries the key u.
    p = protocol(JOIN)
    [candidate_schema] = [m for m in p.messages if m.name == "Both"]
    others = [m for m in p.messages if m.name != "Both"]
    [u] = [a for a in candidate_schema.parameters if a.name == "u"]
    [v] = [a for a in candidate_schema.parameters if a.name == "v"]
    changed = replace(candidate_schema, parameters=[replace(u, is_=Designation.NIL), v])
    unchecked = {f.name: getattr(p, f.name) for f in fields(p) if f.init} | {"messages": [*others, changed]}
    raw = object.__new__(Protocol)  # built without the model's checks, which refuse a nil key
    for name, value in unchecked.items():
        object.__setattr__(raw, name, value)
    try:
        Protocol(**unchecked)
    except ValueError as exc:
        assert "must not be adorned nil" in str(exc)
    else:
        raise AssertionError("validated model admitted a nil key")
    h = History(initial={"u": "u0", "v": "v0"})
    check_candidate(raw, h, Instance("Both", {"v": "v0"}), [Blocker("u", Block.UNEXPECTED_NIL)],
                    [Blocker("u", Block.UNEXPECTED_NIL)])


if __name__ == "__main__":
    signal.alarm(45)
    for check in (seeded, two_tellers, same_facts, join_keys, unchecked_nil_key):
        check()
        print(check.__name__, "ok", flush=True)
