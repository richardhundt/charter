"""The runtime's questions over one role's rows (records 0014 and 0038;
issue 150, step 2 of ``plans/engine-to-lost.md``).

``vectors/history_rows.json``, written by ``history_rows.py``, holds the
cases; the Rust plane reads the same file (``crates/flint-wire/tests/
history_rows.rs``).  Nothing covered these functions before: they are new,
and nothing calls them yet.

Beside the vector, on this plane only, the fast forms are held equal to the
module's own: on every role's history a search reaches for the protocols of
``vectors/history.json`` and the first generated ones, under
:data:`MAX_STATES`, :func:`lookup_blockers` gives :func:`blockers`'s list for
every candidate formed from the values the history carries (with a value it
does not carry, and with a concrete value for each key the message mints),
and :func:`enabled_by_keys` gives :func:`enabled_candidates`'s list.
"""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path
from typing import Any

import pytest

from spall import compile_charter
from spall.history import (
    Ambiguous,
    Blocker,
    Block,
    Candidate,
    Fits,
    History,
    Instance,
    ManyFit,
    NoneEnabled,
    NoneFits,
    Refusal,
    Refused,
    Rows,
    Unique,
    blockers,
    enabled_by_keys,
    enabled_candidates,
    is_stuck,
    lookup_blockers,
    named_candidate,
    refusal_words,
    select,
    view,
)
from spall.models import Designation, Protocol
from spall.search import _Search
from spall.synthetic import synthetic_value

from tests.wire.checks import vector_protocol
from tests.wire.generated import SEEDS, charter

HERE = Path(__file__).parent
VECTORS = json.loads((HERE / "vectors" / "history_rows.json").read_text())

MAX_STATES = 1_000
"""States a search walks for one protocol at most."""

GENERATED = 10
"""How many of the generated protocols' seeds are walked."""


def _protocol(name: str) -> Protocol:
    return vector_protocol(name, VECTORS["protocols"][name])


def _histories(case: dict[str, Any]) -> dict[str, History]:
    initial = case.get("initial", {})
    return {
        role: History(tuple(Instance(m, v) for m, v in instances), initial.get(role, {}))
        for role, instances in case["histories"].items()
    }


def _blockers(found: list[Blocker] | tuple[Blocker, ...]) -> list[list[str]]:
    return [[b.parameter, str(b.reason)] for b in found]


def _rows(rows: Rows) -> dict[str, Any]:
    return {
        "by_keys": [[binding, ids] for binding, ids in rows.by_keys.values()],
        "carrying": [[p, rows.carrying[p]] for p in sorted(rows.carrying)],
        "with_value": [[p, [[v, ids] for v, ids in rows.with_value[p].values()]] for p in sorted(rows.with_value)],
    }


def _answer(case: dict[str, Any]) -> Any:
    protocol = _protocol(case["protocol"])
    histories = _histories(case)
    q = case["question"]
    rows = Rows.of(protocol, histories.get(q.get("role", ""), History()))  # empty for the words
    match q["ask"]:
        case "rows":
            return _rows(rows)
        case "lookup_blockers":
            return _blockers(lookup_blockers(protocol, rows, Instance(*q["candidate"])))
        case "enabled_by_keys":
            return [
                {"message": c.message, "inputs": dict(c.inputs), "outputs": list(c.outputs), "nils": list(c.nils)}
                for c in enabled_by_keys(protocol, rows, q["role"])
            ]
        case "named_candidate":
            match named_candidate(protocol, rows, q["message"], q["key_scope"], q["outputs"]):
                case Fits(instance):
                    return {"fits": dict(instance.values)}
                case ManyFit(instances):
                    return {"many": [dict(i.values) for i in instances]}
                case NoneFits(tried, unknown):
                    return {"none": {"tried": [[dict(i.values), _blockers(b)] for i, b in tried], "unknown": list(unknown)}}
        case "select":
            match select(protocol, rows, q["role"], q["key_scope"], q["values"]):
                case Unique(c, out_values):
                    return {"unique": {"message": c.message, "inputs": dict(c.inputs), "out_values": dict(out_values)}}
                case Ambiguous(candidates):
                    return {"ambiguous": [{"message": c.message, "inputs": dict(c.inputs)} for c in candidates]}
                case NoneEnabled(unmet):
                    return {"none": [
                        {"message": u.message, "inputs": dict(u.inputs), "missing": list(u.missing),
                         "nil_present": list(u.nil_present)}
                        for u in unmet
                    ]}
        case "is_stuck":
            return is_stuck(protocol, histories, q["task"])
        case "view":
            return [[dict(s.keys), s.parameter, s.value] for s in view(protocol, rows, q["key_scope"])]
        case "refusal_words":
            raw = q["reason"]
            if "block" in raw:
                reason: Blocker | Refused = Blocker(raw["block"][0], Block(raw["block"][1]))
            else:
                reason = Refused(Refusal(raw["refused"][0]), raw["refused"][1])
            return refusal_words(protocol, q["message"], q["key_scope"], reason)
    raise AssertionError(f"unknown question {q['ask']!r}")


