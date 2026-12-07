"""A first driver: it runs the transducer and calls the mappers.

``charter.driver`` (2026-11-25; ``docs/founding.md``, "Direction").  A mapper
is a pure function from the message templates its role may fill to a
transaction, or to ``None``.  The driver holds the record, asks the engine
what each mapper's role may send, calls the mapper, hands the result to
``step`` and passes on the record the engine built.  These tests run real
protocols through it: the returns desk from its document, and two small
ones written here.
"""

from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.engine.records import count_of_messages, slots_of
import charter.ail
import charter.document
import charter.driver
import charter.engine
import charter.model.models
from charter.ail import Charters
from charter.driver import Driver
from charter.engine import Engine
from charter.model.protocol import Protocol

ROOT = Path(__file__).parents[2]
FOLDER = ROOT / "examples" / "returns-desk"


def _one(source: str) -> Protocol:
    (protocol,) = Charters().compile(source).values()
    return protocol


def _example() -> ModuleType:
    spec = importlib.util.spec_from_file_location("returns_desk_mappers", FOLDER / "mappers.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


desk = _example()
REFUND = charter.document.load(json.loads((FOLDER / "refund.protocol.json").read_text(encoding="utf-8")))

REVIEW = _one("""protocol Review {
  roles { author: Agent; reviewer: Agent; }
  bindings { id: String @key @external; spec: String @external; r: String @key; code: String; verdict: String; }
  messages {
    author -> reviewer.Submit { in id; in spec; out r; out code; }
    reviewer -> author.Review { in id; in r; in code; out verdict; }
  }
}""")
SEED = {"id": "PR-482", "spec": "Rate-limit the upload endpoint"}

EITHER_OPENS = _one("""protocol EitherOpens {
  roles { buyer: Agent; seller: Agent; }
  bindings { id: String @key; price: String; }
  messages { buyer -> seller.Bid { out id; out price; } seller -> buyer.Ask { out id; out price; } }
}""")


def _sent(results: list[dict[str, Any]]) -> list[str]:
    return [r["outcome"]["message"] if r["outcome"]["outcome"] == "accepted" else r["outcome"]["outcome"] for r in results]


def author_once(templates: list[dict]) -> dict | None:
    """Submits round 1, and nothing after it."""
    [template] = templates
    return Engine.fill(template, {"r": "1", "code": "commit 9f3c1e7"})


def reviewer(templates: list[dict]) -> dict | None:
    return Engine.fill(templates[0], {"verdict": "approved"})


# -- a line, from its first record to its last -------------------------------------------------------


def test_a_return_runs_from_an_empty_record_to_done() -> None:
    start = Engine(REFUND).initial_record({})
    results = list(Driver(desk.mappers(REFUND)).run(start, limit=20))
    assert _sent(results) == ["RequestReturn", "Approve", "Ship", "Received", "Refund", "Refunded"]
    records = [start, *(r["record"] for r in results)]
    # a chain of records: each names the protocol and has the messages of the one before and one more
    assert all(r["protocol"] == REFUND.content_hash for r in records)
    assert [count_of_messages(r) for r in records] == [0, 1, 2, 3, 4, 5, 6]
    slots = [slots_of(Engine(REFUND), r) for r in records]
    assert all(all(slot in later for slot in earlier) for earlier, later in zip(slots, slots[1:], strict=False))
    assert [Engine(REFUND).done(r) for r in records] == [False] * 6 + [True]
    # and nothing more happens from the last
    assert Driver(desk.mappers(REFUND)).hop(records[-1]) is None
    assert desk.main() == 0


def test_a_mapper_decides_on_what_its_templates_carry() -> None:
    """Support sees the item and the reason because the charter says
    ``Approve`` reads them.  Another reason, another decision."""
    def customer(templates: list[dict]) -> dict | None:
        opening = next((t for t in templates if t["message"] == "RequestReturn"), None)
        if opening is None:
            return None
        return Engine.fill(opening, {"returnId": "R-7", "orderId": "O-7", "item": "Boots", "reason": "Worn twice, too stiff"})

    mappers = [(REFUND, "customer", customer), *desk.mappers(REFUND)[1:]]
    results = list(Driver(mappers).run(Engine(REFUND).initial_record({}), limit=20))
    assert _sent(results) == ["RequestReturn", "Reject"]
    assert results[-1]["outcome"]["out"]["rejection"] == "The item has been worn."
    assert Engine(REFUND).done(results[-1]["record"])


def test_a_mapper_is_handed_templates_and_never_the_record() -> None:
    seen: list[Any] = []

    def watching(templates: list[dict]) -> dict | None:
        seen.append(templates)
        return desk.support(templates)

    mappers = [(REFUND, "customer", desk.customer), (REFUND, "support", watching), *desk.mappers(REFUND)[2:]]
    list(Driver(mappers).run(Engine(REFUND).initial_record({}), limit=20))
    assert seen, "support was asked"
    for templates in seen:
        assert isinstance(templates, list) and templates
        for template in templates:
            assert set(template) == {"protocol", "message", "keys", "in", "supply"}
    # what support was shown of the request: the return's id, the item and the reason, and not the order
    first = {t["message"]: t for t in seen[0]}
    assert first["Approve"]["keys"] == {"returnId": "R-5521"}
    assert first["Approve"]["in"] == {"item": "Trail Runner shoes, size 44", "reason": "A full size too small"}
    assert "O-5521" not in json.dumps(seen[0])


# -- a stream of records of several protocols ---------------------------------------------------------


def test_one_stream_carries_records_of_several_protocols() -> None:
    mappers = [*desk.mappers(REFUND), (REVIEW, "author", author_once), (REVIEW, "reviewer", reviewer)]
    stream = [Engine(REVIEW).initial_record(SEED), Engine(REFUND).initial_record({}), Engine(REVIEW).initial_record({**SEED, "id": "PR-483"})]
    results = list(Driver(mappers).drive(stream))
    assert _sent(results) == ["Submit", "RequestReturn", "Submit"]
    assert [r["record"]["protocol"] for r in results] == [REVIEW.content_hash, REFUND.content_hash, REVIEW.content_hash]
    # what comes out is a stream of records again: feed it back in, with the reviewer asked first
    second = [*desk.mappers(REFUND), (REVIEW, "reviewer", reviewer), (REVIEW, "author", author_once)]
    again = list(Driver(second).drive([r["record"] for r in results]))
    assert _sent(again) == ["Review", "Approve", "Review"]
    assert [r["record"]["seed"].get("id") for r in again] == ["PR-482", None, "PR-483"]


def test_a_mapper_that_opens_rounds_cannot_tell_from_its_templates_what_it_has_opened() -> None:
    """What the first driver showed.  The author may always open another
    round, so its template is the same before and after it opened one, and
    a mapper sees templates only.  Asked again, a mapper that is a pure
    function of its templates sends the same again, and the engine calls it
    a duplicate.  Telling it what its role has already sent needs more than
    the templates carry."""
    start = Engine(REVIEW).initial_record(SEED)
    [before] = charter.engine.Engine(REVIEW).enabled(start, "author")
    first = Driver([(REVIEW, "author", author_once)]).hop(start)
    assert first["outcome"]["outcome"] == "accepted"
    [after] = charter.engine.Engine(REVIEW).enabled(first["record"], "author")
    assert before == after                                  # nothing in the template says round 1 is open
    again = Driver([(REVIEW, "author", author_once), (REVIEW, "reviewer", reviewer)]).hop(first["record"])
    assert again == {"outcome": {"outcome": "duplicate"}, "record": first["record"]}


def test_one_record_in_gives_at_most_one_step() -> None:
    mappers = desk.mappers(REFUND)
    start = Engine(REFUND).initial_record({})
    assert _sent(list(Driver(mappers).drive([start]))) == ["RequestReturn"]
    assert _sent(list(Driver(mappers).drive([start, start]))) == ["RequestReturn", "RequestReturn"]     # two lines from one record
    assert list(Driver(mappers).drive([])) == []


def test_the_first_mapper_registered_that_moves_takes_the_step() -> None:
    def bid(templates: list[dict]) -> dict | None:
        return Engine.fill(templates[0], {"id": "A", "price": "10"})

    def ask(templates: list[dict]) -> dict | None:
        return Engine.fill(templates[0], {"id": "A", "price": "12"})

    start = Engine(EITHER_OPENS).initial_record({})
    assert _sent(list(Driver([(EITHER_OPENS, "buyer", bid), (EITHER_OPENS, "seller", ask)]).run(start, limit=5))) == ["Bid"]
    assert _sent(list(Driver([(EITHER_OPENS, "seller", ask), (EITHER_OPENS, "buyer", bid)]).run(start, limit=5))) == ["Ask"]
    # a mapper that makes no move leaves the step to the next
    assert _sent(list(Driver([(EITHER_OPENS, "buyer", lambda templates: None), (EITHER_OPENS, "seller", ask)]).run(start, limit=5))) == ["Ask"]


# -- what is not accepted, and what does not stop --------------------------------------------------------


def test_what_the_engine_does_not_accept_comes_out_as_its_outcome_and_the_run_ends() -> None:
    def careless(templates: list[dict]) -> dict | None:
        return Engine.fill(templates[0], {"r": "1"})               # no code

    start = Engine(REVIEW).initial_record(SEED)
    results = list(Driver([(REVIEW, "author", careless), (REVIEW, "reviewer", reviewer)]).run(start, limit=5))
    assert results == [{"outcome": {"outcome": "malformed", "problems": [{"problem": "missing", "at": ["out", "code"]}]}, "record": start}]

    def stale(templates: list[dict]) -> dict | None:
        return Engine.fill(templates[0], {"r": "1", "code": "again"})    # round 1, every time

    results = list(Driver([(REVIEW, "author", stale)]).run(start, limit=5))
    assert _sent(results) == ["Submit", "duplicate"]
    assert results[1]["record"] == results[0]["record"]

    def not_a_transaction(templates: list[dict]) -> Any:
        return "Submit"

    [result] = list(Driver([(REVIEW, "author", not_a_transaction)]).run(start, limit=5))
    assert result["outcome"] == {"outcome": "malformed", "problems": [{"problem": "wrong type", "at": []}]}


def test_a_line_that_does_not_stop_is_an_error_at_the_limit() -> None:
    rounds = iter(range(1, 100))

    def tireless(templates: list[dict]) -> dict | None:
        return Engine.fill(templates[0], {"r": str(next(rounds)), "code": "c"})     # a new round each time

    walked = []
    with pytest.raises(RuntimeError, match="the enactment has not stopped after 4 steps"):
        for result in Driver([(REVIEW, "author", tireless)]).run(Engine(REVIEW).initial_record(SEED), limit=4):
            walked.append(result)
    assert _sent(walked) == ["Submit"] * 4
    # a line that stops within the limit is not an error, at exactly the limit either
    assert len(list(Driver(desk.mappers(REFUND)).run(Engine(REFUND).initial_record({}), limit=6))) == 6


def test_nothing_moves_when_no_mapper_has_a_template_or_a_move() -> None:
    start = Engine(REVIEW).initial_record(SEED)
    assert Driver([(REVIEW, "reviewer", reviewer)]).hop(start) is None                  # nothing to review yet
    assert Driver([(REVIEW, "author", lambda templates: None)]).hop(start) is None     # a mapper that declines
    assert list(Driver([(REVIEW, "reviewer", reviewer)]).run(start, limit=5)) == []


# -- what the driver refuses ----------------------------------------------------------------------------


def test_a_record_of_a_protocol_no_mapper_is_registered_for_is_an_error() -> None:
    with pytest.raises(ValueError, match="a record of protocol 'sha256:[0-9a-f]{64}': no mapper is registered for that protocol"):
        Driver(desk.mappers(REFUND)).hop(Engine(REVIEW).initial_record(SEED))
    for wrong in ("record", {"seed": {}, "entry": {}, "cells": []}, None):
        with pytest.raises(ValueError, match="a record: an object that names its 'protocol' is expected"):
            Driver(desk.mappers(REFUND)).hop(wrong)
    # an object that names the protocol and is not a record of it is the engine's to refuse
    with pytest.raises(ValueError, match="the record: an object with exactly 'protocol', 'seed', 'entry' and 'cells' is expected"):
        Driver(desk.mappers(REFUND)).hop({"protocol": REFUND.content_hash})


def test_a_mapper_fills_its_own_role() -> None:
    def impostor(templates: list[dict]) -> dict | None:
        # registered as the reviewer, it writes the author's message
        return {"protocol": REVIEW.content_hash, "message": "Submit", "keys": {"id": "PR-482"}, "out": {"r": "2", "code": "c"}}

    record = next(Driver([(REVIEW, "author", author_once)]).run(Engine(REVIEW).initial_record(SEED), limit=1))["record"]
    with pytest.raises(ValueError, match="the mapper for 'reviewer' of protocol 'Review' returned 'Submit', which 'author' sends"):
        Driver([(REVIEW, "reviewer", impostor)]).hop(record)


@pytest.mark.parametrize(("mappers", "sentence"), [
    ("mappers", "the mappers: a list of \\(protocol, role, function\\) is expected"),
    ({"author": author_once}, "the mappers: a list of \\(protocol, role, function\\) is expected"),
    ([(REVIEW, "author")], "a mapper is registered as \\(protocol, role, function\\)"),
    ([("Review", "author", author_once)], "a mapper is registered for a protocol, not 'Review'"),
    ([(REVIEW, "auditor", author_once)], "a mapper is registered for 'auditor', which is not a role of protocol 'Review'"),
    ([(REVIEW, "author", "author_once")], "the mapper for 'author' of protocol 'Review' is not a function"),
], ids=["not a list", "a dictionary", "two members", "a name for a protocol", "an unknown role", "not a function"])
def test_a_registration_that_is_not_one_is_an_error(mappers: Any, sentence: str) -> None:
    start = Engine(REVIEW).initial_record(SEED)
    with pytest.raises(ValueError, match=sentence):
        Driver(mappers).hop(start)
    with pytest.raises(ValueError, match=sentence):
        list(Driver(mappers).drive([start]))
    with pytest.raises(ValueError, match=sentence):
        list(Driver(mappers).run(start, limit=1))


# -- where it sits ------------------------------------------------------------------------------------------


def test_the_driver_reads_the_engine_and_the_core_does_not_read_the_driver() -> None:
    source = ROOT / "src" / "charter"
    tree = ast.parse((source / "driver" / "driver.py").read_text())
    imported = {
        (node.module, alias.name)
        for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and (node.level or node.module.startswith("charter"))
        for alias in node.names
    }
    assert imported == {
        ("charter.engine", "Engine"), ("charter.engine.types", "Step"), ("charter.engine.types", "Template"),
        ("charter.model.protocol", "Protocol"),
    }
    for path in source.rglob("*.py"):
        if "driver" in path.relative_to(source).parts:
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            names += [alias.name for alias in node.names] if isinstance(node, (ast.Import, ast.ImportFrom)) else []
            assert not any(name.split(".")[-1] == "driver" for name in names), path


def test_the_mappers_are_checked_at_the_call_and_not_at_the_first_item() -> None:
    """``drive`` and ``run`` were generators, so a registration that is not
    one was refused only when the first item was asked for.  A port with a
    loop and a list fails at the call; so does this."""
    from charter.driver import Driver

    with pytest.raises(ValueError):
        Driver("nonsense").drive([])
    with pytest.raises(ValueError):
        Driver("nonsense").run({}, limit=3)
