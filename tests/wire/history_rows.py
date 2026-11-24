"""The writer of ``vectors/history_rows.json`` (records 0014 and 0038; issue
150, step 2 of ``plans/engine-to-lost.md``).

The runtime's questions over one role's rows, as :mod:`spall.history`
and ``flint_wire::history`` answer them: the index of a role's rows, the
exact lookup, the enabled query by keys first, the candidate a submission
names, selection from values, stuck (R-9.10-3), a role's view at a key scope
and the words of a refusal.

Each case's histories are written by replaying sends with
:func:`~spall.history.insert`, a send enabled for its sender, as the
proof reader's controls do (``experiments/key_shapes/lookup_witnesses.py``
and ``bounded_tellers.py``, whose charters are copied here, not imported).
The answers to the exact lookup and the query by keys are the module's own
:func:`~spall.history.blockers` and
:func:`~spall.history.enabled_candidates`, computed; the proofs' answers
for the witnesses are checked as the file is written.  Every other answer is
written here by hand, from the draft and the brief of the step.

``python tests/wire/history_rows.py`` writes the file.  The Python plane
reads it in ``test_history_rows.py``, the Rust plane in
``crates/flint-wire/tests/history_rows.rs``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from spall import compile_charter
from spall.history import Block, Blocker, History, Instance, blockers, enabled_candidates, insert, is_enabled
from spall.models import Protocol

ROOT = Path(__file__).parents[2]
VECTOR = Path(__file__).parent / "vectors" / "history_rows.json"

SPEC = (
    "The runtime's questions over one role's rows (records 0014 and 0038; issue 150, step 2 of "
    "plans/engine-to-lost.md), read by spall.history and flint_wire::history. Written by "
    "`python tests/wire/history_rows.py`, never by hand. Instances are [message, values]; row 0 is a "
    "role's initial knowledge, instance i its row i + 1. The answers to lookup_blockers and "
    "enabled_by_keys are the module's blockers and enabled_candidates, in their order; every other "
    "answer is written by hand in the writer. `rows` lists carrying and with_value by parameter name."
)

SEEDED = """protocol Seeded {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; q: String @external; }
  messages { a -> b.Test { in id; in q; } }
}"""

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

HIDDEN_TELLERS = """protocol HiddenTellers {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings {
    t: String @key @external; r: String @key;
    p1: String; p2: String; z: String @private; q: String;
  }
  messages {
    a -> b.Supply { in t; out p1; out p2; out q; }
    a -> b.Row    { out r; }
    b -> c.B1     { in t; in r; in p1; out z; }
    b -> c.B2     { in t; in r; in p2; out z; }
    c -> a.Act    { in t; in p1; in p2; out q; }
    a -> d.CarryA { in t; in r; in p1; in q; }
    c -> d.CarryC { in t; in r; in q; }
    d -> a.T      { in t; in p1; in q; }
  }
}"""

JOIN_KEYS = """protocol JoinKeys {
  roles { a: Agent; b: Agent; }
  bindings { u: String @key; v: String @key; }
  messages {
    a -> b.U { out u; }  a -> b.V { out v; }
    b -> a.Both { in u; in v; }
  }
}"""

PROTOCOLS: dict[str, dict[str, Any]] = {
    "Seeded": {"charter": SEEDED.splitlines()},
    "TwoTellers": {"charter": TWO_TELLERS.splitlines()},
    "SameFacts": {"charter": SAME_FACTS.splitlines()},
    "HiddenTellers": {"charter": HIDDEN_TELLERS.splitlines()},
    "JoinKeys": {"charter": JOIN_KEYS.splitlines()},
    "Cart": {"fixture": "tests/wire/fixtures/cart.charter", "name": "Cart"},
    "NilShared": {"vector": "history.json"},
    "DoneStuck": {"vector": "history.json"},
}


def protocol(name: str) -> Protocol:
    """The protocol *name* as :data:`PROTOCOLS` gives it."""
    spec = PROTOCOLS[name]
    if "vector" in spec:
        spec = json.loads((Path(__file__).parent / "vectors" / spec["vector"]).read_text())["protocols"][name]
    if "fixture" in spec:
        return compile_charter((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return compile_charter("\n".join(spec["charter"]) + "\n")[name]


Run = dict[str, History]


def send(p: Protocol, h: Run, name: str, values: dict[str, Any], *, deliver: bool = True) -> None:
    """Send *name* with *values* from its sender, enabled for it, and
    deliver it to its receiver unless it stays in flight."""
    m = next(m for m in p.messages if m.name == name)
    event = Instance(name, values)
    sender = h[m.sender]
    assert is_enabled(p, sender, event), event
    h[m.sender] = insert(p, sender, event)
    if deliver:
        h[m.receiver] = insert(p, h[m.receiver], event)


def start(p: Protocol, initial: dict[str, Any] | None = None) -> Run:
    return {r.name: History((), dict(initial or {})) for r in p.roles}


def seeded() -> Run:
    p = protocol("Seeded")
    h = start(p)
    h["a"] = History((), {"id": "t1", "q": "a"})
    return h


def two_tellers() -> Run:
    """TwoTellers replayed as the proofs, section 3, give it."""
    p = protocol("TwoTellers")
    h = start(p)
    send(p, h, "Open", {"id": "t1", "p": "1"})
    send(p, h, "Tell", {"id": "t1"})
    send(p, h, "SetA", {"id": "t1", "q": "a"}, deliver=False)
    send(p, h, "SetC", {"id": "t1", "q": "b"}, deliver=False)
    send(p, h, "R", {"id": "t1", "r": "r1", "p": "1", "q": "a", "x": "x"})
    send(p, h, "S", {"id": "t1", "r": "r2", "q": "b", "y": "y"})
    return h


def same_facts(together: bool) -> Run:
    """SameFacts's two histories of ``b`` (the proofs, section 3)."""
    p = protocol("SameFacts")
    h = start(p)
    send(p, h, "Open", {"id": "t1", "p": "1"})
    send(p, h, "Tell", {"id": "t1"})
    send(p, h, "SetA", {"id": "t1", "q": "a"}, deliver=False)
    send(p, h, "SetC", {"id": "t1", "q": "b"}, deliver=False)
    row = {"id": "t1", "r": "r1"}
    send(p, h, "Mint", row)
    send(p, h, "S", {"id": "t1", "r": "r2", "q": "b"})
    if together:
        send(p, h, "All", row | {"p": "1", "q": "a"})
        send(p, h, "IdOnly", row)
    else:
        send(p, h, "POnly", row | {"p": "1"})
        send(p, h, "QOnly", row | {"q": "a"})
    return h


