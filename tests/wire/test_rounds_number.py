"""The number of rounds under LoST, from the protocol's text (issue 103, step
3), over the shared vectors.

``vectors/rounds.json`` holds one case per protocol with the whole result:
the key tree, every breach, each candidate pair kept or left out with its
way, the count, the numbers and the basis.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from charter.ail import Charters
from charter.model.protocol import Protocol
from charter.verifier.rounds import Basis, Breach, Rounds, rounds

ROOT = Path(__file__).parents[2]
VECTORS = json.loads((Path(__file__).parent / "vectors" / "rounds.json").read_text())
CASES = VECTORS["cases"]


@cache
def _protocol(name: str) -> Protocol:
    spec = VECTORS["protocols"][name]
    if "vector" in spec:
        spec = json.loads((Path(__file__).parent / "vectors" / spec["vector"]).read_text())["protocols"][name]
    if "fixture" in spec:
        return Charters().compile((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return Charters().compile("\n".join(spec["charter"]) + "\n")[name]


def _result(r: Rounds) -> dict[str, Any]:
    return {
        "entry": list(r.entry),
        "parent": {k: list(v) for k, v in sorted(r.parent.items())},
        "breaches": [[str(b.breach), b.subject, [list(g) for g in b.groups]] for b in r.breaches],
        "basis": str(r.basis),
        "keys": [
            {
                "key": c.key,
                "pairs": [[p.value, p.role, None if p.way is None else str(p.way)] for p in c.pairs],
                "count": c.count,
                "safety": c.safety,
                "liveness_search": c.liveness_search,
                "liveness_report": c.liveness_report,
            }
            for c in r.keys
        ],
    }


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_result(case: dict[str, Any]) -> None:
    assert _result(rounds(_protocol(case["protocol"]))) == case["expect"]


SAFETY = {
    "KeyKnowledge": 4, "Development": 4, "Planning": 2, "BoundedDevelopment": 1, "Negotiation": 1,
    "Burst": 1, "Cart": 1, "ReaderWithHome": 1, "StopOther": 5, "ThreeRounds": 6, "Relay": 7, "NilOrder": 6,
}


@pytest.mark.parametrize(("name", "number"), SAFETY.items())
def test_the_studys_numbers(name: str, number: int) -> None:
    """The study's table ("When the number is 1"), "Safety and liveness
    separately" and "Trying to break it", under LoST."""
    r = rounds(_protocol(name))
    assert r.basis is Basis.PROVED
    assert [c.safety for c in r.keys] == [number]


def test_finite_round_key() -> None:
    """``Finite`` (the study, "The number"): D = 2, so the search reaches
    1 + 2D = 5 rounds, and states are reported up to the key's four values."""
    (c,) = rounds(_protocol("Finite")).keys
    assert (c.count, c.safety, c.liveness_search, c.liveness_report) == (2, 3, 5, 4)


@pytest.mark.parametrize("name", ["Purchase", "Pair", "OneKeyEverywhere", "PairEverywhere", "MintedAbove"])
def test_not_needed_only_when_every_message_carries_every_key(name: str) -> None:
    r = rounds(_protocol(name))
    assert r.basis is Basis.NOT_NEEDED
    assert r.breaches == ()


@pytest.mark.parametrize("name", ["Outside", "OutsideGate", "OutsideSplitFinite"])
def test_an_outside_key_with_one_key_under_it_is_proved_with_a_count_of_zero(name: str) -> None:
    """Record 0023: every message carries both keys, the first ``@external``
    and the second minted under it: proved, the minted key counted, D = 0,
    for an unlimited and a single-valued type alike."""
    r = rounds(_protocol(name))
    assert r.basis is Basis.PROVED and r.breaches == ()
    [c] = r.keys
    assert (c.count, c.safety, c.liveness_search, c.liveness_report) == (0, 1, 1, 1)


@pytest.mark.parametrize(
    "name",
    [
        "Sib", "SibTwo", "Grid", "PingPongChain", "TwoParents", "UnderItself", "MiddleKeyLeftOut",
    ],
)
def test_no_number(name: str) -> None:
    r = rounds(_protocol(name))
    assert r.basis is Basis.NONE
    assert r.breaches
    assert r.keys == ()


def test_each_breach_has_a_case() -> None:
    """Each condition that the analysis names is broken by a protocol of
    the vectors."""
    found = {breach[0] for case in CASES for breach in case["expect"]["breaches"]}
    assert found == {str(breach) for breach in Breach}


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_a_number_is_for_one_entry_key(case: dict[str, Any]) -> None:
    """A protocol that gets a number has one entry key and a key minted
    under another.  The analysis has no branch for another shape: each
    message has each entry key (``MSG-9``), so two entry keys are a breach,
    and a protocol with entry keys only needs no number."""
    r = rounds(_protocol(case["protocol"]))
    if r.basis in (Basis.PROVED, Basis.ARGUED):
        assert len(r.entry) == 1
        assert len(r.keys) >= 1
    if r.basis is Basis.NONE:
        assert r.breaches


def test_the_module_reads_the_model_only() -> None:
    """No history, search, engine or verifier: only the model, and the size of
    a type from ``synthetic``."""
    source = (ROOT / "src/charter/verifier/rounds.py").read_text()
    imports = [line.split()[1] for line in source.splitlines() if line.startswith(("from charter", "import charter", "from ."))]
    assert imports == ["charter.model.models", "charter.model.protocol", "charter.verifier.synthetic"]