@pytest.mark.parametrize("case", VECTORS["cases"], ids=[c["id"] for c in VECTORS["cases"]])
def test_case(case: dict[str, Any]) -> None:
    assert _answer(case) == case["answer"]


def test_every_question_and_witness_is_covered() -> None:
    """Each of the step's eight questions, and the proof reader's witnesses
    (both histories of ``SameFacts``)."""
    asks = {c["question"]["ask"] for c in VECTORS["cases"]}
    assert asks == {
        "rows", "lookup_blockers", "enabled_by_keys", "named_candidate", "select", "is_stuck", "view",
        "refusal_words",
    }
    named = {c["protocol"] for c in VECTORS["cases"]}
    assert {"Seeded", "SameFacts", "TwoTellers", "HiddenTellers", "JoinKeys"} <= named
    ids = {c["id"] for c in VECTORS["cases"]}
    assert {"lookup-samefacts-together-t", "lookup-samefacts-apart-t"} <= ids


def test_the_index_is_extended_one_instance_at_a_time() -> None:
    """Built from a prefix and extended with the rest, the index is the one
    built from the whole history, on every history of the vector."""
    for case in VECTORS["cases"]:
        protocol = _protocol(case["protocol"])
        for history in _histories(case).values():
            for cut in range(len(history.instances) + 1):
                rows = Rows.of(protocol, History(history.instances[:cut], history.initial))
                for s in history.instances[cut:]:
                    rows.add(s)
                assert rows == Rows.of(protocol, history)


def test_a_task_not_in_the_vector_fails_loud() -> None:
    case = next(c for c in VECTORS["cases"] if c["id"] == "stuck-donestuck")
    with pytest.raises(ValueError, match="is not a task of the vector"):
        is_stuck(_protocol("DoneStuck"), _histories(case), {"id": "i9"})


def _walked() -> list[tuple[str, Protocol]]:
    specs = json.loads((HERE / "vectors" / "history.json").read_text())["protocols"]
    found = [(name, vector_protocol(name, spec)) for name, spec in specs.items()]
    return found + [(f"seed {seed}", compile_charter(charter(seed))["G"]) for seed in SEEDS[:GENERATED]]


def _probes(protocol: Protocol, rows: Rows, role: str) -> list[Instance]:
    """Every candidate of *role* formed from the values its rows carry of
    each ``in`` parameter and one value they do not carry; each also with a
    concrete value for every key it mints."""
    keys = {p.name for p in protocol.key_params}
    types = {p.name: p.datatype for p in protocol.parameters}
    found: list[Instance] = []
    for m in protocol.messages:
        if m.sender != role:
            continue
        ins = [mp.name for mp in m.parameters if mp.is_ is Designation.IN]
        minted = {mp.name: synthetic_value(types[mp.name], mp.name, 0)
                  for mp in m.parameters if mp.is_ is Designation.OUT and mp.name in keys}
        choices = []
        for p in ins:
            seen = rows.values_of(p)
            other = synthetic_value(types[p], p, 7)
            choices.append([*seen, *([other] if other not in seen else [])])
        for values in product(*choices):
            given = dict(zip(ins, values, strict=True))
            found.append(Instance(m.name, given))
            if minted:
                found.append(Instance(m.name, given | minted))
    return found


@pytest.mark.parametrize(("name", "protocol"), _walked(), ids=lambda x: x if isinstance(x, str) else "")
def test_the_fast_forms_are_the_modules_rules(name: str, protocol: Protocol) -> None:
    """On every role's history the search reaches (two rounds, at most
    :data:`MAX_STATES` states), the exact lookup gives :func:`blockers`'s
    list and the query by keys :func:`enabled_candidates`'s, in order."""
    walk = _Search(protocol, 2, MAX_STATES, False, False)
    walk.run()
    seen: set[tuple[str, frozenset[int]]] = set()
    for held, _flight in walk.order:
        histories = walk._histories(held)
        for role, local in zip(walk.roles, held, strict=True):
            if (role, local) in seen:
                continue
            seen.add((role, local))
            history = histories[role]
            rows = Rows.of(protocol, history)
            expected: list[Candidate] = enabled_candidates(protocol, history, role)
            assert enabled_by_keys(protocol, rows, role) == expected, f"{name}: {role} at {history}"
            for candidate in _probes(protocol, rows, role):
                assert lookup_blockers(protocol, rows, candidate) == blockers(protocol, history, candidate), (
                    f"{name}: {role} at {history}: {candidate}"
                )