def hidden_tellers() -> Run:
    """HiddenTellers replayed as the proofs, section 3, give it: ``Act``
    stays in flight."""
    p = protocol("HiddenTellers")
    h = start(p, {"t": "t0"})
    send(p, h, "Supply", {"t": "t0", "p1": "1", "p2": "2", "q": "qa"})
    send(p, h, "Row", {"r": "r1"})
    send(p, h, "Row", {"r": "r2"})
    send(p, h, "B1", {"t": "t0", "r": "r1", "p1": "1", "z": "z1"})
    send(p, h, "B2", {"t": "t0", "r": "r2", "p2": "2", "z": "z2"})
    send(p, h, "Act", {"t": "t0", "p1": "1", "p2": "2", "q": "qc"}, deliver=False)
    send(p, h, "CarryA", {"t": "t0", "r": "r1", "p1": "1", "q": "qa"})
    send(p, h, "CarryC", {"t": "t0", "r": "r2", "q": "qc"})
    return h


def join_keys() -> Run:
    p = protocol("JoinKeys")
    h = start(p)
    send(p, h, "U", {"u": "u0"})
    send(p, h, "V", {"v": "v0"})
    return h


def cart(lines: int, added: int = 0) -> Run:
    """A cart with *lines* quoted lines, the first *added* of them added."""
    p = protocol("Cart")
    h = start(p)
    send(p, h, "create", {"ID": "c1"})
    for i in range(lines):
        send(p, h, "quote", {"ID": "c1", "lineID": f"l{i}", "item": f"i{i}", "price": f"{i + 1}.00"})
    for i in range(added):
        send(p, h, "add", {"ID": "c1", "lineID": f"l{i}", "item": f"i{i}", "price": f"{i + 1}.00", "qty": 1})
    return h


