"""The verifier's report and what apply does with it (record 0017; issue 103,
step 6), over the shared vectors.

``vectors/report.json`` holds one case per protocol: the state limit and what
:func:`~spall.verify.report` gives, the two verdicts and the texts of
what refuses apply and of what it warns about.  The texts are made in
``flint-wire`` and are the same on both planes: the Rust plane reads the same
file (``crates/flint-wire/tests/report.rs``).  Regenerate after a deliberate
change::

    python tests/wire/test_report.py --write
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from spall import compile_charter
from spall.loader import load_protocol_file
from spall.models import Protocol
from spall.search import MAX_STATES
from spall.verify import Report, report, rounds_text

ROOT = Path(__file__).parents[2]
HERE = Path(__file__).parent / "vectors"
VECTORS = HERE / "report.json"

PROTOCOLS: dict[str, dict[str, str]] = {
    "ChainedRace": {"vector": "search.json"},
    "KnowledgeSpans": {"vector": "history.json"},
    "Claim": {"fixture": "tests/conformance/fixtures/stuck.charter", "name": "Claim"},
    "Negotiation": {"vector": "rounds.json"},
    "BoundedDevelopment": {"vector": "rounds.json"},
    "PingPongChain": {"fixture": "tests/wire/protocols/ping-pong-chain.charter", "name": "PingPongChain"},
    "Development": {"vector": "rounds.json"},
    "Cart": {"fixture": "tests/wire/fixtures/cart.charter", "name": "Cart"},
    "ReaderWithoutHome": {"fixture": "tests/wire/protocols/reader-without-home.charter", "name": "ReaderWithoutHome"},
    "Purchase": {"fixture": "tests/wire/fixtures/purchase.charter", "name": "Purchase"},
    "Refund": {"fixture": "tests/bspl/protocols/refund.charter", "name": "Refund"},
    "JoinByMint": {"vector": "safety.json"},
    "JoinByMintX": {"vector": "safety.json"},
    "TwoStarts": {"vector": "search.json"},
    "NegotiationRewritten": {"fixture": "tests/bspl/protocols/negotiation.bspl.yaml"},
    "BoundedDevelopmentRewritten": {"fixture": "specs/bounded-dev.bspl.yaml"},
    "LateRace": {"vector": "safety.json"},
    "NullableKey": {"vector": "liveness.json"},
    "Commerce": {"fixture": "tests/wire/fixtures/commerce.charter", "name": "Commerce"},
    "Joint": {"vector": "liveness.json"},
    "StopOther": {"vector": "rounds.json"},
    "ThreeLevels": {"vector": "rounds.json"},
    "TwoEntries": {"vector": "rounds.json"},
    "SiblingKeys": {"vector": "history.json"},
    "KindWithRounds": {"vector": "liveness.json"},
    "NeverMinted": {"vector": "chain_safety.json"},
    "Listing14": {"vector": "chains.json"},
    "RowBlocks": {"vector": "chain_liveness.json"},
    "DoneStuck": {"vector": "liveness.json"},
    "NestedFinite": {"vector": "safety.json"},
    "NewPrefix": {"vector": "chains.json"},
    "HiddenBad": {"vector": "chains.json"},
    "FiniteUnderTwo": {"vector": "chains.json"},
    "OutOfOrder": {"vector": "chain_safety.json"},
    "ByBound": {"vector": "one_child.json"},
    "Exact": {"vector": "one_child.json"},
    "Mixed": {"vector": "one_child.json"},
    "BothFinite": {"vector": "one_child.json"},
    "KillDeep": {"vector": "chain_liveness.json"},
    "DeepStop": {"vector": "one_child.json"},
    "FirstOnly": {"vector": "one_child.json"},
    "KillDeepReordered": {"vector": "liveness.json"},
    "HandedOver": {"vector": "liveness.json"},
    "Stranded": {"vector": "safety.json"},
}

CASES: list[dict[str, Any]] = [
    {"name": "ChainedRace", "protocol": "ChainedRace", "max_states": 20_000,
     "why": "Unsafe under LoST: refused with its run."},
    {"name": "KnowledgeSpans", "protocol": "KnowledgeSpans", "max_states": 20_000,
     "why": "Unsafe under LoST: refused with its run."},
    {"name": "Claim", "protocol": "Claim", "max_states": 20_000,
     "why": "An exact liveness failure: refused with its run, and by the guarded-choice check."},
    {"name": "Negotiation", "protocol": "Negotiation", "max_states": 20_000,
     "why": "Not live, by the bound (record 0019): refused with its run."},
    {"name": "BoundedDevelopment", "protocol": "BoundedDevelopment", "max_states": 20_000,
     "why": "Not live, by the bound, at a state with a round: refused with its run and what the round lacks."},
    {"name": "PingPongChain", "protocol": "PingPongChain", "max_states": 20_000,
     "why": "No number for its keys: both verdicts bounded, accepted with two warnings."},
    {"name": "Development", "protocol": "Development", "max_states": 5_000,
     "why": "Safe by the constraints; Close is sent by the Reviewer, who learns the task only through a round, so "
            "one round does not decide liveness and the walk stops at its budget: accepted with one warning."},
    {"name": "Cart", "protocol": "Cart", "max_states": 20_000,
     "why": "Safe, and live by the bound on rounds (record 0019): nothing refused, nothing warned."},
    {"name": "ReaderWithoutHome", "protocol": "ReaderWithoutHome", "max_states": 20_000,
     "why": "Record 0013 broken: the key-integrity error refuses, and both verdicts are bounded with no search."},
    {"name": "Purchase", "protocol": "Purchase", "max_states": 20_000,
     "why": "Safe and live: nothing refused, nothing warned."},
    {"name": "Budget", "protocol": "Refund", "max_states": 10,
     "why": "The budget at its smallest: safety by the constraints stops at it, so liveness is not asked: both "
            "bounded."},
    {"name": "JoinByMint", "protocol": "JoinByMint", "max_states": 20_000,
     "why": "Two roles mint r under one binding of t (record 0018): refused with the run to the second mint."},
    {"name": "JoinByMintX", "protocol": "JoinByMintX", "max_states": 20_000,
     "why": "JoinByMint with out x on both: the mint conflict on r is met first."},
    {"name": "TwoStarts", "protocol": "TwoStarts", "max_states": 20_000,
     "why": "Two entry messages of different roles mint id (record 0018): refused with the run."},
    {"name": "NegotiationRewritten", "protocol": "NegotiationRewritten", "max_states": 20_000,
     "why": "Negotiation as its file has it: Accept and Counter share outcome, so a round can complete: live."},
    {"name": "BoundedDevelopmentRewritten", "protocol": "BoundedDevelopmentRewritten", "max_states": 20_000,
     "why": "BoundedDevelopment as its file has it: issue and revision are nilable, so a round accepted directly "
            "is complete: live."},
    {"name": "LateRace", "protocol": "LateRace", "max_states": 20_000,
     "why": "A dead end at one round, a conflict at two: unsafe, and liveness bounded, not safe. Refused by the "
            "safety text; no liveness text is among them."},
    {"name": "NullableKey", "protocol": "NullableKey", "max_states": 20_000,
     "why": "A round key of a record type whose one field is optional has two values (R-6.3-1): the null round's "
            "Finish is blocked for good. Not live, exact: refused with its run."},
    {"name": "OneEnactmentBudget", "protocol": "Commerce", "max_states": 10,
     "why": "The sets of the one enactment stop at their budget: accepted with their budget warning."},
    {"name": "Joint", "protocol": "Joint", "max_states": 20_000,
     "why": "No round can change what the task may send, so one round decides (record 0021): not live, by the bound, "
            "refused with its run and the reason the one round is enough."},
    {"name": "StopOther", "protocol": "StopOther", "max_states": 1_000,
     "why": "A round can change what the task may send, so the walk over histories decides (record 0021): not live, "
            "by the bound, refused with its run of two rounds (record 0019's confirmation)."},
    {"name": "WalkBudget", "protocol": "StopOther", "max_states": 500,
     "why": "The walk over histories stops at its budget: accepted with its budget warning."},
    {"name": "SearchBudget", "protocol": "KindWithRounds", "max_states": 50,
     "why": "Not covered (a key minted under a round of one of two kinds under the task, a shape left argued), so "
            "the search decides both verdicts, and stops at its budget: accepted with the search's budget warnings."},
    {"name": "OneRoundBudget", "protocol": "Cart", "max_states": 60,
     "why": "The sets of one round stop at their budget: accepted with their budget warning."},
    {"name": "NoTask", "protocol": "TwoEntries", "max_states": 20_000,
     "why": "No message carries the entry keys id and other together, and they are not @external: no task can "
            "exist (record 0022). Not live, exact, with the empty run: refused."},
    {"name": "SiblingKeys", "protocol": "SiblingKeys", "max_states": 20_000,
     "why": "The shape of BSPL's Listing 14: no message carries the whole key, and the joins inside the task are its "
            "enactments (record 0022). Two kinds of round, covered (record 0025): safe and live, nothing refused, "
            "nothing warned."},
    {"name": "Listing14", "protocol": "Listing14", "max_states": 20_000,
     "why": "BSPL's Listing 14 with its id supplied (record 0025): counts of zero, decided from one quote and one "
            "accept; safe and live, nothing refused, nothing warned."},
    {"name": "RowBlocks", "protocol": "RowBlocks", "max_states": 20_000,
     "why": "Two kinds of round, one able to block the other for good (record 0025): not live by the bound, decided "
            "by the series, refused with its run and each kind's count."},
    {"name": "ArguedNumber", "protocol": "NeverMinted", "max_states": 20_000,
     "why": "A task key nothing binds: the basis stays argued, so the search's verdicts are bounded, argued number, "
            "beside the structural findings that refuse it."},
    {"name": "ThreeLevels", "protocol": "ThreeLevels", "max_states": 20_000,
     "why": "A chain (record 0024), covered: unsafe from one round with two steps, refused with its run; liveness not "
            "asked."},
    {"name": "ThreeLevelsBudget", "protocol": "ThreeLevels", "max_states": 100,
     "why": "The safety series of a chain stops at its budget at its first point: accepted with two budget warnings."},
    {"name": "DoneStuck", "protocol": "DoneStuck", "max_states": 50_000,
     "why": "A chain decided from one child of each parent: not live, exact, refused with its run."},
    {"name": "NestedFinite", "protocol": "NestedFinite", "max_states": 50_000,
     "why": "A Boolean key under two parents: safe; not live by the bound, decided by the series, refused with its "
            "run and each level's count."},
    {"name": "NewPrefix", "protocol": "NewPrefix", "max_states": 50_000,
     "why": "A chain live from one child of each parent: nothing refused, nothing warned."},
    {"name": "HiddenBad", "protocol": "HiddenBad", "max_states": 50_000,
     "why": "Not live by the bound from one child of each parent: refused with its run."},
    {"name": "FiniteUnderTwo", "protocol": "FiniteUnderTwo", "max_states": 50_000,
     "why": "A finite key under two parents, live: nothing refused, nothing warned."},
    {"name": "OutOfOrder", "protocol": "OutOfOrder", "max_states": 50_000,
     "why": "A chain declared out of depth order, safe and live: nothing refused, nothing warned."},
    {"name": "ByBound", "protocol": "ByBound", "max_states": 50_000,
     "why": "Not live by the bound from one child of each parent, at a state with no round: refused with its run."},
    {"name": "Exact", "protocol": "Exact", "max_states": 50_000,
     "why": "Not live, exact, at the rows' exhaustion: refused with its run."},
    {"name": "Mixed", "protocol": "Mixed", "max_states": 50_000,
     "why": "Not live, exact, the six-send terminal: refused with its run."},
    {"name": "BothFinite", "protocol": "BothFinite", "max_states": 50_000,
     "why": "Not live, exact, both Boolean levels exhausted: refused with its run."},
    {"name": "KillDeep", "protocol": "KillDeep", "max_states": 50_000,
     "why": "One child of the task fails, so the series decides: not live by the bound, refused with its run and "
            "each level's count."},
    {"name": "DeepStop", "protocol": "DeepStop", "max_states": 50_000,
     "why": "No level certified, the series decides: not live by the bound, refused with its run."},
    {"name": "FirstOnly", "protocol": "FirstOnly", "max_states": 50_000,
     "why": "Live from one child of the task and the full numbers below it: nothing refused, nothing warned."},
    {"name": "ChainBudget", "protocol": "DeepStop", "max_states": 1_000,
     "why": "The series of a chain stops at its budget of sets: accepted with its liveness budget warning."},
    {"name": "KindsBudget", "protocol": "SiblingKeys", "max_states": 20,
     "why": "The series of two kinds of round (record 0025) stops at its budget of sets: accepted with its liveness "
            "budget warning, which names each kind's count."},
    {"name": "KillDeepReordered", "protocol": "KillDeepReordered", "max_states": 50_000,
     "why": "KillDeep with its keys declared q, r, t: the text names each count with its key, q before r."},
    {"name": "HandedOver", "protocol": "HandedOver", "max_states": 50_000,
     "why": "The series decides at a point below the walk handed over from one child of the task: the text names "
            "the point that decided, 1 of r and 2 of q, and not the most of each level, 1 and 3."},
    {"name": "Stranded", "protocol": "Stranded", "max_states": 20_000,
     "why": "An @external key and an @external value read inside a round (record 0042): every role holds the value "
            "from the creation, so safe and live: nothing refused, nothing warned."},
]


WORDS: list[dict[str, Any]] = [
    {"counts": [], "keys": [], "text": "the one enactment"},
    {"counts": [0], "keys": ["r"], "text": "0 rounds"},
    {"counts": [1], "keys": ["r"], "text": "1 round"},
    {"counts": [2], "keys": ["r"], "text": "2 rounds"},
    {"counts": [2, 3], "keys": ["r", "q"], "text": "2 of r and 3 of q under each parent"},
    {"counts": [1, 2, 3], "keys": ["a", "b", "c"], "text": "1 of a, 2 of b and 3 of c under each parent"},
]
"""A count for each round key in words (issue 114, step 5): none, one, more."""


def _protocol(name: str) -> Protocol:
    spec = PROTOCOLS[name]
    if "vector" in spec:
        spec = json.loads((HERE / spec["vector"]).read_text())["protocols"][name]
    if "fixture" in spec and not spec["fixture"].endswith(".charter"):
        return load_protocol_file(ROOT / spec["fixture"])
    if "fixture" in spec:
        return compile_charter((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return compile_charter("\n".join(spec["charter"]) + "\n")[name]


def _expect(r: Report) -> dict[str, Any]:
    return {
        "round_keys": list(r.round_keys),
        "safety": [str(r.safety.verdict), None if r.safety.reason is None else str(r.safety.reason)],
        "liveness": [
            str(r.liveness.verdict),
            None if r.liveness.rests is None else str(r.liveness.rests),
            None if r.liveness.reason is None else str(r.liveness.reason),
        ],
        "refusals": list(r.refusals),
        "warnings": list(r.warnings),
    }


def build_vectors() -> dict[str, Any]:
    return {
        "spec": (
            "The verifier's report (record 0017; issue 103, step 6), read by spall.verify.report and "
            "flint_wire::verify::report. Each case names a protocol and the state limit of each search, and gives "
            "the safety verdict as [verdict, reason], the liveness verdict as [verdict, rests, reason], what refuses "
            "apply (the structural error findings, an unsafe verdict, a not live verdict, whichever it rests on) and what "
            "apply accepts with a warning (a bounded verdict), each as the text both planes give. A run is "
            "its steps joined by ' > ', each step its move, its message and its key binding, each value its "
            "canonical JSON. 'round_keys' are the protocol's keys other than its entry keys, in its order of keys; "
            "every number of rounds of a verdict is a count for each of them. 'words' gives a list of counts with "
            "its round keys and the words for it, the same on both planes, in the CLI and in the Studio "
            "(spall.verify.rounds_text): none, one round key, and more."
        ),
        "protocols": PROTOCOLS,
        "words": WORDS,
        "cases": [{**case, "expect": _expect(report(_protocol(case["protocol"]), max_states=case["max_states"]))}
                  for case in CASES],
    }


VECTOR = json.loads(VECTORS.read_text())


@pytest.mark.parametrize("case", VECTOR["cases"], ids=[c["name"] for c in VECTOR["cases"]])
def test_report(case: dict[str, Any]) -> None:
    assert _expect(report(_protocol(case["protocol"]), max_states=case["max_states"])) == case["expect"]


def test_the_vector_names_its_cases() -> None:
    assert [{k: v for k, v in c.items() if k != "expect"} for c in VECTOR["cases"]] == CASES
    assert VECTOR["protocols"] == PROTOCOLS


@pytest.mark.parametrize("case", WORDS, ids=[c["text"] for c in WORDS])
def test_the_words_for_the_counts(case: dict[str, Any]) -> None:
    assert rounds_text(case["counts"], case["keys"]) == case["text"]


def test_the_words_name_every_count() -> None:
    assert VECTOR["words"] == WORDS
    with pytest.raises(ValueError, match="2 counts for the 1 round keys r"):
        rounds_text([1, 2], ["r"])


def test_the_budget_of_a_deployment() -> None:
    """Every caller in a deployment passes it; record 0017 sets it from step
    4's measurement of ``Development`` (35,962 states at four rounds)."""
    assert MAX_STATES == 50_000


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_report.py --write")
    VECTORS.write_text(json.dumps(build_vectors(), indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {VECTORS}")
