"""Eight one-rule countermodels on the typed CellRules fixture.

Evaluate every numbered predicate, including those after the failing one.
Assumes the common object/list fields exist, as they do in every witness.
Run with the research checkout's src directory on PYTHONPATH.
"""
from pathlib import Path
import signal

from charter.ail import Charters
from charter.model.identity import canonical_json
from charter.model.models import Adornment
from charter.model.names import code_units


def expired(*_):
    raise SystemExit("10-second limit")


signal.signal(signal.SIGALRM, expired)
signal.alarm(10)
p = Charters().compile(Path(__file__).with_name("rule-witness.charter").read_text())["CellRules"]
keys = {x.name for x in p.parameters if x.key}
entry_keys = set(p.entry_keys())
externals = {x.name for x in p.parameters if x.external}
messages = {m.name: m for m in p.messages}
carried = {name: {x.name for x in m.parameters if x.adornment != Adornment.NIL}
           for name, m in messages.items()}
home = {x.name: set(p.key_integrity().places[x.name]) for x in p.parameters
        if not x.key and not x.external}
seed = {"t": "T"}


def cell(k=None, vals=None, names=(), **extra):
    return {"keys": k or {}, "values": vals or {}, "messages": list(names), **extra}


def broken(header, cells):
    out = {}
    out[15] = set(header) == (entry_keys - externals if cells else set())
    out[16] = all(set(c) == {"keys", "values", "messages"} and isinstance(c["keys"], dict)
                  and isinstance(c["values"], dict) and isinstance(c["messages"], list) for c in cells)
    slots = [(name, c) for c in cells for name in c["messages"]]
    out[17] = all(name in messages and set(c["keys"]) == (carried[name] & keys) - entry_keys
                  for name, c in slots)
    out[18] = all(v in home and set(c["keys"]) == home[v] - entry_keys
                  for c in cells for v in c["values"])
    out[19] = all(c["values"] or c["messages"] for c in cells)

    # In the C-17 witness an extra key is present. Decode the keys of the
    # actual schema only. All other witnesses have well-placed message names.
    def keymap(name, c):
        available = {**seed, **header, **c["keys"]}
        return {k: available[k] for k in carried[name] & keys}

    def projection(stored, wanted, binding):
        return set(stored) == wanted and all(k in binding and
               canonical_json(stored[k]) == canonical_json(binding[k]) for k in wanted)

    out[20] = all(any(v in other["values"] and projection(other["keys"], home[v] - entry_keys, keymap(name, c))
                      for other in cells) for name, c in slots for v in carried[name] & home.keys())
    out[21] = all(any(v in carried[name] and projection(c["keys"], set(c["keys"]), keymap(name, other))
                      for name, other in slots) for c in cells for v in c["values"])
    def ordered(seq):
        return all(a < b for a, b in zip(seq, seq[1:]))

    out[22] = ordered([(len(c["keys"]), code_units(canonical_json(c["keys"]).decode())) for c in cells])
    out[22] &= all(ordered([code_units(name) for name in c["messages"]]) for c in cells)
    return [n for n, ok in out.items() if not ok]


witnesses = [
    (15, {"r": "R"}, []),
    (16, {}, [cell(names=["X"], extra=0)]),
    (17, {}, [cell({"r": "R"}, names=["X"])]),
    (18, {}, [cell(vals={"p": "P"}), cell({"r":"R"}, {"p":"P"}, ["Leaf"])]),
    (19, {}, [cell()]),
    (20, {}, [cell(names=["Root"])]),
    (21, {}, [cell(vals={"p":"P"}, names=["X"])]),
    (22, {}, [cell(names=["X","X"])]),
]
assert len(witnesses) == 8
for n, header, cells in witnesses:
    violations = broken(header, cells)
    assert violations == [n], (n, violations)
    print(f"C-{n}: the other seven predicates all hold.")
