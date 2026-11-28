"""The search for one enactment under LoST, with messages in flight (issue
103, step 2), over the shared vectors.

``vectors/search.json`` holds one case per protocol: the round limit, the
state limit, and the whole outcome, the number of states included.  The Rust
plane reads the same file (``crates/flint-wire/tests/search.rs``), so both
planes reach the same states by the same runs.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.verifier.history import History, Instance, enabled_candidates, is_enabled
from flint.ail import load_protocol_file
from flint.model.protocol import Protocol
from flint.verifier.rounds import Basis, rounds
from flint.verifier.search import Move, Outcome, Step, _Search, search

ROOT = Path(__file__).parents[2]
VECTORS = json.loads((Path(__file__).parent / "vectors" / "search.json").read_text())
CASES = VECTORS["cases"]


@cache
def _protocol(name: str) -> Protocol:
    spec = VECTORS["protocols"][name]
    if "fixture" in spec:
        return compile_charter((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return compile_charter("\n".join(spec["charter"]) + "\n")[name]


def _instance(t: Instance) -> list[Any]:
    return [t.message, dict(t.values)]


def _step(s: Step) -> list[Any]:
    return [str(s.move), s.message, dict(s.keys)]


def _outcome(o: Outcome) -> dict[str, Any]:
    c = o.conflict
    return {
        "states": o.states,
        "finished": o.finished,
        "held_back": sorted(o.held_back),
        "sent": sorted(o.sent),
        "refusals": [
            [_step(r.step), r.role, str(r.code), r.detail, [_step(x) for x in r.run]] for r in o.refusals
        ],
        "conflict": None if c is None else {
            "parameter": c.parameter,
            "home": dict(c.home),
            "first": _instance(c.first),
            "second": _instance(c.second),
            "run": [_step(x) for x in c.run],
            "sender": c.sender,
        },
    }


def _inner(case: dict[str, Any]) -> bool:
    """Whether the case's protocol has an inner key, one round key under a
    proved number: only then does ``reduced`` change the search."""
    number = rounds(_protocol(case["protocol"]))
    return number.basis is Basis.PROVED and len(number.keys) == 1


@pytest.mark.parametrize(
    ("case", "reduced"),
    [
        pytest.param(c, reduced, id=f"{c['name']}-{reduced}")
        for c in CASES for reduced in ((True, False) if _inner(c) else (True,))
    ],
)
def test_outcome(case: dict[str, Any], reduced: bool) -> None:
    """Every case is one round, so treating rounds as one state under
    renaming (step 4) changes nothing: the same outcome and state count.
    The plain search is run only where there is an inner key; without one
    it is the reduced search."""
    found = search(_protocol(case["protocol"]), rounds=case["rounds"], max_states=case["max_states"], reduced=reduced)
    assert _outcome(found) == case["expect"]
    assert found.classes == found.states


@pytest.mark.parametrize("case", [c for c in CASES if "in_flight_at_conflict" in c], ids=lambda c: c["name"])
def test_in_flight_at_conflict(case: dict[str, Any]) -> None:
    run = search(
        _protocol(case["protocol"]), rounds=case["rounds"], max_states=case["max_states"], reduced=True
    ).conflict
    assert run is not None
    flight: list[str] = []
    for s in run.run[:-1]:
        if s.move is Move.SEND:
            flight.append(s.message)
        else:
            flight.remove(s.message)
    assert sorted(set(flight)) == case["in_flight_at_conflict"]


def test_no_verdict_from_a_search_the_guard_stopped() -> None:
    guard = next(c for c in CASES if c["name"] == "Guard")
    whole = next(c for c in CASES if c["name"] == guard["protocol"])
    assert not guard["expect"]["finished"]
    assert guard["expect"]["states"] == guard["max_states"] < whole["expect"]["states"]


@pytest.mark.parametrize(("rounds", "max_states"), [(0, 10), (1, 0)])
def test_limits_must_be_given(rounds: int, max_states: int) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        search(_protocol("Race"), rounds=rounds, max_states=max_states, reduced=True)


def test_the_search_reads_the_rules_from_history() -> None:
    """No engine, tuple space or verifier: the rules are ``history``'s, the
    number ``rounds``'s, and record 0013 ``integrity``'s; ``identity`` writes
    a value in the texts of a run, whose words are ``runs``'s; for a covered
    protocol both verdicts are the ``constraints``' (record 0021)."""
    source = (ROOT / "src/flint/verifier/search.py").read_text()
    imports = [line.split()[1] for line in source.splitlines() if line.startswith(("from flint", "import flint", "from ."))]
    assert imports == [
        "flint.verifier.history", "flint.model.identity", "flint.model.integrity", "flint.model.models", "flint.model.protocol",
        "flint.verifier.rounds", "flint.verifier.rounds", "flint.verifier.runs", "flint.verifier.constraints.autonomy",
        "flint.verifier.constraints.histories", "flint.verifier.constraints.machine", "flint.verifier.constraints.safety",
        "flint.verifier.constraints.sets", "flint.model.synthetic",
    ]


SEARCHED = ("search.json", "safety.json", "liveness.json", "report.json", "rounds.json", "history.json")
"""The vectors whose protocols :func:`test_every_send_is_enabled` searches."""


def _vector_protocols() -> list[tuple[str, Protocol]]:
    """Every protocol the vectors of :data:`SEARCHED` hold, each once, under
    the first vector that spells it out (one named by ``vector`` is read
    there)."""
    found: list[tuple[str, Protocol]] = []
    for vector in SEARCHED:
        for name, spec in json.loads((Path(__file__).parent / "vectors" / vector).read_text())["protocols"].items():
            if "vector" in spec:
                continue
            if "fixture" in spec and not spec["fixture"].endswith(".charter"):
                protocol = load_protocol_file(ROOT / spec["fixture"])
            elif "fixture" in spec:
                protocol = compile_charter((ROOT / spec["fixture"]).read_text())[spec["name"]]
            else:
                protocol = compile_charter("\n".join(spec["charter"]) + "\n")[name]
            if all(protocol != p for _, p in found):
                found.append((f"{vector}:{name}", protocol))
    return found


@pytest.mark.parametrize("rounds", [1, 2])
@pytest.mark.parametrize(("name", "protocol"), _vector_protocols(), ids=lambda x: x if isinstance(x, str) else "")
def test_every_send_is_enabled(name: str, protocol: Protocol, rounds: int) -> None:
    """Every instance a search sends, a conflicting send included, is enabled
    for its sender by ``history`` with the values the search supplies
    (R-14.3-1): a minted key's value is new to its sender.  Each state the
    search holds, up to 2,000, is expanded again with the search's own
    values."""
    s = _Search(protocol, rounds, 2_000, True, False)
    s.run()
    sender = {m.name: m.sender for m in protocol.messages}
    for held, _ in s.order:
        for r, role in enumerate(s.roles):
            history = History(tuple(s.instances[j] for j in sorted(held[r])), s.initial)
            for c in enabled_candidates(protocol, history, role):
                assert sender[c.message] == role
                values = s._values(c, held)
                if values is None:
                    continue
                t = Instance(c.message, values)
                if t not in history.instances:
                    assert is_enabled(protocol, history, t), f"{name}: {role} sends {t}, which it may not"
