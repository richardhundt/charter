"""Messages that share a non-key parameter share its key (record 0013).

``safety:key_integrity``: one home per non-key parameter, carried by every
message that mentions it (LoST, section III-C).  The shared vectors
(``tests/wire/vectors/verify_key_integrity.json``) hold the message and the
context for each way of breaking the rule and for the permissive reading;
the Rust plane reads them in ``crates/flint-wire/tests/verify.rs``.
Regenerate after a deliberate change::

    python tests/wire/test_key_integrity.py --write
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from flint.ail import compile_charter
from flint.verifier.verify import check_safety, verify

ROOT = Path(__file__).parents[2]
VECTORS = ROOT / "tests/wire/vectors/verify_key_integrity.json"

CASES = [
    ("two-homes", "TwoProducers", "tests/wire/protocols/two-producers.charter",
     "Top binds x under the task and Sub under a round: two homes"),
    ("reader-without-home", "ReaderWithoutHome", "tests/wire/protocols/reader-without-home.charter",
     "Report reads a round's verdict carrying only the task's key"),
    ("nil-without-home", "NilWithoutHome", "tests/wire/protocols/nil-without-home.charter",
     "Close declares a round's verdict nil carrying only the task's key"),
    ("reader-with-home", "ReaderWithHome", "tests/wire/protocols/reader-with-home.charter",
     "the permissive reading: a round's message reads a task-level fact, carrying the task's key"),
]


def build_vectors() -> dict[str, Any]:
    cases = []
    for case_id, name, fixture, note in CASES:
        protocol = compile_charter((ROOT / fixture).read_text())[name]
        found = [
            {"message": v.message, "context": v.context}
            for v in check_safety(protocol) if v.check == "safety:key_integrity"
        ]
        cases.append({"id": case_id, "note": note, "protocol": {"name": name, "fixture": fixture}, "key_integrity": found})
    return {
        "spec": "safety:key_integrity (record 0013, LoST III-C): every message binding a non-key parameter out "
                "has the same keys (its home), and every message mentioning it (in, out or nil) carries them",
        "cases": cases,
    }


def test_vectors_are_current() -> None:
    assert json.loads(VECTORS.read_text()) == build_vectors()


def test_each_way_of_breaking_the_rule_is_an_error_and_the_permissive_reading_passes() -> None:
    cases = {c["id"]: c for c in json.loads(VECTORS.read_text())["cases"]}
    [two] = cases["two-homes"]["key_integrity"]
    assert two["context"] == {
        "parameter": "x",
        "homes": [{"keys": ["id"], "messages": ["Top"]}, {"keys": ["id", "r"], "messages": ["Sub"]}],
    }
    [reader] = cases["reader-without-home"]["key_integrity"]
    assert reader["message"] == (
        "Message 'Report' mentions 'verdict' (in) carrying the keys ['taskId'], not its home "
        "['round', 'taskId'], the keys 'Decide' binds it under"
    )
    [nil] = cases["nil-without-home"]["key_integrity"]
    assert nil["context"]["adornment"] == "nil"
    assert cases["reader-with-home"]["key_integrity"] == []


def test_every_violation_is_an_error() -> None:
    for _, name, fixture, _ in CASES:
        protocol = compile_charter((ROOT / fixture).read_text())[name]
        assert {v.severity.value for v in verify(protocol) if v.check == "safety:key_integrity"} <= {"error"}


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_key_integrity.py --write")
    VECTORS.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {VECTORS}")
