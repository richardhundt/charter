"""The returns desk, ported from the platform's example: the first workflow run end to end.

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

import charter.adapters.schemas
import charter.document
import charter.engine
import charter.model.protocol
from charter.adapters.schemas import Schemas
from tests.engine.records import count_of_messages, slots_of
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
def protocol() -> charter.model.protocol.Protocol:
    return walk.load_protocol()


def _run(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_charter_is_charters_but_for_what_was_declared_here():
    # The borrowed fixture is the platform's charter with the role types declared.
    # The example differs from it in two ways: the amount declares its
    # places, and Approve and Reject declare what support decides them on.
    import difflib

    fixture = FOLDER.parents[1] / "tests" / "bspl" / "protocols" / "refund.charter"
    theirs = fixture.read_text().splitlines()
    ours = (FOLDER / "refund.charter").read_text().splitlines()
    changes = [line for line in difflib.ndiff(theirs, ours) if line[:1] in "+-"]
    assert changes == [
        "-     amount: Decimal @private;",
        "+     amount: Decimal(12, 2) @private;",
        "+       in item;",
        "+       in reason;",
        "+       in item;",
        "+       in reason;",
    ]
    text = (FOLDER / "refund.charter").read_text()
    for message in ("Approve", "Reject"):
        assert f"support -> customer.{message} {{\n      in returnId;\n      in item;\n      in reason;\n" in text


def test_the_document_is_what_the_tools_produce_today():
    assert (FOLDER / "refund.protocol.json").read_text(encoding="utf-8") == build.text(build.build())


def test_the_document_says_safe_and_completes():
    document = json.loads((FOLDER / "refund.protocol.json").read_text(encoding="utf-8"))
    (record,) = document["head"]["verdicts"]
    assert record["protocol"] == document["head"]["hash"]
    assert record["safe"] == {"shown": True, "by": ["transfer"]}
    assert record["completes"] == {"verdict": "proved", "by": ["one enactment"]}


def test_the_loader_refuses_the_document_without_its_verdict():
    document = json.loads((FOLDER / "refund.protocol.json").read_text(encoding="utf-8"))
    document["head"]["verdicts"] = []
    with pytest.raises(ValueError, match="is not shown safe"):
        charter.document.load(document)


def test_there_are_three_runs():
    assert [p.stem for p in RUNS] == [
        "alice-approved-refunded", "bram-approved-escalated", "chen-rejected",
    ]


@pytest.mark.parametrize("path", RUNS, ids=lambda p: p.stem)
def test_a_run_replays_as_recorded(protocol, path):
    run = _run(path)
    record, answers = walk.replay(protocol, run)
    assert walk.differences(run, record, answers) == []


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
def test_only_an_accepted_step_changes_the_record(protocol, path):
    run = _run(path)
    record = charter.engine.Engine(protocol).initial_record(run["seed"])
    for step in run["steps"]:
        stepped = charter.engine.Engine(protocol).step(record, step["transaction"])
        assert stepped["outcome"] == step["outcome"]
        after = stepped["record"]
        if step["outcome"]["outcome"] == "accepted":
            engine = charter.engine.Engine(protocol)
            before, grown = slots_of(engine, record), slots_of(engine, after)
            assert all(slot in grown for slot in before)
            [added] = [slot for slot in grown if slot not in before]
            assert added["message"] == step["transaction"]["message"]
        else:
            assert after == record
        record = after
    assert record == run["record"]


@pytest.mark.parametrize("path", RUNS, ids=lambda p: p.stem)
def test_a_run_ends_done_with_nothing_left_to_send(protocol, path):
    run = _run(path)
    assert run["steps"][-1]["done"] is True
    assert charter.engine.Engine(protocol).done(run["record"]) is True
    for role in ROLES:
        assert charter.engine.Engine(protocol).enabled(run["record"], role) == []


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


def test_the_record_holds_each_value_once_and_the_name_of_each_message(protocol):
    # Since 2026-12-01 a record has cells.  This protocol has one key, the
    # entry key, so the record has one cell.  The run keeps one record for
    # the five roles.
    record = _run(FOLDER / "runs" / "alice-approved-refunded.json")["record"]
    assert record == {
        "protocol": protocol.content_hash,
        "seed": {},
        "entry": {"returnId": "R-5521"},
        "cells": [{
            "keys": {},
            "values": {
                "orderId": "O-5521", "item": "Trail Runner shoes, size 44", "reason": "A full size too small",
                "decision": "approved", "label": "DHL-RET-0001",
                "shippedAt": "2026-11-04T09:00:00.000000Z", "receivedAt": "2026-11-05T15:30:00.000000Z",
                "amount": "89.90", "transactionId": "TX-5521", "settlement": "refunded",
            },
            "messages": ["Approve", "Received", "Refund", "Refunded", "RequestReturn", "Ship"],
        }],
    }
    # The engine reads each message with what it read and what it produced.
    slots = {slot["message"]: slot for slot in slots_of(charter.engine.Engine(protocol), record)}
    assert slots["Approve"] == {
        "message": "Approve", "keys": {"returnId": "R-5521"},
        "in": {"item": "Trail Runner shoes, size 44", "reason": "A full size too small"},
        "out": {"decision": "approved", "label": "DHL-RET-0001"},
    }
    assert slots["Refunded"]["in"] == {"amount": "89.90"}


def test_an_amount_is_kept_with_its_two_places(protocol):
    # Bram's amount is given as "134.5"; the engine keeps "134.50", and
    # that is what payments later reads.
    steps = _run(FOLDER / "runs" / "bram-approved-escalated.json")["steps"]
    escalate = next(s for s in steps if s["transaction"]["message"] == "Escalate")
    assert escalate["transaction"]["out"]["amount"] == "134.5"
    assert escalate["outcome"]["out"]["amount"] == "134.50"
    refunded = next(s for s in steps if s["transaction"]["message"] == "Refunded"
                    and s["outcome"]["outcome"] == "accepted")
    assert refunded["outcome"]["in"] == {"amount": "134.50"}


def test_what_a_message_reads_is_also_told_to_its_receiver(protocol):
    # Declaring that a message reads a value sends the value with it.  For
    # Approve and Reject the receiver is the customer, who wrote the item
    # and the reason, so nothing new is told.  Refund goes to payments and
    # does not declare them: payments is never told the item.
    run = _run(FOLDER / "runs" / "alice-approved-refunded.json")
    approve = next(s for s in run["steps"] if s["transaction"]["message"] == "Approve")
    assert approve["outcome"]["in"] == {"item": "Trail Runner shoes, size 44", "reason": "A full size too small"}
    refund = next(s for s in run["steps"] if s["transaction"]["message"] == "Refund" and s["outcome"]["outcome"] == "accepted")
    assert refund["outcome"]["in"] == {"receivedAt": "2026-11-05T15:30:00.000000Z"}
    senders = {m.name: (m.sender, m.receiver) for m in protocol.messages}
    told_to_payments = set()
    for step in run["steps"]:
        outcome = step["outcome"]
        if outcome["outcome"] == "accepted" and "payments" in senders[outcome["message"]]:
            told_to_payments |= set(outcome["in"]) | set(outcome["out"])
    assert told_to_payments == {"receivedAt", "amount", "settlement", "transactionId"}


def test_a_role_sees_only_what_it_sent_or_received(protocol):
    # Payments learns of a return when a message reaches it, not before:
    # after Escalate it is offered nothing; after Authorize, Refunded.
    run = _run(FOLDER / "runs" / "bram-approved-escalated.json")
    record = charter.engine.Engine(protocol).initial_record(run["seed"])
    offers = {}
    for step in run["steps"]:
        record = charter.engine.Engine(protocol).step(record, step["transaction"])["record"]
        if step["outcome"]["outcome"] == "accepted":
            offers[step["transaction"]["message"]] = charter.engine.Engine(protocol).enabled(record, "payments")
    assert offers["Escalate"] == []
    assert offers["Authorize"] == [{
        "protocol": protocol.content_hash, "message": "Refunded", "keys": {"returnId": "R-5530"},
        "in": {"amount": "134.50"}, "supply": ["settlement", "transactionId"],
    }]


def test_the_amount_support_supplies_is_described_with_its_places(protocol):
    # What support is asked to supply for Refund, written as a schema by the
    # adapter: an amount of at most ten digits before the point and two
    # after, as the charter declares.
    run = _run(FOLDER / "runs" / "alice-approved-refunded.json")
    record = charter.engine.Engine(protocol).initial_record(run["seed"])
    for step in run["steps"]:
        if step["transaction"]["message"] == "Refund" and step["outcome"]["outcome"] == "accepted":
            break
        record = charter.engine.Engine(protocol).step(record, step["transaction"])["record"]
    refund = next(e for e in charter.engine.Engine(protocol).enabled(record, "support") if e["message"] == "Refund")
    assert refund["keys"] == {"returnId": "R-5521"}
    assert refund["in"] == {"receivedAt": "2026-11-05T15:30:00.000000Z"}
    assert refund["supply"] == ["amount"]
    schema = Schemas(protocol).supply(refund)
    assert schema["properties"] == {"amount": {
        "type": "string", "pattern": "^-?[0-9]{1,10}(\\.[0-9]{1,2})?$",
        "x-type": "Decimal", "x-precision": 12, "x-scale": 2,
    }}
    assert schema["required"] == ["amount"]


def test_a_message_template_filled_in_is_a_transaction(protocol):
    # The person at a form: the customer's opening request.  Nothing is
    # fixed yet, and the form has a field for each thing to supply, the
    # return's id among them, since this message mints it.
    start = charter.engine.Engine(protocol).initial_record({})
    [template] = charter.engine.Engine(protocol).enabled(start, "customer")
    assert (template["protocol"], template["message"], template["keys"], template["in"]) == (
        protocol.content_hash, "RequestReturn", {}, {},
    )
    assert template["supply"] == ["item", "orderId", "reason", "returnId"]
    form = schema_validator(Schemas(protocol).supply(template))
    entered = {"returnId": "R-5521", "orderId": "O-5521", "item": "Trail Runner shoes, size 44", "reason": "Too small"}
    assert form.is_valid(entered)
    transaction = charter.engine.Engine.fill(template, entered)
    assert transaction == {"protocol": protocol.content_hash, "message": "RequestReturn", "keys": {}, "out": entered}
    assert charter.engine.Engine(protocol).decide(start, transaction)["outcome"] == "accepted"
    assert not form.is_valid({**entered, "reason": 7})


def test_the_union_lets_support_choose_and_fill_in_at_once(protocol):
    # The model decoding a message: after the request, support may approve
    # or reject.  One schema covers both; a document it accepts is a
    # transaction, and it copies back nothing the message reads.
    start = charter.engine.Engine(protocol).initial_record({})
    [opening] = charter.engine.Engine(protocol).enabled(start, "customer")
    request = charter.engine.Engine.fill(opening, {"returnId": "R-5521", "orderId": "O-5521", "item": "Headlamp", "reason": "Does not switch on"})
    record = charter.engine.Engine(protocol).step(start, request)["record"]
    templates = charter.engine.Engine(protocol).enabled(record, "support")
    assert [e["message"] for e in templates] == ["Approve", "Reject"]
    # what support decides on is in each template, because the charter says the message reads it
    assert all(e["in"] == {"item": "Headlamp", "reason": "Does not switch on"} for e in templates)
    union = Schemas(protocol).transaction(templates)
    assert [a["properties"]["message"] for a in union["anyOf"]] == [{"const": "Approve"}, {"const": "Reject"}]
    assert all(a["properties"]["protocol"] == {"const": protocol.content_hash} for a in union["anyOf"])
    assert all(a["properties"]["keys"]["properties"] == {"returnId": {"const": "R-5521"}} for a in union["anyOf"])
    accepts = schema_validator(union).is_valid
    approve = charter.engine.Engine.fill(templates[0], {"decision": "approved", "label": "DHL-RET-0001"})
    reject = charter.engine.Engine.fill(templates[1], {"decision": "rejected", "rejection": "Out of warranty", "settlement": "none"})
    for document in (approve, reject):
        assert accepts(document)
        assert charter.engine.Engine(protocol).decide(record, document)["outcome"] == "accepted"
    assert not accepts({**approve, "keys": {"returnId": "R-9999"}})          # another return
    assert not accepts({**approve, "out": reject["out"]})                     # Reject's values under Approve
    assert not accepts({**approve, "message": "Refund", "out": {"amount": "1.00"}})   # not enabled
    assert not accepts({**approve, "protocol": "sha256:" + "0" * 64})         # another protocol


def test_a_run_is_a_chain_of_records_each_built_by_the_engine(protocol):
    # The mapper's whole contract, on Chen's rejected return: ask what the
    # role may send, pick a message template, supply its values, and step.
    # Every record on the way names the protocol and is built by the engine;
    # the code here writes values and no structure.
    record = charter.engine.Engine(protocol).initial_record({})
    supplied = [
        ("customer", "RequestReturn", {"returnId": "R-5544", "orderId": "O-5544", "item": "Headlamp", "reason": "Does not switch on"}),
        ("support", "Reject", {"decision": "rejected", "rejection": "Out of warranty", "settlement": "none"}),
    ]
    chain = [record]
    for role, message, values in supplied:
        template = next(m for m in charter.engine.Engine(protocol).enabled(record, role) if m["message"] == message)
        result = charter.engine.Engine(protocol).step(record, charter.engine.Engine.fill(template, values))
        assert result["outcome"]["outcome"] == "accepted"
        record = result["record"]
        chain.append(record)
    assert [count_of_messages(r) for r in chain] == [0, 1, 2]
    assert all(r["protocol"] == protocol.content_hash for r in chain)
    assert charter.engine.Engine(protocol).done(chain[-1]) and not charter.engine.Engine(protocol).done(chain[1])
    # each record has the messages of the one before and one more
    slots = [slots_of(charter.engine.Engine(protocol), r) for r in chain]
    assert all(all(slot in later for slot in earlier) for earlier, later in zip(slots, slots[1:], strict=False))


def test_the_consumer_script_runs_clean(capsys):
    assert walk.main() == 0
    assert "DIFFERENT" not in capsys.readouterr().out