def nil_shared() -> Run:
    p = protocol("NilShared")
    h = start(p)
    send(p, h, "Open", {"id": "i1"})
    send(p, h, "Decide", {"id": "i1", "p": "p1"})
    return h


def done_stuck(*, second_round: bool = True, w: str = "delivered") -> Run:
    """DoneStuck (draft appendix F): a second round begun, then ``w``
    told, delivered or left in flight, or not sent at all."""
    p = protocol("DoneStuck")
    h = start(p)
    send(p, h, "Open", {"id": "i1"})
    send(p, h, "A", {"id": "i1", "r": "r1"})
    send(p, h, "Bm", {"id": "i1", "r": "r1", "s": "s1", "v": "v1"})
    if second_round:
        send(p, h, "A", {"id": "i1", "r": "r2"})
    if w != "unsent":
        send(p, h, "W", {"id": "i1", "w": "w1"}, deliver=w == "delivered")
    return h


def _instances(h: History) -> list[list[Any]]:
    return [[s.message, dict(s.values)] for s in h.instances]


def _blockers(found: list[Blocker]) -> list[list[str]]:
    return [[b.parameter, str(b.reason)] for b in found]


def case(
    id: str, name: str, run: Run, question: dict[str, Any], answer: Any = None, note: str = "", source: str = ""
) -> dict[str, Any]:
    """One case; the answers of ``lookup_blockers`` and ``enabled_by_keys``
    are computed by the module's own functions."""
    p = protocol(name)
    ask = question["ask"]
    if ask == "lookup_blockers":
        candidate = Instance(*question["candidate"])
        answer = _blockers(blockers(p, run[question["role"]], candidate))
    elif ask == "enabled_by_keys":
        answer = [
            {"message": c.message, "inputs": dict(c.inputs), "outputs": list(c.outputs), "nils": list(c.nils)}
            for c in enabled_candidates(p, run[question["role"]], question["role"])
        ]
    out: dict[str, Any] = {"id": id, "protocol": name, "source": source, "note": note}
    out["histories"] = {role: _instances(h) for role, h in sorted(run.items())}
    initial = {role: dict(h.initial) for role, h in sorted(run.items()) if h.initial}
    if initial:
        out["initial"] = initial
    return out | {"question": question, "answer": answer}


def missing(*parameters: str) -> list[list[str]]:
    return [[p, str(Block.UNSATISFIED_INPUT)] for p in parameters]


