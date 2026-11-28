"""LoST's rules over each role's history (records 0014 to 0016; issue 103,
step 1), and tasks with their joined enactments (record 0022), over the
shared vectors.

``vectors/history.json`` holds one case per question: a protocol (charter
text, or a fixture), the instances in each role's history with its initial
knowledge, a question for :mod:`flint.verifier.history`, and the answer the 0.4
draft gives.  The answers are written from the draft, not computed, so this
file only reads them.  The Rust plane reads the same file
(``crates/flint-wire/tests/history.rs``).
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from flint.ail import Charters
from flint.verifier.history import (
    History,
    Instance,
    Refused,
    agrees,
    blockers,
    enabled_candidates,
    enactments,
    give,
    insert,
    is_done,
    known_for,
    never_together,
    tasks,
    unbound_parameters,
    unextended,
)
from flint.model.protocol import Protocol

ROOT = Path(__file__).parents[2]
VECTORS = json.loads((Path(__file__).parent / "vectors" / "history.json").read_text())


@cache
def _protocol(name: str) -> Protocol:
    spec = VECTORS["protocols"][name]
    if "vector" in spec:
        spec = json.loads((Path(__file__).parent / "vectors" / spec["vector"]).read_text())["protocols"][name]
    if "fixture" in spec:
        return Charters().compile((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return Charters().compile("\n".join(spec["charter"]) + "\n")[name]


def _instance(raw: list[Any]) -> Instance:
    message, values = raw
    return Instance(message, values)


def _histories(case: dict[str, Any]) -> dict[str, History]:
    initial = case.get("initial", {})
    return {
        role: History(tuple(_instance(i) for i in instances), initial.get(role, {}))
        for role, instances in case["histories"].items()
    }


def _sorted_candidates(found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(found, key=lambda c: (c["message"], json.dumps(c["inputs"], sort_keys=True)))


def _answer(case: dict[str, Any]) -> Any:
    protocol = _protocol(case["protocol"])
    histories = _histories(case)
    q = case["question"]
    match q["ask"]:
        case "agrees":
            return agrees(protocol, _instance(q["s"]), _instance(q["t"]))
        case "known_for":
            return known_for(protocol, histories[q["role"]], _instance(q["candidate"]), q["parameter"])
        case "blockers":
            return [[b.parameter, str(b.reason)] for b in blockers(protocol, histories[q["role"]], _instance(q["candidate"]))]
        case "enabled_candidates":
            return _sorted_candidates([
                {"message": c.message, "inputs": dict(c.inputs), "outputs": list(c.outputs), "nils": list(c.nils)}
                for c in enabled_candidates(protocol, histories[q["role"]], q["role"])
            ])
        case "insert":
            history = histories[q["role"]]
            try:
                after = insert(protocol, history, _instance(q["instance"]))
            except Refused as refused:
                return {"refused": str(refused.code), "detail": refused.detail}
            if after == history:
                return {"duplicate": True}
            assert after.instances == (*history.instances, _instance(q["instance"]))
            return {"inserted": True}
        case "give":
            history = histories[q["role"]]
            try:
                after = give(protocol, history, q["initial"])
            except Refused as refused:
                return {"refused": str(refused.code), "detail": refused.detail}
            if after == history:
                return {"duplicate": True}
            assert after.instances == history.instances and after.initial == q["initial"]
            return {"given": True}
        case "unbound_parameters":
            return unbound_parameters(protocol, histories, q["enactment"])
        case "is_done":
            return is_done(protocol, histories, q.get("task"))
        case "tasks":
            return tasks(protocol, histories)
        case "enactments":
            return enactments(protocol, histories, q.get("task"))
        case "unextended":
            return unextended(protocol, histories, q.get("task"))
        case "never_together":
            return list(never_together(protocol))
        case other:
            raise AssertionError(f"unknown question {other!r}")


@pytest.mark.parametrize("case", VECTORS["cases"], ids=[c["id"] for c in VECTORS["cases"]])
def test_case(case: dict[str, Any]) -> None:
    expected = case["answer"]
    if case["question"]["ask"] == "enabled_candidates":
        expected = _sorted_candidates(expected)
    assert _answer(case) == expected


def test_every_named_example_is_covered() -> None:
    """The examples the brief and record 0014's confirmation name."""
    named = {c["protocol"] for c in VECTORS["cases"]}
    assert {
        "NilShared", "SiblingEnable", "NilMinter", "KnowledgeSpans", "SenderInsert", "ChainedRace", "Race",
        "InFlightRace", "InFlightNil", "InsuranceClaims", "BuyerOrSellerOffer", "PingPongChain", "PingPongRounds",
        "Cart", "DoneStuck", "KeyKnowledge",
    } <= named
    asks = {c["question"]["ask"] for c in VECTORS["cases"]}
    assert asks == {
        "agrees", "known_for", "blockers", "enabled_candidates", "insert", "unbound_parameters", "is_done", "tasks",
        "enactments", "unextended", "never_together", "give",
    }
    assert {"SiblingKeys", "EntryGrid", "TwoEntries", "PairPartial", "Sib", "Grid", "Seed39", "Seed60"} <= named


