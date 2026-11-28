"""Is a line, as a set of rows, rebuilt exactly from the state?

Run from the repo with _venv/bin/python -B experiments/slot_rebuild_checks.py.

The state is the seed, one value for each non-key parameter at its home, and
the occupied slots (a message name with the values of the keys it carries).
Key integrity is assumed; the strict key rule is not.  For every one-line run
of each protocol, at a small palette, this builds the state of the line,
rebuilds the rows from the state alone, and checks that they are the line's
rows and that every candidate is enabled on the rebuilt rows exactly when it
is on the line.  Written by Claude on 2026-11-24 for
docs/theory/slots-rebuild-proof-question.md; it proves nothing beyond the
lines it walks.  Bounded: 60 seconds, CAP lines a protocol.
"""
import json
import signal
from itertools import product
from pathlib import Path

from flint.ail import Charters
from flint.verifier.history import History, Instance, is_enabled
from flint.model.integrity import KeyIntegrity
from flint.model.models import Adornment
from flint.verifier.synthetic import synthetic_value
from fork_order_checks import STOP, LEARNED

CAP = 20_000
ROOT = Path(__file__).resolve().parents[1]


def check(protocol, sizes):
    assert not KeyIntegrity(protocol).violations, protocol.name
    keys = {p.name for p in protocol.key_parameters()}
    external = {p.name for p in protocol.parameters if p.external}
    domains = {p.name: [synthetic_value(p.type, p.name, i) for i in range(sizes.get(p.name, 1))] for p in protocol.parameters}
    seed = {name: domains[name][0] for name in external}
    messages = {m.name: m for m in protocol.messages}
    home = {p.name: frozenset(KeyIntegrity(protocol).place(p.name)) for p in protocol.parameters if p.name not in keys and p.name not in external}
    rows, ends, outputs = [], [], []
    for m in protocol.messages:
        carried = [a.name for a in m.parameters if a.adornment is not Adornment.NIL]
        for values in product(*(domains[n] for n in carried)):
            rows.append(Instance(m.name, dict(zip(carried, values, strict=True))))
            ends.append((m.sender, m.receiver))
            outputs.append({a.name for a in m.parameters if a.adornment is Adornment.OUT})
    rivals = [{j for j, u in enumerate(rows) if j != i and outputs[i] & outputs[j]
               and all(u.values[k] == t.values[k] for k in keys.intersection(u.values, t.values))} for i, t in enumerate(rows)]

    def views(line_rows):
        return {r.name: History(tuple(row for row, e in line_rows if r.name in e), seed) for r in protocol.roles}

    def state_of(line):
        slots = set()
        values = {}
        for i in line:
            t = rows[i]
            slots.add((t.message, tuple(sorted((k, v) for k, v in t.values.items() if k in keys))))
            for p in outputs[i] - keys:
                at = (p, tuple(sorted((k, t.values[k]) for k in home[p])))
                assert at not in values, "a second production on a line that has none"
                values[at] = t.values[p]
        return slots, values

    def rebuild(slots, values):
        out = []
        for name, key_tuple in slots:
            m, bound = messages[name], dict(key_tuple)
            row = dict(bound)
            for a in m.parameters:
                if a.adornment is Adornment.NIL or a.name in keys:
                    continue
                if a.name in external:
                    row[a.name] = seed[a.name]
                else:
                    assert home[a.name] <= bound.keys(), (name, a.name)   # key integrity: the home is carried
                    row[a.name] = values[(a.name, tuple(sorted((k, bound[k]) for k in home[a.name])))]
            out.append((Instance(name, row), (m.sender, m.receiver)))
        return out

    seen, queue, capped, with_lower_read = {frozenset()}, [frozenset()], False, 0
    while queue:
        line = queue.pop()
        slots, values = state_of(line)
        assert len(slots) == len(line), "two rows share a slot"
        original = [(rows[i], ends[i]) for i in sorted(line)]
        rebuilt = rebuild(slots, values)
        canon = lambda rs: sorted(json.dumps([r.message, sorted(r.values.items())], default=str) for r, _ in rs)
        assert canon(original) == canon(rebuilt), "the rebuilt rows are not the line"
        before, after = views(original), views(rebuilt)
        for i, t in enumerate(rows):
            if i in line:
                continue
            was = is_enabled(protocol, before[ends[i][0]], t)
            assert was == is_enabled(protocol, after[ends[i][0]], t), "enablement differs on the rebuilt rows"
            if not was or line & rivals[i]:
                continue
            longer = line | {i}
            if longer not in seen:
                if len(seen) >= CAP:
                    capped = True
                    continue
                seen.add(longer)
                queue.append(longer)
    return len(seen), capped


if __name__ == "__main__":
    signal.alarm(60)
    stop, = Charters().compile(STOP).values()
    learned, = Charters().compile(LEARNED).values()
    integrity = json.loads((ROOT / "tests/wire/vectors/verify_key_integrity.json").read_text())
    refund = Charters().compile((ROOT / "tests/bspl/protocols/refund.charter").read_text())["Refund"]
    for protocol, sizes in (
        (stop, {"r": 2, "ask": 2, "bid": 2, "counter": 2, "stop": 2}),
        (stop, {"id": 2, "r": 2, "bid": 2}),
        (learned, {"r": 2, "p": 2, "note": 2, "g": 2}),
        (refund, {}),
    ):
        lines, capped = check(protocol, sizes)
        print(f"{protocol.name} {sizes}: {lines} lines, each rebuilt exactly, enablement the same{' (stopped at the cap)' if capped else ''}")
