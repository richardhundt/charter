"""The words of a safety verdict under LoST
(:mod:`flint.verifier.safety_text`), over a vector.

``vectors/safety_text.json`` holds one case per protocol and budget: the
safety verdict as [verdict, reason] and its text, none for *safe*.
Regenerate after a deliberate change::

    python tests/wire/test_safety_text.py --write

Until 2026-11-30 this was the test of the report borrowed from the platform
(``test_report.py``, ``vectors/report.json``): 48 cases, most of them written
for a liveness text or a structural finding.  The report went.  A case stays
when its verdict has a text (13), or when ``vectors/safety.json`` has no case
of its protocol (6).  The 29 others said "safe" of a protocol whose whole
safety verdict ``safety.json`` holds.

:data:`PROTOCOLS` is as it was, also where no case here names a protocol:
``test_search.py`` and ``test_safety.py`` read the protocols of this vector.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from flint.ail import Charters
from flint.model.protocol import Protocol
from flint.verifier.rounds import round_keys
from flint.verifier.safety_text import rounds_text, safety_text
from flint.verifier.search import MAX_STATES, safety_under_lost

ROOT = Path(__file__).parents[2]
HERE = Path(__file__).parent / "vectors"
VECTORS = HERE / "safety_text.json"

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
     "why": "Unsafe under LoST: the text has the run."},
    {"name": "KnowledgeSpans", "protocol": "KnowledgeSpans", "max_states": 20_000,
     "why": "Unsafe under LoST: the text has the run."},
    {"name": "Claim", "protocol": "Claim", "max_states": 20_000,
     "why": "Safe under LoST: no text."},
    {"name": "PingPongChain", "protocol": "PingPongChain", "max_states": 20_000,
     "why": "No number for its keys: bounded, and the text names the breach."},
    {"name": "Budget", "protocol": "Refund", "max_states": 10,
     "why": "The budget at its smallest: safety by the constraints stops at it: bounded, budget."},
    {"name": "JoinByMint", "protocol": "JoinByMint", "max_states": 20_000,
     "why": "Two roles mint r under one binding of t (record 0018): unsafe, with the run to the second mint."},
    {"name": "JoinByMintX", "protocol": "JoinByMintX", "max_states": 20_000,
     "why": "JoinByMint with out x on both: the mint conflict on r is met first."},
    {"name": "TwoStarts", "protocol": "TwoStarts", "max_states": 20_000,
     "why": "Two entry messages of different roles mint id (record 0018): unsafe, with the run."},
    {"name": "NegotiationRewritten", "protocol": "NegotiationRewritten", "max_states": 20_000,
     "why": "Negotiation as its file has it: safe, no text."},
    {"name": "BoundedDevelopmentRewritten", "protocol": "BoundedDevelopmentRewritten", "max_states": 20_000,
     "why": "BoundedDevelopment as its file has it: safe, no text."},
    {"name": "LateRace", "protocol": "LateRace", "max_states": 20_000,
     "why": "No conflict at one round, a conflict at two: unsafe, with the run."},
    {"name": "NullableKey", "protocol": "NullableKey", "max_states": 20_000,
     "why": "A round key of a struct type whose one field is optional has two values (R-6.3-1): safe, no text."},
    {"name": "OneEnactmentBudget", "protocol": "Commerce", "max_states": 10,
     "why": "Safe by the constraints within a budget of 10: no text."},
    {"name": "Joint", "protocol": "Joint", "max_states": 20_000,
     "why": "Safe: no text."},
    {"name": "SearchBudget", "protocol": "KindWithRounds", "max_states": 50,
     "why": "Not covered (a key minted under a round of one of two kinds under the task, a shape left argued), so the "
            "search decides, and stops at its budget: bounded, budget, in the search's words."},
    {"name": "NoTask", "protocol": "TwoEntries", "max_states": 20_000,
     "why": "No message carries the entry keys id and other together, and they are not @external: a shape of keys "
            "with no number: bounded, no number."},
    {"name": "ArguedNumber", "protocol": "ThreeKinds", "max_states": 20_000,
     "why": "Three kinds of round under one task, neither a chain nor two kinds: the basis stays argued: bounded, "
            "argued number."},
    {"name": "ThreeLevels", "protocol": "ThreeLevels", "max_states": 20_000,
     "why": "A chain (record 0024), covered: unsafe from one round with two steps, with the run."},
    {"name": "ThreeLevelsBudget", "protocol": "ThreeLevels", "max_states": 100,
     "why": "The safety series of a chain stops at its budget at its first point: bounded, budget."},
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


def _expect(protocol: Protocol, max_states: int) -> dict[str, Any]:
    """The round keys of *protocol*, its safety verdict under LoST at
    *max_states*, and the text of that verdict."""
    safety = safety_under_lost(protocol, max_states=max_states)
    keys = round_keys(protocol)
    return {
        "round_keys": list(keys),
        "safety": [str(safety.verdict), None if safety.reason is None else str(safety.reason)],
        "text": safety_text(safety, keys, max_states=max_states),
    }


def build_vectors() -> dict[str, Any]:
    return {
        "spec": (
            "The words of a safety verdict under LoST (flint.verifier.safety_text). Each case names a protocol and "
            "the state limit of each search, and gives the safety verdict as [verdict, reason] and its text, null for "
            "safe. A run is its steps joined by ' > ', each step its move, its message and its key binding, each "
            "value its canonical JSON. 'round_keys' are the protocol's keys other than its entry keys, in its order "
            "of keys; every number of rounds of the verdict is a count for each of them. 'words' gives a list of "
            "counts with its round keys and the words for it (rounds_text): none, one round key, and more. "
            "'protocols' also holds protocols that no case names: other tests read them here."
        ),
        "protocols": PROTOCOLS,
        "words": WORDS,
        "cases": [{**case, "expect": _expect(_protocol(case["protocol"]), case["max_states"])} for case in CASES],
    }


VECTOR = json.loads(VECTORS.read_text())


@pytest.mark.parametrize("case", VECTOR["cases"], ids=[c["name"] for c in VECTOR["cases"]])
def test_the_text(case: dict[str, Any]) -> None:
    assert _expect(_protocol(case["protocol"]), case["max_states"]) == case["expect"]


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
        sys.exit("usage: python tests/wire/test_safety_text.py --write")
    VECTORS.write_text(json.dumps(build_vectors(), indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {VECTORS}")
