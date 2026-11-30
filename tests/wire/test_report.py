"""The verifier's report and what apply does with it (record 0017; issue 103,
step 6), over the shared vectors.

``vectors/report.json`` holds one case per protocol: the state limit and what
:func:`~flint.verifier.verify.report` gives, the safety verdict and the texts
of what refuses apply and of what it warns about.  Regenerate after a
deliberate change::

    python tests/wire/test_report.py --write

Until 2026-11-30 the report also gave the liveness verdict under LoST, and
many cases were written for its texts.  Each case stays, for the safety
verdict and the texts that remain.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from flint.ail import Charters
from flint.model.protocol import Protocol
from flint.verifier.search import MAX_STATES
from flint.verifier.verify import Report, report, rounds_text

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
    "Purchase": {"fixture": "tests/wire/fixtures/purchase.charter", "name": "Purchase"},
    "Refund": {"fixture": "tests/bspl/protocols/refund.charter", "name": "Refund"},
    "JoinByMint": {"vector": "safety.json"},
    "JoinByMintX": {"vector": "safety.json"},
    "TwoStarts": {"vector": "search.json"},
    "NegotiationRewritten": {"fixture": "tests/bspl/protocols/negotiation.charter", "name": "Negotiation"},
    "BoundedDevelopmentRewritten": {"fixture": "specs/bounded-dev.charter", "name": "BoundedDevelopment"},
    "LateRace": {"vector": "safety.json"},
    "NullableKey": {"vector": "liveness.json"},
    "Commerce": {"fixture": "tests/wire/fixtures/commerce.charter", "name": "Commerce"},
    "Joint": {"vector": "liveness.json"},
    "StopOther": {"vector": "rounds.json"},
    "ThreeLevels": {"vector": "rounds.json"},
    "TwoEntries": {"vector": "rounds.json"},
    "SiblingKeys": {"vector": "history.json"},
    "KindWithRounds": {"vector": "liveness.json"},
    "ThreeKinds": {"vector": "chain_safety.json"},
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
     "why": "Safe under LoST; refused by the guarded-choice check."},
    {"name": "Negotiation", "protocol": "Negotiation", "max_states": 20_000,
     "why": "Safe under LoST: nothing refused, nothing warned."},
    {"name": "BoundedDevelopment", "protocol": "BoundedDevelopment", "max_states": 20_000,
     "why": "Safe under LoST: nothing refused, nothing warned."},
    {"name": "PingPongChain", "protocol": "PingPongChain", "max_states": 20_000,
     "why": "No number for its keys: safety bounded, accepted with a warning."},
    {"name": "Development", "protocol": "Development", "max_states": 5_000,
     "why": "Safe by the constraints within 5,000 candidate supports: nothing refused, nothing warned."},
    {"name": "Cart", "protocol": "Cart", "max_states": 20_000,
     "why": "Safe: nothing refused, nothing warned."},
    {"name": "Purchase", "protocol": "Purchase", "max_states": 20_000,
     "why": "Safe: nothing refused, nothing warned."},
    {"name": "Budget", "protocol": "Refund", "max_states": 10,
     "why": "The budget at its smallest: safety by the constraints stops at it: bounded, accepted with a warning."},
    {"name": "JoinByMint", "protocol": "JoinByMint", "max_states": 20_000,
     "why": "Two roles mint r under one binding of t (record 0018): refused with the run to the second mint."},
    {"name": "JoinByMintX", "protocol": "JoinByMintX", "max_states": 20_000,
     "why": "JoinByMint with out x on both: the mint conflict on r is met first."},
    {"name": "TwoStarts", "protocol": "TwoStarts", "max_states": 20_000,
     "why": "Two entry messages of different roles mint id (record 0018): refused with the run."},
    {"name": "NegotiationRewritten", "protocol": "NegotiationRewritten", "max_states": 20_000,
     "why": "Negotiation as its file has it: safe, nothing refused, nothing warned."},
    {"name": "BoundedDevelopmentRewritten", "protocol": "BoundedDevelopmentRewritten", "max_states": 20_000,
     "why": "BoundedDevelopment as its file has it: safe, nothing refused, nothing warned."},
    {"name": "LateRace", "protocol": "LateRace", "max_states": 20_000,
     "why": "No conflict at one round, a conflict at two: unsafe, refused by the safety text."},
    {"name": "NullableKey", "protocol": "NullableKey", "max_states": 20_000,
     "why": "A round key of a struct type whose one field is optional has two values (R-6.3-1): safe, nothing "
            "refused, nothing warned."},
    {"name": "OneEnactmentBudget", "protocol": "Commerce", "max_states": 10,
     "why": "Safe by the constraints within a budget of 10: nothing refused, nothing warned."},
    {"name": "Joint", "protocol": "Joint", "max_states": 20_000,
     "why": "Safe: nothing refused, nothing warned."},
    {"name": "StopOther", "protocol": "StopOther", "max_states": 1_000,
     "why": "Safe by the constraints within a budget of 1,000: nothing refused, nothing warned."},
    {"name": "WalkBudget", "protocol": "StopOther", "max_states": 500,
     "why": "Safe by the constraints within a budget of 500: nothing refused, nothing warned."},
    {"name": "SearchBudget", "protocol": "KindWithRounds", "max_states": 50,
     "why": "Not covered (a key minted under a round of one of two kinds under the task, a shape left argued), so the "
            "search decides, and stops at its budget: accepted with the search's budget warning."},
    {"name": "OneRoundBudget", "protocol": "Cart", "max_states": 60,
     "why": "Safe by the constraints within a budget of 60: nothing refused, nothing warned."},
    {"name": "NoTask", "protocol": "TwoEntries", "max_states": 20_000,
     "why": "No message carries the entry keys id and other together, and they are not @external: a shape of keys "
            "with no number, so safety is bounded: accepted with a warning."},
    {"name": "SiblingKeys", "protocol": "SiblingKeys", "max_states": 20_000,
     "why": "The shape of BSPL's Listing 14: no message carries the whole key. Two kinds of round, covered (record "
            "0025): safe, nothing refused, nothing warned."},
    {"name": "Listing14", "protocol": "Listing14", "max_states": 20_000,
     "why": "BSPL's Listing 14 with its id supplied (record 0025): safe, nothing refused, nothing warned."},
    {"name": "RowBlocks", "protocol": "RowBlocks", "max_states": 20_000,
     "why": "Two kinds of round (record 0025): safe, nothing refused, nothing warned."},
    {"name": "ArguedNumber", "protocol": "ThreeKinds", "max_states": 20_000,
     "why": "Three kinds of round under one task, neither a chain nor two kinds: the basis stays argued, so the "
            "search's verdict is bounded, argued number."},
    {"name": "ThreeLevels", "protocol": "ThreeLevels", "max_states": 20_000,
     "why": "A chain (record 0024), covered: unsafe from one round with two steps, refused with its run."},
    {"name": "ThreeLevelsBudget", "protocol": "ThreeLevels", "max_states": 100,
     "why": "The safety series of a chain stops at its budget at its first point: accepted with a budget warning."},
    {"name": "DoneStuck", "protocol": "DoneStuck", "max_states": 50_000,
     "why": "A chain: safe, nothing refused, nothing warned."},
    {"name": "NestedFinite", "protocol": "NestedFinite", "max_states": 50_000,
     "why": "A Boolean key under two parents: safe, nothing refused, nothing warned."},
    {"name": "NewPrefix", "protocol": "NewPrefix", "max_states": 50_000,
     "why": "A chain: safe, nothing refused, nothing warned."},
    {"name": "HiddenBad", "protocol": "HiddenBad", "max_states": 50_000,
     "why": "A chain: safe, nothing refused, nothing warned."},
    {"name": "FiniteUnderTwo", "protocol": "FiniteUnderTwo", "max_states": 50_000,
     "why": "A finite key under two parents: safe, nothing refused, nothing warned."},
    {"name": "OutOfOrder", "protocol": "OutOfOrder", "max_states": 50_000,
     "why": "A chain declared out of depth order: safe, nothing refused, nothing warned."},
    {"name": "ByBound", "protocol": "ByBound", "max_states": 50_000,
     "why": "A chain: safe, nothing refused, nothing warned."},
    {"name": "Exact", "protocol": "Exact", "max_states": 50_000,
     "why": "A chain: safe, nothing refused, nothing warned."},
    {"name": "Mixed", "protocol": "Mixed", "max_states": 50_000,
     "why": "A chain: safe, nothing refused, nothing warned."},
    {"name": "BothFinite", "protocol": "BothFinite", "max_states": 50_000,
     "why": "A chain with two Boolean levels: safe, nothing refused, nothing warned."},
    {"name": "KillDeep", "protocol": "KillDeep", "max_states": 50_000,
     "why": "A chain: safe, nothing refused, nothing warned."},
    {"name": "DeepStop", "protocol": "DeepStop", "max_states": 50_000,
     "why": "A chain: safe, nothing refused, nothing warned."},
    {"name": "FirstOnly", "protocol": "FirstOnly", "max_states": 50_000,
     "why": "A chain: safe, nothing refused, nothing warned."},
    {"name": "ChainBudget", "protocol": "DeepStop", "max_states": 1_000,
     "why": "The safety series of a chain within a budget of 1,000: safe, nothing refused, nothing warned."},
    {"name": "KindsBudget", "protocol": "SiblingKeys", "max_states": 20,
     "why": "The safety series of two kinds of round (record 0025) within a budget of 20: safe, nothing refused, "
            "nothing warned."},
    {"name": "KillDeepReordered", "protocol": "KillDeepReordered", "max_states": 50_000,
     "why": "KillDeep with its keys declared q, r, t: safe, nothing refused, nothing warned."},
    {"name": "HandedOver", "protocol": "HandedOver", "max_states": 50_000,
     "why": "A chain: safe; refused by the structural findings on T4, T5 and M20."},
    {"name": "Stranded", "protocol": "Stranded", "max_states": 20_000,
     "why": "An @external key and an @external value read inside a round (record 0042): every role holds the value "
            "from the creation, so safe: nothing refused, nothing warned."},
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
    if "fixture" in spec:
        return Charters().compile((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return Charters().compile("\n".join(spec["charter"]) + "\n")[name]


def _expect(r: Report) -> dict[str, Any]:
    return {
        "round_keys": list(r.round_keys),
        "safety": [str(r.safety.verdict), None if r.safety.reason is None else str(r.safety.reason)],
        "refusals": list(r.refusals),
        "warnings": list(r.warnings),
    }


def build_vectors() -> dict[str, Any]:
    return {
        "spec": (
            "The verifier's report (record 0017; issue 103, step 6), read by flint.verifier.verify.report. Each case "
            "names a protocol and the state limit of each search, and gives the safety verdict as [verdict, reason], "
            "what refuses apply (the structural error findings, an unsafe verdict) and what apply accepts with a "
            "warning (a bounded verdict), each as its text. A run is its steps joined by ' > ', each step its move, "
            "its message and its key binding, each value its canonical JSON. 'round_keys' are the protocol's keys "
            "other than its entry keys, in its order of keys; every number of rounds of the verdict is a count for "
            "each of them. 'words' gives a list of counts with its round keys and the words for it "
            "(flint.verifier.verify.rounds_text): none, one round key, and more."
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
