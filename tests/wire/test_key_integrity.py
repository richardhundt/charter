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

import pytest

from flint.ail import Charters
from flint.engine import Engine, UnusableProtocol
from flint.model.integrity import KeyIntegrity, TwoHomes
from flint.model.protocol import Protocol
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
        protocol = Charters().compile((ROOT / fixture).read_text())[name]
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
        "homes": [{"keys": ["id", "r"], "messages": ["Sub"]}, {"keys": ["id"], "messages": ["Top"]}],
    }
    [reader] = cases["reader-without-home"]["key_integrity"]
    assert reader["message"] == (
        "Message 'Report' mentions 'verdict' (in) carrying the keys ['taskId'], not its home "
        "['round', 'taskId'], the keys 'Decide' binds it under"
    )
    [nil] = cases["nil-without-home"]["key_integrity"]
    assert nil["context"]["adornment"] == "nil"
    assert cases["reader-with-home"]["key_integrity"] == []


def _fixture(case_id: str) -> Protocol:
    [(name, fixture)] = [(name, fixture) for found, name, fixture, _ in CASES if found == case_id]
    return Charters().compile((ROOT / fixture).read_text())[name]


def test_a_parameter_with_one_home_has_it_as_its_place() -> None:
    """The permissive reading: ``brief`` belongs to the task and ``verdict``
    to a round.  Each list of keys is by name."""
    integrity = KeyIntegrity(_fixture("reader-with-home"))
    assert integrity.holds() and integrity.violations == []
    assert integrity.homes == {"brief": ["taskId"], "verdict": ["round", "taskId"]}
    assert integrity.places == integrity.homes
    assert integrity.place("verdict") == ["round", "taskId"]


def test_a_parameter_with_two_homes_has_no_home_and_no_place() -> None:
    integrity = KeyIntegrity(_fixture("two-homes"))
    assert not integrity.holds()
    assert "x" not in integrity.homes and "x" not in integrity.places
    assert integrity.place("done") == ["id"]
    with pytest.raises(TwoHomes, match="'x' of protocol 'TwoProducers' has two homes"):
        integrity.place("x")


def test_a_mention_without_the_home_leaves_the_home_as_it_is() -> None:
    integrity = KeyIntegrity(_fixture("reader-without-home"))
    assert not integrity.holds()
    assert integrity.place("verdict") == ["round", "taskId"]


def test_the_place_of_an_external_parameter_is_the_keys_every_mention_carries() -> None:
    """No message produces an external non-key, so it has no home.  ``Open``
    carries ``id``, ``Round`` carries ``id`` and ``r``: the place is ``id``.
    An external non-key that no message mentions has an empty place."""
    [protocol] = Charters().compile("""protocol Given {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key @external; r: String @key; given: String @external; unused: String @external; q: String; p: String; }
      messages { a -> b.Open { in id; in given; out q; } b -> a.Round { in id; in given; out r; out p; } }
    }""").values()
    integrity = KeyIntegrity(protocol)
    assert integrity.holds()
    assert integrity.homes == {"p": ["id", "r"], "q": ["id"]}
    assert integrity.places == {"given": ["id"], "p": ["id", "r"], "q": ["id"], "unused": []}


def test_the_place_is_asked_of_a_non_key_of_the_protocol() -> None:
    integrity = KeyIntegrity(_fixture("reader-with-home"))
    with pytest.raises(KeyError):
        integrity.place("taskId")       # a key
    with pytest.raises(KeyError):
        integrity.place("absent")


@pytest.mark.parametrize("case_id", [case_id for case_id, _, _, _ in CASES])
def test_the_engine_reads_key_integrity_from_the_model(case_id: str) -> None:
    """There is one implementation, in the model.  The engine refuses a
    protocol that has a violation, with the sentence of the first, and
    otherwise holds the model's homes and places."""
    protocol = _fixture(case_id)
    integrity = KeyIntegrity(protocol)
    if integrity.holds():
        rules = Engine(protocol).rules
        assert rules.home == integrity.homes and rules.place == integrity.places
        return
    with pytest.raises(UnusableProtocol) as refused:
        Engine(protocol)
    assert str(refused.value) == f"protocol '{protocol.name}' breaks key integrity: {integrity.violations[0].sentence}"


def test_every_violation_is_an_error() -> None:
    for _, name, fixture, _ in CASES:
        protocol = Charters().compile((ROOT / fixture).read_text())[name]
        assert {v.severity.value for v in verify(protocol) if v.check == "safety:key_integrity"} <= {"error"}


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_key_integrity.py --write")
    VECTORS.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {VECTORS}")
