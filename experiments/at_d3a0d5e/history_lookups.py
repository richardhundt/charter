"""Compare issue 150's two lookups with the Python rules. Run with _venv/bin/python -B."""

from collections import Counter
from itertools import product
import json
from pathlib import Path
import signal
import sys

if __name__ == "__main__":
    signal.alarm(50)

from charter.verifier.history import (
    Block,
    Blocker,
    Candidate,
    Instance,
    _agrees,
    _check_candidate,
    blockers,
    enabled_candidates,
)
from charter.model.models import Adornment as D


def carried(history):
    return ([history.initial] if history.initial else []) + [row.values for row in history.instances]


def compatible(rows, keys, message, values):
    take = [p.name for p in message.parameters if p.name in keys and p.adornment != D.NIL]
    return [row for row in rows if all(
        k not in row or (k in values and row[k] == values[k]) for k in take
    )]


def options(rows, parameter):
    found = []
    for row in rows:
        if parameter in row and row[parameter] not in found:
            found.append(row[parameter])
    return found


def as_blockers(message, known):
    reasons = {D.IN: Block.UNSATISFIED_INPUT, D.OUT: Block.UNEXPECTED_OUTPUT, D.NIL: Block.UNEXPECTED_NIL}
    return [Blocker(p.name, reasons[p.adornment]) for p in message.parameters if (p.name in known) != (p.adornment == D.IN)]


def answers(protocol, history, candidate):
    message = next(m for m in protocol.messages if m.name == candidate.message)
    _check_candidate(message, candidate)
    keys = {p.name for p in protocol.key_parameters()}
    eligible = compatible(carried(history), keys, message, candidate.values)
    exact_rows = [row for row in eligible if _agrees(protocol, row, candidate)]
    one = {p.name for p in message.parameters if any(p.name in row for row in exact_rows)}
    two = {p.name for p in message.parameters if any(
        p.name in row and (p.adornment != D.IN or row[p.name] == candidate.values[p.name]) for row in eligible
    )}
    return blockers(protocol, history, candidate), as_blockers(message, one), as_blockers(message, two)


def key_first(protocol, history, role):
    rows = carried(history)
    keys = {p.name for p in protocol.key_parameters()}
    found = []
    for m in protocol.messages:
        if m.sender != role:
            continue
        ins = [p.name for p in m.parameters if p.adornment == D.IN]
        taken = [k for k in ins if k in keys]
        others = [q for q in ins if q not in keys]
        outputs = tuple(p.name for p in m.parameters if p.adornment == D.OUT)
        nils = tuple(p.name for p in m.parameters if p.adornment == D.NIL)
        for coordinates in product(*(options(rows, k) for k in taken)):
            key_values = dict(zip(taken, coordinates, strict=True))
            eligible = compatible(rows, keys, m, key_values)
            for rest in product(*(options(eligible, q) for q in others)):
                values = key_values | dict(zip(others, rest, strict=True))
                candidate = Instance(m.name, values)
                witnesses = [row for row in eligible if _agrees(protocol, row, candidate)]
                known = {p.name for p in m.parameters if any(p.name in row for row in witnesses)}
                if not as_blockers(m, known):
                    found.append(Candidate(m.name, values, outputs, nils))
    return found


def compare(protocol, role, history, tally):
    from charter.verifier.synthetic import synthetic_value

    expected = enabled_candidates(protocol, history, role)
    actual = key_first(protocol, history, role)
    assert len(expected) == len(actual) and all(c in actual for c in expected), (expected, actual)
    rows = carried(history)
    keys = {p.name for p in protocol.key_parameters()}
    types = {p.name: p.type for p in protocol.parameters}
    for m in protocol.messages:
        if m.sender != role:
            continue
        ins = [p.name for p in m.parameters if p.adornment == D.IN]
        others = [p for p in ins if p not in keys]
        minted = [p.name for p in m.parameters if p.adornment == D.OUT and p.name in keys]
        # Include caller-supplied, possibly wrong inputs. Also probe concrete out keys.
        choices = []
        for p in ins:
            observed = options(rows, p)
            alternative = synthetic_value(types[p], p, 7)
            choices.append(observed + ([alternative] if alternative not in observed else []))
        for coordinates in product(*choices):
            values = dict(zip(ins, coordinates, strict=True))
            probes = [values]
            if minted:
                probes.append(values | {p: synthetic_value(types[p], p, 0) for p in minted})
            for supplied in probes:
                ref, one, two = answers(protocol, history, Instance(m.name, supplied))
                assert ref == one, (m.name, supplied, ref, one)
                tally["candidates"] += 1
                eligible = compatible(rows, keys, m, supplied)
                functional = all(len(options(eligible, q)) <= 1 for q in others)
                if functional:
                    assert bool(ref) == bool(two), (m.name, supplied, ref, two)
                tally["functional"] += functional
                tally["II list differences"] += ref != two
                tally["II Boolean differences"] += bool(ref) != bool(two)


def main():
    from charter.ail import Charters
    from charter.verifier.search import _Search

    wire_tests = Path(__file__).resolve().parents[1] / "tests/wire"
    sys.path.insert(0, str(wire_tests.parents[1]))
    from tests.wire.checks import vector_protocol
    from tests.wire.generated import SEEDS, charter

    fixtures = {
        "history": ["NilShared", "SenderInsert", "InFlightNil", "SiblingKeys", "EntryGrid", "ExternalKey", "Cart"],
        "chains": ["RelayRows", "FiniteUnderTwo"],
        "chain_safety": ["RelayStop"],
    }
    protocols = []
    for vector, names in fixtures.items():
        specs = json.loads((wire_tests / "vectors" / f"{vector}.json").read_text())["protocols"]
        protocols.extend((name, vector_protocol(name, specs[name])) for name in names)
    protocols.extend((f"seed {seed}", Charters().compile(charter(seed))["G"]) for seed in SEEDS[:10])
    tally = Counter()
    for name, protocol in protocols:
        walk = _Search(protocol, rounds=2, max_states=1_000, reduced=False, graph=False)
        result = walk.run()
        seen = set()
        for held, _flight in walk.order:
            histories = walk._histories(held)
            for role, local in zip(walk.roles, held, strict=True):
                if (role, local) not in seen:
                    compare(protocol, role, histories[role], tally)
                    seen.add((role, local))
        tally.update(states=result.states, histories=len(seen), finished=int(result.finished))
        print(name, result.states, "finished" if result.finished else "capped", flush=True)
    print(dict(tally))


if __name__ == "__main__":
    main()
