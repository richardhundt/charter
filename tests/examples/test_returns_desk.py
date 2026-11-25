"""The returns desk, ported from the Flint example: the first workflow run end to end.

``examples/returns-desk`` holds the charter, the protocol document built from
it with its verdict in the head, and three recorded runs.  These tests hold
the folder to the tools: the document is what the compiler and the verifier
produce today, the loader accepts it, and every step of every run gets the
recorded answer from the engine.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

import spall
from tests.support import schema_validator

FOLDER = Path(__file__).parents[2] / "examples" / "returns-desk"
RUNS = sorted((FOLDER / "runs").glob("*.json"))
ROLES = {"customer", "support", "carrier", "payments", "finance"}


def _script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"returns_desk_{name}", FOLDER / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = _script("build")
walk = _script("walk")


@pytest.fixture(scope="module")
def protocol() -> spall.Protocol:
    return walk.load_protocol()


def _run(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_charter_is_flints_but_for_the_digits_of_the_amount():
    # The borrowed fixture is Flint's charter with the role types declared.
    # The example differs from it in one line: the amount declares its places.
    fixture = FOLDER.parents[1] / "tests" / "bspl" / "protocols" / "refund.charter"
    theirs = fixture.read_text().splitlines()
    ours = (FOLDER / "refund.charter").read_text().splitlines()
    assert len(ours) == len(theirs)
    assert [(a, b) for a, b in zip(theirs, ours, strict=True) if a != b] == [
        ("    amount: Decimal @private;", "    amount: Decimal(12, 2) @private;"),
    ]


def test_the_document_is_what_the_tools_produce_today():
    assert (FOLDER / "refund.protocol.json").read_text(encoding="utf-8") == build.text(build.build())


def test_the_document_says_safe_and_completes():
    document = json.loads((FOLDER / "refund.protocol.json").read_text(encoding="utf-8"))
    (record,) = document["head"]["verdicts"]
    assert record["protocol"] == document["head"]["hash"]
    assert record["safe"] == {"shown": True, "by": ["transfer", "exposed pairs"]}
    assert record["completes"] == {"verdict": "proved", "by": "transfer"}


def test_the_loader_refuses_the_document_without_its_verdict():
    document = json.loads((FOLDER / "refund.protocol.json").read_text(encoding="utf-8"))
    document["head"]["verdicts"] = []
    with pytest.raises(ValueError, match="is not shown safe"):
        spall.load(document)


def test_there_are_three_runs():
    assert [p.stem for p in RUNS] == [
        "alice-approved-refunded", "bram-approved-escalated", "chen-rejected",
    ]


@pytest.mark.parametrize("path", RUNS, ids=lambda p: p.stem)
def test_a_run_replays_as_recorded(protocol, path):
    run = _run(path)
    state, answers = walk.replay(protocol, run)
    assert walk.differences(run, state, answers) == []


@pytest.mark.parametrize("path", RUNS, ids=lambda p: p.stem)
def test_a_step_is_sent_by_the_role_the_charter_names(protocol, path):
    senders = {m.name: m.sender for m in protocol.messages}
    for step in _run(path)["steps"]:
        assert step["role"] in ROLES
        assert senders[step["transaction"]["message"]] == step["role"]


@pytest.mark.parametrize("path", RUNS, ids=lambda p: p.stem)
def test_what_is_accepted_was_offered_and_what_is_refused_was_not(protocol, path):
    for step in _run(path)["steps"]:
        outcome = step["outcome"]["outcome"]
        if outcome == "accepted":
            assert step["offered"] is True
        if outcome in ("refused", "duplicate"):
            assert step["offered"] is False


@pytest.mark.parametrize("path", RUNS, ids=lambda p: p.stem)
def test_only_an_accepted_step_changes_the_state(protocol, path):
    run = _run(path)
    state = spall.initial_state(protocol, run["seed"])
    for step in run["steps"]:
        stepped = spall.step(protocol, state, step["transaction"])
        assert stepped["outcome"] == step["outcome"]
        after = stepped["state"]
        if step["outcome"]["outcome"] == "accepted":
            assert after["slots"][:-1] == state["slots"]
            assert after["slots"][-1]["message"] == step["transaction"]["message"]
        else:
            assert after == state
        state = after
    assert state == run["state"]


@pytest.mark.parametrize("path", RUNS, ids=lambda p: p.stem)
def test_a_run_ends_done_with_nothing_left_to_send(protocol, path):
    run = _run(path)
    assert run["steps"][-1]["done"] is True
    assert spall.done(protocol, run["state"]) is True
    for role in ROLES:
        assert spall.enabled(protocol, run["state"], role) == []


def test_done_first_holds_at_the_message_that_settles(protocol):
    settling = {
        "alice-approved-refunded": "Refunded",
        "bram-approved-escalated": "Refunded",
        "chen-rejected": "Reject",
    }
    for path in RUNS:
        steps = _run(path)["steps"]
        first = next(s for s in steps if s["done"])
        assert first["transaction"]["message"] == settling[path.stem]
        assert first["outcome"]["outcome"] == "accepted"


def test_the_state_holds_what_each_message_produced_and_nothing_it_read(protocol):
    state = _run(FOLDER / "runs" / "alice-approved-refunded.json")["state"]
    assert state == {
        "seed": {},
        "slots": [
            {"message": "RequestReturn", "keys": {"returnId": "R-5521"},
             "out": {"orderId": "O-5521", "item": "Trail Runner shoes, size 44",
                     "reason": "A full size too small"}},
            {"message": "Approve", "keys": {"returnId": "R-5521"},
             "out": {"decision": "approved", "label": "DHL-RET-0001"}},
            {"message": "Ship", "keys": {"returnId": "R-5521"},
             "out": {"shippedAt": "2026-11-04T09:00:00.000000Z"}},
            {"message": "Received", "keys": {"returnId": "R-5521"},
             "out": {"receivedAt": "2026-11-05T15:30:00.000000Z"}},
            {"message": "Refund", "keys": {"returnId": "R-5521"}, "out": {"amount": "89.90"}},
            {"message": "Refunded", "keys": {"returnId": "R-5521"},
             "out": {"transactionId": "TX-5521", "settlement": "refunded"}},
        ],
    }


def test_an_amount_is_kept_with_its_two_places(protocol):
    # Bram's amount is given as "134.5"; the engine keeps "134.50", and
    # that is what payments later reads.
    steps = _run(FOLDER / "runs" / "bram-approved-escalated.json")["steps"]
    escalate = next(s for s in steps if s["transaction"]["message"] == "Escalate")
    assert escalate["transaction"]["out"]["amount"] == "134.5"
    assert escalate["outcome"]["message"]["out"]["amount"] == "134.50"
    refunded = next(s for s in steps if s["transaction"]["message"] == "Refunded"
                    and s["outcome"]["outcome"] == "accepted")
    assert refunded["outcome"]["message"]["in"] == {"amount": "134.50"}


def test_a_role_sees_only_what_it_sent_or_received(protocol):
    # Payments learns of a return when a message reaches it, not before:
    # after Escalate it is offered nothing; after Authorize, Refunded.
    run = _run(FOLDER / "runs" / "bram-approved-escalated.json")
    state = spall.initial_state(protocol, run["seed"])
    offers = {}
    for step in run["steps"]:
        state = spall.step(protocol, state, step["transaction"])["state"]
        if step["outcome"]["outcome"] == "accepted":
            offers[step["transaction"]["message"]] = spall.enabled(protocol, state, "payments")
    assert offers["Escalate"] == []
    assert offers["Authorize"] == [{
        "message": "Refunded", "keys": {"returnId": "R-5530"},
        "in": {"amount": "134.50"},
        "supply": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
            "properties": {"settlement": {"type": "string"}, "transactionId": {"type": "string"}},
            "required": ["settlement", "transactionId"],
            "additionalProperties": False,
        },
    }]


def test_the_amount_support_supplies_is_described_with_its_places(protocol):
    # What support is asked to supply for Refund: an amount of at most ten
    # digits before the point and two after, as the charter declares.
    run = _run(FOLDER / "runs" / "alice-approved-refunded.json")
    state = spall.initial_state(protocol, run["seed"])
    for step in run["steps"]:
        if step["transaction"]["message"] == "Refund" and step["outcome"]["outcome"] == "accepted":
            break
        state = spall.step(protocol, state, step["transaction"])["state"]
    refund = next(e for e in spall.enabled(protocol, state, "support") if e["message"] == "Refund")
    assert refund["keys"] == {"returnId": "R-5521"}
    assert refund["in"] == {"receivedAt": "2026-11-05T15:30:00.000000Z"}
    assert refund["supply"]["properties"] == {"amount": {
        "type": "string", "pattern": "^-?[0-9]{1,10}(\\.[0-9]{1,2})?$",
        "x-type": "Decimal", "x-precision": 12, "x-scale": 2,
    }}
    assert refund["supply"]["required"] == ["amount"]


def test_an_entry_with_its_schema_filled_in_is_a_transaction(protocol):
    # The person at a form: the customer's opening request.  Nothing is
    # fixed yet, and the form has a field for each thing to supply, the
    # return's id among them, since this message mints it.
    start = spall.initial_state(protocol, {})
    [entry] = spall.enabled(protocol, start, "customer")
    assert (entry["message"], entry["keys"], entry["in"]) == ("RequestReturn", {}, {})
    assert entry["supply"]["required"] == ["item", "orderId", "reason", "returnId"]
    entered = {"returnId": "R-5521", "orderId": "O-5521", "item": "Trail Runner shoes, size 44", "reason": "Too small"}
    assert schema_validator(entry["supply"]).is_valid(entered)
    transaction = {"message": entry["message"], "keys": entry["keys"], "out": entered}
    assert spall.decide(protocol, start, transaction)["outcome"] == "accepted"
    assert not schema_validator(entry["supply"]).is_valid({**entered, "reason": 7})


def test_the_union_lets_support_choose_and_fill_in_at_once(protocol):
    # The model decoding a message: after the request, support may approve
    # or reject.  One schema covers both; a document it accepts is a
    # transaction, and it copies back nothing the message reads.
    start = spall.initial_state(protocol, {})
    request = {"message": "RequestReturn", "keys": {},
               "out": {"returnId": "R-5521", "orderId": "O-5521", "item": "Headlamp", "reason": "Does not switch on"}}
    state = spall.step(protocol, start, request)["state"]
    entries = spall.enabled(protocol, state, "support")
    assert [e["message"] for e in entries] == ["Approve", "Reject"]
    union = spall.transaction_schema(entries)
    assert [a["properties"]["message"] for a in union["anyOf"]] == [{"const": "Approve"}, {"const": "Reject"}]
    assert all(a["properties"]["keys"]["properties"] == {"returnId": {"const": "R-5521"}} for a in union["anyOf"])
    accepts = schema_validator(union).is_valid
    approve = {"message": "Approve", "keys": {"returnId": "R-5521"}, "out": {"decision": "approved", "label": "DHL-RET-0001"}}
    reject = {"message": "Reject", "keys": {"returnId": "R-5521"},
              "out": {"decision": "rejected", "rejection": "Out of warranty", "settlement": "none"}}
    for document in (approve, reject):
        assert accepts(document)
        assert spall.decide(protocol, state, document)["outcome"] == "accepted"
    assert not accepts({**approve, "keys": {"returnId": "R-9999"}})          # another return
    assert not accepts({**approve, "out": reject["out"]})                     # Reject's values under Approve
    assert not accepts({"message": "Refund", "keys": {"returnId": "R-5521"}, "out": {"amount": "1.00"}})   # not enabled


def test_the_consumer_script_runs_clean(capsys):
    assert walk.main() == 0
    assert "DIFFERENT" not in capsys.readouterr().out