def cases() -> list[dict[str, Any]]:
    """Every case, by the question asked."""
    out: list[dict[str, Any]] = []

    # 1. The index of a role's rows.
    out.append(case(
        "rows-seeded", "Seeded", seeded(), {"ask": "rows", "role": "a"},
        {"by_keys": [[{"id": "t1"}, [0]]], "carrying": [["id", [0]], ["q", [0]]],
         "with_value": [["id", [["t1", [0]]]], ["q", [["a", [0]]]]]},
        "the initial knowledge is row 0, a row of its own", "record 0038; R-13.2-1",
    ))
    out.append(case(
        "rows-samefacts-apart", "SameFacts", same_facts(False), {"ask": "rows", "role": "b"},
        {"by_keys": [[{"id": "t1", "r": "r2"}, [1]], [{"id": "t1", "r": "r1"}, [2, 3]]],
         "carrying": [["id", [1, 2, 3]], ["p", [2]], ["q", [1, 3]], ["r", [1, 2, 3]]],
         "with_value": [["id", [["t1", [1, 2, 3]]]], ["p", [["1", [2]]]], ["q", [["b", [1]], ["a", [3]]]],
                        ["r", [["r2", [1]], ["r1", [2, 3]]]]]},
        "rows by key tuple, by parameter, by parameter and value; no initial knowledge, so no row 0",
        "record 0038; the proofs, section 3",
    ))

    # 2. The exact lookup, against the module's blockers.
    lookups = [
        ("seeded-other-q", "Seeded", seeded(), "a", ["Test", {"id": "t1", "q": "b"}], missing("id", "q")),
        ("seeded-own", "Seeded", seeded(), "a", ["Test", {"id": "t1", "q": "a"}], []),
        ("twotellers-t", "TwoTellers", two_tellers(), "b", ["T", {"id": "t1", "p": "1", "q": "b"}], missing("p")),
        ("twotellers-t-a", "TwoTellers", two_tellers(), "b", ["T", {"id": "t1", "p": "1", "q": "a"}], []),
        ("samefacts-together-t", "SameFacts", same_facts(True), "b", ["T", {"id": "t1", "p": "1", "q": "b"}],
         missing("p")),
        ("samefacts-apart-t", "SameFacts", same_facts(False), "b", ["T", {"id": "t1", "p": "1", "q": "b"}], []),
        ("samefacts-together-avoid", "SameFacts", same_facts(True), "b", ["Avoid", {"id": "t1", "q": "b"}], []),
        ("hiddentellers-t", "HiddenTellers", hidden_tellers(), "d", ["T", {"t": "t0", "p1": "1", "q": "qc"}],
         missing("p1")),
        ("joinkeys-both", "JoinKeys", join_keys(), "b", ["Both", {"u": "u0", "v": "v0"}], []),
        ("cart-quote-minted-known", "Cart", cart(1), "seller",
         ["quote", {"ID": "c1", "lineID": "l0", "item": "i9", "price": "9.00"}],
         [["lineID", str(Block.UNEXPECTED_OUTPUT)], ["item", str(Block.UNEXPECTED_OUTPUT)],
          ["price", str(Block.UNEXPECTED_OUTPUT)]]),
        ("cart-quote-minted-new", "Cart", cart(1), "seller", ["quote", {"ID": "c1"}], []),
        ("nilshared-decide-again", "NilShared", nil_shared(), "b", ["Decide", {"id": "i1"}],
         [["p", str(Block.UNEXPECTED_OUTPUT)]]),
    ]
    for id, name, run, role, candidate, proved in lookups:
        c = case(f"lookup-{id}", name, run, {"ask": "lookup_blockers", "role": role, "candidate": candidate},
                 source="the proofs, sections 1 and 3; R-14.3-1")
        assert c["answer"] == proved, (id, c["answer"], proved)
        out.append(c)

    # 3. The enabled query by keys first, against the module's enabled_candidates.
    queries = [
        ("seeded", "Seeded", seeded(), "a"),
        ("twotellers", "TwoTellers", two_tellers(), "b"),
        ("samefacts-together", "SameFacts", same_facts(True), "b"),
        ("samefacts-apart", "SameFacts", same_facts(False), "b"),
        ("hiddentellers-d", "HiddenTellers", hidden_tellers(), "d"),
        ("joinkeys", "JoinKeys", join_keys(), "b"),
        ("cart-buyer", "Cart", cart(3, 1), "buyer"),
        ("cart-seller", "Cart", cart(3, 1), "seller"),
    ]
    for id, name, run, role in queries:
        out.append(case(f"enabled-{id}", name, run, {"ask": "enabled_by_keys", "role": role},
                        source="the proofs, section 5; R-14.3-1, R-14.4-1"))
    t = [c["inputs"] for c in out if c["id"] == "enabled-samefacts-apart" for c in c["answer"] if c["message"] == "T"]
    assert {i["q"] for i in t} == {"a", "b"}, t  # the proofs, section 5: one key enables both
    t = [c["inputs"] for c in out if c["id"] == "enabled-joinkeys" for c in c["answer"]]
    assert t == [{"u": "u0", "v": "v0"}], t  # the keys from two rows

    # 4. The candidate a submission names.
    out.append(case(
        "named-twotellers-fits", "TwoTellers", two_tellers(),
        {"ask": "named_candidate", "role": "b", "message": "T", "key_scope": {"id": "t1"}, "outputs": {"z": "z1"}},
        {"fits": {"id": "t1", "p": "1", "q": "a", "z": "z1"}},
        "q has two values in the rows that fit, a and b; only q = a is enabled, so that is the one",
    ))
    out.append(case(
        "named-samefacts-many", "SameFacts", same_facts(False),
        {"ask": "named_candidate", "role": "b", "message": "T", "key_scope": {"id": "t1"}, "outputs": {"z": "z1"}},
        {"many": [{"id": "t1", "p": "1", "q": "b", "z": "z1"}, {"id": "t1", "p": "1", "q": "a", "z": "z1"}]},
        "in Apart one key enables two candidates: refused, both named, q = b first as b's rows first carry it",
    ))
    out.append(case(
        "named-seeded-unknown", "Seeded", seeded(),
        {"ask": "named_candidate", "role": "a", "message": "Test", "key_scope": {"id": "t2"}, "outputs": {}},
        {"none": {"tried": [], "unknown": ["q"]}},
        "no row fits id = t2, so q has no value to look up",
    ))
    out.append(case(
        "named-seeded-fits", "Seeded", seeded(),
        {"ask": "named_candidate", "role": "a", "message": "Test", "key_scope": {"id": "t1"}, "outputs": {}},
        {"fits": {"id": "t1", "q": "a"}},
        "q is looked up in the initial knowledge",
    ))
    out.append(case(
        "named-cart-add-again", "Cart", cart(2, 1),
        {"ask": "named_candidate", "role": "buyer", "message": "add", "key_scope": {"ID": "c1", "lineID": "l0"},
         "outputs": {"qty": 2}},
        {"none": {"tried": [[{"ID": "c1", "lineID": "l0", "item": "i0", "qty": 2, "price": "1.00"},
                             [["qty", "UnexpectedOutput"]]]], "unknown": []}},
        "the line is added already: qty is known",
    ))
    out.append(case(
        "named-cart-quote-minted", "Cart", cart(1),
        {"ask": "named_candidate", "role": "seller", "message": "quote", "key_scope": {"ID": "c1"},
         "outputs": {"lineID": "l0", "item": "i9", "price": "9.00"}},
        {"none": {"tried": [[{"ID": "c1", "lineID": "l0", "item": "i9", "price": "9.00"},
                             [["lineID", "UnexpectedOutput"], ["item", "UnexpectedOutput"],
                              ["price", "UnexpectedOutput"]]]], "unknown": []}},
        "a minted key already known to its sender: it is not new",
    ))
    out.append(case(
        "named-cart-quote-new", "Cart", cart(1),
        {"ask": "named_candidate", "role": "seller", "message": "quote", "key_scope": {"ID": "c1"},
         "outputs": {"lineID": "l1", "item": "i1", "price": "2.00"}},
        {"fits": {"ID": "c1", "lineID": "l1", "item": "i1", "price": "2.00"}},
        "a new line",
    ))

    # 5. Selection from values.
    scope = {"ID": "c1", "lineID": "l1"}
    out.append(case(
        "select-cart-ambiguous", "Cart", cart(2, 1),
        {"ask": "select", "role": "buyer", "key_scope": scope, "values": {"qty": 3}},
        {"ambiguous": [{"message": "add", "inputs": {"ID": "c1", "lineID": "l1", "item": "i1", "price": "2.00"}},
                       {"message": "remove", "inputs": {"ID": "c1", "lineID": "l1"}}]},
        "remove binds nothing, so any values satisfy it; priority never picks", "engine.select_message",
    ))
    out.append(case(
        "select-cart-unique", "Cart", cart(2, 1),
        {"ask": "select", "role": "buyer", "key_scope": scope, "values": {}},
        {"unique": {"message": "remove", "inputs": {"ID": "c1", "lineID": "l1"}, "out_values": {}}},
        "without qty only remove is satisfied", "engine.select_message",
    ))
    out.append(case(
        "select-cart-added-line", "Cart", cart(2, 1),
        {"ask": "select", "role": "buyer", "key_scope": {"ID": "c1", "lineID": "l0"}, "values": {"qty": 3}},
        {"unique": {"message": "remove", "inputs": {"ID": "c1", "lineID": "l0"}, "out_values": {}}},
        "line l0 is added: add is not enabled there", "engine.select_message",
    ))
    out.append(case(
        "select-cart-none", "Cart", cart(2, 1),
        {"ask": "select", "role": "buyer", "key_scope": {"ID": "c1"}, "values": {}},
        {"none": [{"message": "discard", "inputs": {"ID": "c1"}, "missing": ["finalize"], "nil_present": []}]},
        "settle takes sum, which the buyer does not know; discard lacks finalize", "engine.select_message",
    ))
    out.append(case(
        "select-nilshared-nil", "NilShared", nil_shared(),
        {"ask": "select", "role": "a", "key_scope": {"id": "i1"}, "values": {"g": "g1", "p": "p1"}},
        {"none": [{"message": "Skip", "inputs": {"id": "i1"}, "missing": [], "nil_present": ["p"]}]},
        "Skip is enabled for a, and the values supply its nil p", "engine.select_message",
    ))
    out.append(case(
        "select-samefacts-two-of-one", "SameFacts", same_facts(False),
        {"ask": "select", "role": "b", "key_scope": {"id": "t1"}, "values": {"z": "z1"}},
        {"ambiguous": [{"message": "T", "inputs": {"id": "t1", "p": "1", "q": "b"}},
                       {"message": "T", "inputs": {"id": "t1", "p": "1", "q": "a"}}]},
        "two candidates of one message at one scope; Avoid is not enabled, p is known with either q",
        "engine.select_message; the proofs, section 5",
    ))

    # 6. Stuck (R-9.10-3).
    task = {"id": "i1"}
    out.append(case(
        "stuck-donestuck", "DoneStuck", done_stuck(), {"ask": "is_stuck", "task": task}, True,
        "the draft's DoneStuck: w told after the second round began; nothing is enabled and it is not done",
        "R-9.10-3; draft appendix F",
    ))
    out.append(case(
        "stuck-donestuck-in-flight", "DoneStuck", done_stuck(w="in flight"), {"ask": "is_stuck", "task": task},
        False, "W is not received", "R-9.10-3",
    ))
    out.append(case(
        "stuck-donestuck-enabled", "DoneStuck", done_stuck(w="unsent"), {"ask": "is_stuck", "task": task},
        False, "b may still answer the second round", "R-9.10-3",
    ))
    out.append(case(
        "stuck-donestuck-done", "DoneStuck", done_stuck(second_round=False), {"ask": "is_stuck", "task": task},
        False, "done is never stuck", "R-9.10-3, R-9.10-4",
    ))

    # 7. A role's view at a key scope.
    out.append(case(
        "view-samefacts-apart-task", "SameFacts", same_facts(False),
        {"ask": "view", "role": "b", "key_scope": {"id": "t1"}},
        [[{"id": "t1", "r": "r2"}, "id", "t1"], [{"id": "t1", "r": "r2"}, "q", "b"], [{"id": "t1", "r": "r2"}, "r", "r2"],
         [{"id": "t1", "r": "r1"}, "id", "t1"], [{"id": "t1", "r": "r1"}, "p", "1"], [{"id": "t1", "r": "r1"}, "r", "r1"],
         [{"id": "t1", "r": "r1"}, "q", "a"]],
        "two values of q, each with the key tuple of its row", "record 0038",
    ))
    out.append(case(
        "view-samefacts-apart-round", "SameFacts", same_facts(False),
        {"ask": "view", "role": "b", "key_scope": {"id": "t1", "r": "r1"}},
        [[{"id": "t1", "r": "r1"}, "id", "t1"], [{"id": "t1", "r": "r1"}, "p", "1"], [{"id": "t1", "r": "r1"}, "r", "r1"],
         [{"id": "t1", "r": "r1"}, "q", "a"]],
        "round r2's row does not agree with the scope on r", "record 0038",
    ))
    out.append(case(
        "view-hiddentellers-d", "HiddenTellers", hidden_tellers(),
        {"ask": "view", "role": "d", "key_scope": {"t": "t0", "r": "r2"}},
        [[{"t": "t0"}, "t", "t0"], [{"r": "r2", "t": "t0"}, "q", "qc"], [{"r": "r2", "t": "t0"}, "r", "r2"],
         [{"r": "r2", "t": "t0"}, "t", "t0"]],
        "the initial knowledge first, then round r2's row", "record 0038",
    ))
    out.append(case(
        "view-seeded-other", "Seeded", seeded(), {"ask": "view", "role": "a", "key_scope": {"id": "t2"}}, [],
        "no row agrees with id = t2", "record 0038",
    ))

    # 8. The words of a refusal.
    words = [
        ("unsatisfied", "Seeded", "Test", {"id": "t1"}, {"block": ["q", "UnsatisfiedInput"]},
         'UnsatisfiedInput: Test from a in Seeded at {id: "t1"}: the in parameter q is not known for the message '
         "(R-14.3-1)"),
        ("output", "Cart", "add", {"ID": "c1", "lineID": "l0"}, {"block": ["qty", "UnexpectedOutput"]},
         'UnexpectedOutput: add from buyer in Cart at {ID: "c1", lineID: "l0"}: the out parameter qty is already '
         "known for the message (R-14.3-1)"),
        ("nil", "NilShared", "Skip", {"id": "i1"}, {"block": ["p", "UnexpectedNil"]},
         'UnexpectedNil: Skip from a in NilShared at {id: "i1"}: the nil parameter p is known for the message '
         "(R-14.3-1)"),
        ("inconsistent", "SameFacts", "Forward", {"id": "t1", "r": "r1"}, {"refused": ["Inconsistent", "QOnly"]},
         'Inconsistent: Forward from b in SameFacts at {id: "t1", r: "r1"}: the instance is inconsistent with the '
         "role's QOnly messages (R-13.4-3)"),
        ("inconsistent-initial", "Seeded", "Test", {"id": "t1"}, {"refused": ["Inconsistent", "initial knowledge"]},
         'Inconsistent: Test from a in Seeded at {id: "t1"}: the instance is inconsistent with the role\'s initial '
         "knowledge (R-13.4-3)"),
        ("missing", "Cart", "add", {"ID": "c1", "lineID": "l0"}, {"refused": ["MissingValue", "qty"]},
         'MissingValue: add from buyer in Cart at {ID: "c1", lineID: "l0"}: the parameter qty has no value '
         "(R-13.4-2)"),
        ("unknown", "Cart", "refund", {"ID": "c1"}, {"refused": ["UnknownMessage", "refund"]},
         "UnknownMessage: protocol Cart has no message refund (R-13.4-2)"),
    ]
    for id, name, message, key_scope, reason, text in words:
        out.append(case(
            f"words-{id}", name, {}, {"ask": "refusal_words", "message": message, "key_scope": key_scope,
                                       "reason": reason},
            text, "the same words on both planes", "draft section 27, R-27-1",
        ))
    return out


def write() -> None:
    """Write :data:`VECTOR`."""
    out = {"spec": SPEC, "protocols": PROTOCOLS, "cases": cases()}
    VECTOR.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    write()