def test_a_task_not_in_the_vector_fails_loud() -> None:
    """Asking for a binding of the entry keys that is no task of the vector
    is a defect of the caller (record 0022)."""
    case = next(c for c in VECTORS["cases"] if c["id"] == "entrygrid-tasks")
    with pytest.raises(ValueError, match="is not a task of the vector"):
        is_done(_protocol("EntryGrid"), _histories(case), {"x": "x3", "y": "y1"})


def test_the_query_records_nothing() -> None:
    """R-14.6-1: asking changes no history."""
    case = next(c for c in VECTORS["cases"] if c["id"] == "nilshared-candidates-a")
    histories = _histories(case)
    before = dict(histories)
    enabled_candidates(_protocol("NilShared"), histories["a"], "a")
    assert histories == before


def test_a_candidate_is_an_instance_of_its_message() -> None:
    """A value for a parameter the message does not carry, or a candidate
    without an ``in`` value, is not a candidate (R-4.8-4): it fails loud."""
    protocol = _protocol("NilShared")
    history = History((Instance("Open", {"id": "i1"}),))
    with pytest.raises(ValueError, match="does not carry"):
        blockers(protocol, history, Instance("Skip", {"id": "i1", "p": "p1"}))
    with pytest.raises(ValueError, match="no value for the in parameters"):
        blockers(protocol, history, Instance("Skip", {}))
    with pytest.raises(ValueError, match="does not carry"):
        insert(protocol, history, Instance("Skip", {"id": "i1", "p": "p1", "g": "g1"}))


def test_the_core_reads_the_protocol_model_and_nothing_else() -> None:
    """No engine, tuple space or verifier; no store, transport, signing or
    clock (record 0010).  Beside the model it reads the model's key
    integrity, for the place of a parameter (``flint.model.integrity``), and
    the one equality of values (``flint.model.values``), which itself imports
    nothing of the package."""
    source = (ROOT / "src/flint/verifier/history.py").read_text()
    imports = [line for line in source.splitlines() if line.startswith(("import ", "from "))]
    assert [line for line in imports if line.startswith(("from flint", "import flint", "from ."))] == [
        "from flint.model.integrity import KeyIntegrity",
        "from flint.model.models import Adornment, MessageDefinition",
        "from flint.model.protocol import Protocol",
        "from flint.model.values import among, same_value",
    ]
    assert all(line.split()[1] in {"__future__", "collections.abc", "dataclasses", "enum", "itertools", "typing",
                                   "flint.model.integrity", "flint.model.models", "flint.model.protocol", "flint.model.values"}
               for line in imports)
    values = (ROOT / "src/flint/model/values.py").read_text()
    assert not [line for line in values.splitlines() if line.startswith(("from .", "from flint", "import flint"))]
