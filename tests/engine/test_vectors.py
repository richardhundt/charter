"""Conformance vectors for an engine: one function call each, with all its
inputs and expected answer (specification section 10).

``vectors/engine.json`` holds them for implementations in other languages.
Regenerate with ``python tests/engine/test_vectors.py --write``.

Each vector names the protocol, one of the five engine functions, its inputs,
the expected answer, and the section 9 rules it exercises.  Every rule in
section 9 has one or more vectors.

The three protocols are designed for the vectors.  ``Race`` has no safe
verdict: two roles can each produce the same parameter, exercising
``conflict``.  An engine reads a protocol without checking verdicts (loaders
enforce verdicts).  ``Desk`` exercises peer-record receipt semantics: an
external non-key parameter, two roles that can each produce the price, and a
message relaying a value its sender only read.
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

from charter.ail import Compiler, parse_charter
from charter.engine import Engine, InvalidRecord, UnknownRole
from charter.model.protocol import Protocol
from charter.model.values import nests_deeper_than, same_value

ROOT = Path(__file__).parents[2]
VECTORS_PATH = Path(__file__).parent / "vectors" / "engine.json"
SPECIFICATION = ROOT / "docs" / "specification.md"

CHARTERS = """protocol Race {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings {
    id: String @key @external;
    r: String @key;
    p: String;
    n: Integer;
    box: { w: Integer; };
    note: String @nilable;
    verdict: String;
  }
  messages {
    a -> c.Left { in id; out p; }
    b -> c.Right { in id; out p; }
    a -> c.Count { in id; out n; out box; }
    b -> c.Tally { in id; out n; out box; }
    c -> a.Round { in id; in p; out r; }
    b -> a.Lap { in id; out r; }
    a -> c.Close { in id; in r; nil note; out verdict; }
    c -> a.Remark { in id; in r; out note; }
  }
}

protocol Chain {
  roles { a: Agent; b: Agent; }
  bindings {
    id: String @key;
    r: String @key;
    s: String @key;
    item: String;
    price: Decimal(8, 2);
    step: String;
  }
  messages {
    a -> b.Ask { out id; out item; }
    b -> a.Quote { in id; in item; out r; out price; }
    a -> b.Take { in id; in r; in price; out s; out step; }
  }
}

protocol Desk {
  roles { buyer: Agent; seller: Agent; clerk: Agent; }
  bindings {
    id: String @key @external;
    limit: Integer @external;
    item: String;
    price: Decimal(8, 2);
    memo: String;
  }
  messages {
    buyer -> seller.Ask { in id; in limit; out item; }
    seller -> buyer.Quote { in id; in item; out price; }
    clerk -> buyer.Offer { in id; in limit; out price; }
    seller -> clerk.Tell { in id; in item; out memo; }
    clerk -> buyer.Echo { in id; in item; in memo; }
  }
}
"""

OUTCOME, NEXT_RECORD, TEMPLATES, DONE, RECEIVED = "outcome", "next record", "templates", "done", "received"
FUNCTIONS = (OUTCOME, NEXT_RECORD, TEMPLATES, DONE, RECEIVED)
REFUSED = "refused"


def _protocol(name: str) -> Protocol:
    return Compiler().compile_one(parse_charter(CHARTERS), name, CHARTERS)


PROTOCOLS = {"Race": _protocol("Race"), "Chain": _protocol("Chain"), "Desk": _protocol("Desk")}
ENGINES = {name: Engine(protocol) for name, protocol in PROTOCOLS.items()}
RACE, CHAIN = PROTOCOLS["Race"].content_hash, PROTOCOLS["Chain"].content_hash
DESK = PROTOCOLS["Desk"].content_hash


def _race(message: str, keys: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    return {"protocol": RACE, "message": message, "keys": keys, "out": out}


def _chain(message: str, keys: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    return {"protocol": CHAIN, "message": message, "keys": keys, "out": out}


def _desk(message: str, out: dict[str, Any]) -> dict[str, Any]:
    return {"protocol": DESK, "message": message, "keys": {"id": "D-1"}, "out": out}


def _after(protocol: str, seed: dict[str, Any], *transactions: dict[str, Any]) -> dict[str, Any]:
    """The record after each of *transactions* is accepted, from the seed."""
    engine = ENGINES[protocol]
    record = engine.initial_record(seed)
    for transaction in transactions:
        outcome = engine.decide(record, transaction)
        assert outcome["outcome"] == "accepted", (transaction, outcome)
        record = engine.apply(record, outcome)
    return copy.deepcopy(record)


ID = {"id": "R-1"}
LEFT = _race("Left", ID, {"p": "from a"})
RIGHT = _race("Right", ID, {"p": "from b"})
COUNT = _race("Count", ID, {"n": 1, "box": {"w": 2}})
TALLY = _race("Tally", ID, {"n": 5, "box": {"w": 6}})
ROUND_1 = _race("Round", ID, {"r": "1"})
ROUND_2 = _race("Round", ID, {"r": "2"})
LAP_1 = _race("Lap", ID, {"r": "1"})
REMARK_1 = _race("Remark", {"id": "R-1", "r": "1"}, {"note": "late"})
CLOSE_1 = _race("Close", {"id": "R-1", "r": "1"}, {"verdict": "ok"})

ASK = _chain("Ask", {}, {"id": "C-1", "item": "apples"})
QUOTE_1 = _chain("Quote", {"id": "C-1"}, {"r": "1", "price": "2.5"})
QUOTE_2 = _chain("Quote", {"id": "C-1"}, {"r": "2", "price": "3"})
TAKE_1 = _chain("Take", {"id": "C-1", "r": "1"}, {"s": "1", "step": "packed"})

DESK_SEED = {"id": "D-1", "limit": 10}


def _sent(record: dict[str, Any], transaction: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """For ``Desk``: the record of a sender after *transaction* is accepted,
    and the sent message that it passes on."""
    engine = ENGINES["Desk"]
    outcome = engine.decide(record, transaction)
    assert outcome["outcome"] == "accepted", (transaction, outcome)
    return copy.deepcopy(engine.apply(record, outcome)), copy.deepcopy(engine.sent_message(outcome))


def _received(record: dict[str, Any], sent: dict[str, Any]) -> dict[str, Any]:
    """For ``Desk``: the record of a receiver after *sent* is accepted."""
    engine = ENGINES["Desk"]
    outcome = engine.receive(record, sent)
    assert outcome["outcome"] == "accepted", (sent, outcome)
    return copy.deepcopy(engine.apply(record, outcome))


def _changed(record: dict[str, Any], change: Any) -> dict[str, Any]:
    changed = copy.deepcopy(record)
    change(changed)
    return changed


def _cases() -> list[dict[str, Any]]:
    """Each vector without its answer: a name, the rules it tests, the
    protocol, the function and the inputs of that function.  A vector for a
    record or a role that is refused has ``breaks``: every rule that the
    input breaks."""
    start = _after("Race", ID)
    left = _after("Race", ID, LEFT)
    counted = _after("Race", ID, LEFT, COUNT)
    one_round = _after("Race", ID, LEFT, COUNT, ROUND_1)
    remarked = _after("Race", ID, LEFT, COUNT, ROUND_1, REMARK_1)
    closed = _after("Race", ID, LEFT, COUNT, ROUND_1, CLOSE_1)
    two_rounds = _after("Race", ID, LEFT, COUNT, ROUND_1, CLOSE_1, ROUND_2)
    two_open_rounds = _after("Race", ID, LEFT, COUNT, ROUND_1, ROUND_2)
    nothing = _after("Chain", {})
    asked = _after("Chain", {}, ASK)
    quoted = _after("Chain", {}, ASK, QUOTE_1)
    taken = _after("Chain", {}, ASK, QUOTE_1, TAKE_1)
    second_quote = _after("Chain", {}, ASK, QUOTE_1, TAKE_1, QUOTE_2)
    # Desk: three agents, each with a record of its own.
    nobody = _after("Desk", DESK_SEED)
    buyer_asked, sent_ask = _sent(nobody, _desk("Ask", {"item": "figs"}))
    seller_has_ask = _received(nobody, sent_ask)
    seller_quoted, sent_quote = _sent(seller_has_ask, _desk("Quote", {"price": "5"}))
    seller_told, sent_tell = _sent(seller_quoted, _desk("Tell", {"memo": "weigh them"}))
    clerk_has_tell = _received(nobody, sent_tell)
    _, sent_offer = _sent(clerk_has_tell, _desk("Offer", {"price": "6"}))
    _, sent_offer_same = _sent(clerk_has_tell, _desk("Offer", {"price": "5.00"}))
    buyer_has_quote = _received(buyer_asked, sent_quote)
    only_quote = _received(nobody, sent_quote)
    two_then_one = _after("Race", ID, LEFT, COUNT, ROUND_2, ROUND_1)
    only_round_2 = _after("Race", ID, LEFT, COUNT, ROUND_2)
    accepted_round = ENGINES["Race"].decide(counted, ROUND_1)
    conflict = ENGINES["Race"].decide(left, RIGHT)

    def refused_record(name: str, rule: str, change: Any, function: str = OUTCOME, role: str | None = None) -> dict[str, Any]:
        """A vector for a record of the wrong form, given to *function*."""
        more: dict[str, Any] = {}
        if function == OUTCOME:
            more = {"transaction": RIGHT}
        if function == TEMPLATES:
            more = {"role": role}
        if function == RECEIVED:
            more = {"sent": {**RIGHT, "in": {}}}
        if function == NEXT_RECORD:
            more = {"outcome": ENGINES["Race"].decide(left, COUNT)}
        return {"name": name, "rules": [rule, "REC-10"], "protocol": "Race", "function": function,
                "record": _changed(left, change), **more, "breaks": [rule]}

    def without_seed(record: dict[str, Any]) -> None:
        del record["seed"]

    return [
        # -- 9.1: a record of the wrong form is refused -----------------------------------------
        # ``left`` has one cell: no key, the value of ``p`` and the message ``Left``.
        refused_record("a record with a member more", "REC-1", lambda r: r.update(extra=1)),
        refused_record("a record with no seed", "REC-1", without_seed),
        {"name": "a record with slots, as a record was until 2026-12-01", "rules": ["REC-1", "REC-10"], "protocol": "Race",
         "function": DONE,
         "record": {"protocol": RACE, "seed": ID, "slots": [{"message": "Left", "keys": ID, "in": {}, "out": {"p": "from a"}}]},
         "breaks": ["REC-1"]},
        refused_record("a record of another protocol", "REC-2", lambda r: r.update(protocol="sha256:" + "0" * 64)),
        refused_record("a seed without an external parameter", "REC-3", lambda r: r.update(seed={})),
        refused_record("a seed with another name", "REC-3", lambda r: r["seed"].update(other=1)),
        refused_record("cells that are no list", "REC-4", lambda r: r.update(cells={})),
        refused_record("an external entry key under entry", "REC-15", lambda r: r.update(entry={"id": "R-1"})),
        {"name": "a record with a cell and without the value of a minted entry key", "rules": ["REC-15", "REC-10"],
         "protocol": "Chain", "function": DONE, "record": _changed(asked, lambda r: r.update(entry={})), "breaks": ["REC-15"]},
        {"name": "a value for an entry key in a record with no cell", "rules": ["REC-15", "REC-10"], "protocol": "Chain",
         "function": TEMPLATES, "role": "a", "record": _changed(nothing, lambda r: r.update(entry={"id": "C-1"})),
         "breaks": ["REC-15"]},
        refused_record("a cell with a member more", "REC-16", lambda r: r["cells"][0].update(extra=1)),
        refused_record("a cell whose messages are no list", "REC-16", lambda r: r["cells"][0].update(messages={"Left": 1})),
        refused_record("a cell that names a message that the protocol has not", "REC-17",
                       lambda r: r["cells"][0]["messages"].append("Nope")),
        {"name": "a message of the task in the cell of a round", "rules": ["REC-17", "REC-10"], "protocol": "Race", "function": DONE,
         "record": _changed(one_round, lambda r: r["cells"][1]["messages"].insert(0, "Left")), "breaks": ["REC-17"]},
        {"name": "a value of the task also in the cell of a round", "rules": ["REC-18", "REC-10"], "protocol": "Race",
         "function": DONE, "record": _changed(one_round, lambda r: r["cells"][1]["values"].update(p="from a")), "breaks": ["REC-18"]},
        {"name": "a value of an external parameter in a cell", "rules": ["REC-18", "REC-10"], "protocol": "Desk",
         "function": TEMPLATES, "role": "seller", "record": _changed(seller_has_ask, lambda r: r["cells"][0]["values"].update(limit=10)),
         "breaks": ["REC-18"]},
        refused_record("a cell with no message and no value", "REC-19",
                       lambda r: r["cells"].append({"keys": {"r": "9"}, "values": {}, "messages": []})),
        refused_record("a message without the value of its output", "REC-20", lambda r: r["cells"][0]["values"].pop("p")),
        {"name": "a message without the value of an input", "rules": ["REC-20", "REC-10"], "protocol": "Desk", "function": DONE,
         "record": _changed(clerk_has_tell, lambda r: r["cells"][0]["values"].pop("item")), "breaks": ["REC-20"]},
        {"name": "a message of a round whose value is in the cell of another round", "rules": ["REC-20", "REC-10"],
         "protocol": "Chain", "function": DONE,
         "record": _changed(quoted, lambda r: r["cells"][1].update(messages=[]) or r["cells"].append(
             {"keys": {"r": "2"}, "values": {}, "messages": ["Quote"]})),
         "breaks": ["REC-20", "REC-21"]},
        refused_record("a value that no message of the record has", "REC-21", lambda r: r["cells"][0]["values"].update(n=1)),
        {"name": "two cells in the other order", "rules": ["REC-22", "REC-10"], "protocol": "Race", "function": DONE,
         "record": _changed(two_open_rounds, lambda r: r["cells"].reverse()), "breaks": ["REC-22"]},
        {"name": "the messages of a cell in the other order", "rules": ["REC-22", "REC-10"], "protocol": "Race", "function": DONE,
         "record": _changed(counted, lambda r: r["cells"][0]["messages"].reverse()), "breaks": ["REC-22"]},
        refused_record("a message twice in a cell", "REC-22", lambda r: r["cells"][0]["messages"].append("Left")),
        refused_record("two cells at the same keys", "REC-22", lambda r: r["cells"].append(copy.deepcopy(r["cells"][0]))),
        refused_record("a record of the wrong form, given with a sent message", "REC-16", lambda r: r["cells"][0].update(extra=1), RECEIVED),
        refused_record("a record of the wrong form, asked for templates", "REC-4", lambda r: r.update(cells={}), TEMPLATES, role="c"),
        refused_record("a record of the wrong form, asked whether it is done", "REC-3", lambda r: r.update(seed={}), DONE),

        # -- 9.2 and OUT-4: a transaction of the wrong form is malformed ---------------------------
        {"name": "a transaction that is no object", "rules": ["TRN-1", "OUT-4"], "protocol": "Race", "function": OUTCOME,
         "record": left, "transaction": [1, 2]},
        {"name": "a transaction without keys and with a member more", "rules": ["TRN-1", "OUT-4", "ORD-2"], "protocol": "Race",
         "function": OUTCOME, "record": left, "transaction": {"protocol": RACE, "message": "Right", "out": {"p": "x"}, "extra": 1}},
        {"name": "a transaction for another protocol", "rules": ["TRN-2", "OUT-4"], "protocol": "Race", "function": OUTCOME,
         "record": left, "transaction": {"protocol": "sha256:" + "0" * 64, "message": "Nope", "keys": {}, "out": {}}},
        {"name": "a transaction for a message that the protocol has not", "rules": ["TRN-3", "OUT-4"], "protocol": "Race",
         "function": OUTCOME, "record": left, "transaction": _race("Nope", {}, {})},
        {"name": "a transaction whose keys are no object", "rules": ["TRN-4", "OUT-4"], "protocol": "Race", "function": OUTCOME,
         "record": left, "transaction": {"protocol": RACE, "message": "Right", "keys": [], "out": {"p": "x"}}},
        {"name": "wrong names and wrong types under keys and under out", "rules": ["TRN-4", "TRN-5", "TRN-6", "OUT-4", "ORD-2"],
         "protocol": "Race", "function": OUTCOME, "record": left,
         "transaction": _race("Count", {"id": 7, "zz": 1}, {"n": "one", "aa": 1})},
        {"name": "a value of the wrong type inside a struct", "rules": ["TRN-6", "OUT-4"], "protocol": "Race", "function": OUTCOME,
         "record": left, "transaction": _race("Count", ID, {"n": 1, "box": {"w": "wide"}})},

        # -- 9.4: the outcome ----------------------------------------------------------------------
        {"name": "accepted, with what the message read and each value in its normal form", "rules": ["OUT-1", "OUT-3"],
         "protocol": "Chain", "function": OUTCOME, "record": asked, "transaction": QUOTE_1},
        {"name": "accepted, a whole number written with a fraction", "rules": ["OUT-3", "TRN-6"], "protocol": "Race",
         "function": OUTCOME, "record": left, "transaction": _race("Count", ID, {"n": 1.0, "box": {"w": 2.0}})},
        {"name": "duplicate", "rules": ["OUT-5", "OUT-1"], "protocol": "Race", "function": OUTCOME, "record": counted,
         "transaction": COUNT},
        {"name": "duplicate, the values written in another form", "rules": ["OUT-5"], "protocol": "Race", "function": OUTCOME,
         "record": counted, "transaction": _race("Count", ID, {"n": 1.0, "box": {"w": 2.0}})},
        {"name": "refused: another value for an external entry key", "rules": ["OUT-6", "OUT-7"], "protocol": "Race",
         "function": OUTCOME, "record": left, "transaction": _race("Right", {"id": "R-2"}, {"p": "from b"})},
        {"name": "refused: another value for a minted entry key", "rules": ["OUT-7"], "protocol": "Chain", "function": OUTCOME,
         "record": asked, "transaction": _chain("Ask", {}, {"id": "C-2", "item": "pears"})},
        {"name": "another enactment comes before duplicate", "rules": ["OUT-2", "OUT-7"], "protocol": "Race", "function": OUTCOME,
         "record": counted, "transaction": _race("Count", {"id": "R-2"}, {"n": 1, "box": {"w": 2}})},
        {"name": "refused: the sender does not know an input", "rules": ["OUT-6", "OUT-8"], "protocol": "Race", "function": OUTCOME,
         "record": start, "transaction": ROUND_1},
        {"name": "refused: the sender already knows two outputs", "rules": ["OUT-8", "ORD-1"], "protocol": "Race",
         "function": OUTCOME, "record": counted, "transaction": _race("Count", ID, {"n": 9, "box": {"w": 9}})},
        {"name": "refused: the sender knows a parameter that the message adorns nil", "rules": ["OUT-8"], "protocol": "Race",
         "function": OUTCOME, "record": remarked, "transaction": CLOSE_1},
        {"name": "accepted: the sender does not know the parameter that the message adorns nil", "rules": ["OUT-8", "OUT-2"],
         "protocol": "Race", "function": OUTCOME, "record": one_round, "transaction": CLOSE_1},
        {"name": "conflict: a second value from a sender that has not seen the first", "rules": ["OUT-9", "OUT-10", "OUT-2"],
         "protocol": "Race", "function": OUTCOME, "record": left, "transaction": RIGHT},
        {"name": "accepted: an equal value from a sender that has not seen the first", "rules": ["OUT-10"],
         "protocol": "Race", "function": OUTCOME, "record": left, "transaction": _race("Right", ID, {"p": "from a"})},
        {"name": "conflict: two outputs for which one slot has two other values", "rules": ["OUT-10", "ORD-3"], "protocol": "Race",
         "function": OUTCOME, "record": counted, "transaction": TALLY},
        {"name": "conflict: two slots have the other value, in the order of their cells", "rules": ["OUT-10", "ORD-3"],
         "protocol": "Race", "function": OUTCOME, "record": one_round, "transaction": RIGHT},
        {"name": "accepted: a key that another message minted with the same value", "rules": ["OUT-10"], "protocol": "Race",
         "function": OUTCOME, "record": one_round, "transaction": LAP_1},
        {"name": "accepted: the same message mints another value of the key", "rules": ["OUT-10", "OUT-3"], "protocol": "Race",
         "function": OUTCOME, "record": one_round, "transaction": ROUND_2},
        {"name": "accepted: an input has the value that the sender has seen, in a message that only read it",
         "rules": ["OUT-3", "OUT-8"], "protocol": "Desk", "function": OUTCOME, "record": clerk_has_tell, "transaction": _desk("Echo", {})},
        {"name": "refused: the sender has not received the message that has its inputs", "rules": ["OUT-8", "ORD-1"],
         "protocol": "Desk", "function": OUTCOME, "record": nobody, "transaction": _desk("Echo", {})},

        # -- 9.5: the next record ------------------------------------------------------------------
        {"name": "an accepted outcome adds a cell, with the message and the key that it mints", "rules": ["ENG-2", "REC-22", "REC-9"],
         "protocol": "Race", "function": NEXT_RECORD, "record": counted, "outcome": accepted_round},
        {"name": "the record has each value in its normal form", "rules": ["ENG-2", "REC-9"], "protocol": "Chain",
         "function": NEXT_RECORD, "record": asked, "outcome": ENGINES["Chain"].decide(asked, QUOTE_1)},
        {"name": "the first message gives the value of a minted entry key", "rules": ["ENG-2", "REC-15"], "protocol": "Chain",
         "function": NEXT_RECORD, "record": nothing, "outcome": ENGINES["Chain"].decide(nothing, ASK)},
        {"name": "a cell is added before a cell that the record has", "rules": ["ENG-2", "REC-22"], "protocol": "Race",
         "function": NEXT_RECORD, "record": only_round_2, "outcome": ENGINES["Race"].decide(only_round_2, ROUND_1)},
        {"name": "a value that the record has is not written again", "rules": ["ENG-2", "OUT-10"], "protocol": "Race",
         "function": NEXT_RECORD, "record": left, "outcome": ENGINES["Race"].decide(left, _race("Right", ID, {"p": "from a"}))},
        {"name": "an outcome that is not accepted changes nothing", "rules": ["ENG-1"], "protocol": "Race",
         "function": NEXT_RECORD, "record": left, "outcome": conflict},
        {"name": "the accepted outcome of a sent message adds the message and each of its values", "rules": ["ENG-2"],
         "protocol": "Desk", "function": NEXT_RECORD, "record": nobody, "outcome": ENGINES["Desk"].receive(nobody, sent_tell)},
        {"name": "two messages in the other order make the same record", "rules": ["UNI-1", "ENG-2"], "protocol": "Desk",
         "function": NEXT_RECORD, "record": only_quote, "outcome": ENGINES["Desk"].receive(only_quote, sent_ask)},
        # The outcome is accepted for ``left``; the record is ``left`` with one header or cell defect.
        refused_record("next record: refused, a record with no seed", "REC-1", without_seed, NEXT_RECORD),
        refused_record("next record: refused, a record of another protocol", "REC-2",
                       lambda r: r.update(protocol="sha256:" + "0" * 64), NEXT_RECORD),
        {**refused_record("next record: refused, a record of another protocol with an outcome that is not accepted", "REC-2",
                          lambda r: r.update(protocol="sha256:" + "0" * 64), NEXT_RECORD), "outcome": conflict},
        refused_record("next record: refused, a seed without an external parameter", "REC-3", lambda r: r.update(seed={}), NEXT_RECORD),
        refused_record("next record: refused, cells that are not a list", "REC-4", lambda r: r.update(cells={}), NEXT_RECORD),
        refused_record("next record: refused, an external entry key under entry", "REC-15",
                       lambda r: r.update(entry={"id": "R-1"}), NEXT_RECORD),
        {"name": "next record: refused, a record with a cell and without the value of a minted entry key",
         "rules": ["REC-15", "REC-10"], "protocol": "Chain", "function": NEXT_RECORD,
         "record": _changed(asked, lambda r: r.update(entry={})), "outcome": ENGINES["Chain"].decide(asked, QUOTE_1),
         "breaks": ["REC-15"]},
        refused_record("next record: refused, a cell with an extra member", "REC-16", lambda r: r["cells"][0].update(extra=1), NEXT_RECORD),

        # -- 9.6: the message templates of a role ----------------------------------------------------
        {"name": "a role that the protocol has not", "rules": ["TPL-1"], "protocol": "Race", "function": TEMPLATES,
         "record": left, "role": "nobody", "breaks": ["TPL-1"]},
        {"name": "two messages, by name", "rules": ["TPL-2", "TPL-3", "ORD-5"], "protocol": "Race", "function": TEMPLATES,
         "record": start, "role": "a"},
        {"name": "a message that reads what the role has seen and mints a key", "rules": ["TPL-2", "TPL-3"], "protocol": "Race",
         "function": TEMPLATES, "record": left, "role": "c"},
        {"name": "one message for two values of a key, in the order of the cells", "rules": ["TPL-3", "ORD-5"],
         "protocol": "Race", "function": TEMPLATES, "record": two_then_one, "role": "a"},
        {"name": "a role that has seen nothing it can answer", "rules": ["TPL-3"], "protocol": "Race", "function": TEMPLATES,
         "record": start, "role": "c"},
        {"name": "a message that mints an entry key, before the first message", "rules": ["TPL-3", "TPL-2"], "protocol": "Chain",
         "function": TEMPLATES, "record": nothing, "role": "a"},
        {"name": "a message that mints an entry key is not offered once the record has one", "rules": ["TPL-3"],
         "protocol": "Chain", "function": TEMPLATES, "record": asked, "role": "a"},

        {"name": "a role is offered a message that reads values it has seen in a message that only read one of them",
         "rules": ["TPL-3"], "protocol": "Desk", "function": TEMPLATES, "record": clerk_has_tell, "role": "clerk"},
        {"name": "an agent that has received nothing is offered no answer", "rules": ["TPL-3"], "protocol": "Desk",
         "function": TEMPLATES, "record": nobody, "role": "seller"},

        # -- 9.7: whether a record is done -------------------------------------------------------------
        {"name": "no whole binding yet", "rules": ["DON-1"], "protocol": "Race", "function": DONE, "record": counted},
        {"name": "each required parameter has a value", "rules": ["DON-1"], "protocol": "Race", "function": DONE, "record": closed},
        {"name": "a second round leaves a required parameter without a value", "rules": ["DON-1"], "protocol": "Race",
         "function": DONE, "record": two_rounds},
        {"name": "no task before the first message", "rules": ["DON-1"], "protocol": "Chain", "function": DONE, "record": nothing},
        {"name": "a chain of keys carried through", "rules": ["DON-1"], "protocol": "Chain", "function": DONE, "record": taken},
        {"name": "a binding that is part of no whole binding", "rules": ["DON-1"], "protocol": "Chain", "function": DONE,
         "record": second_quote},
        {"name": "a record that is not done, one message before it is", "rules": ["DON-1"], "protocol": "Chain", "function": DONE,
         "record": quoted},

        # -- 9.9: receiving a message ------------------------------------------------------------------
        {"name": "received: accepted, with each value in its normal form", "rules": ["RCV-5", "RCV-6", "OUT-1"], "protocol": "Desk",
         "function": RECEIVED, "record": nobody, "sent": _changed(sent_ask, lambda s: s["in"].update(limit=10.0))},
        {"name": "received: a message that arrives before the message that produced its input", "rules": ["RCV-5", "RCV-6"],
         "protocol": "Desk", "function": RECEIVED, "record": nobody, "sent": sent_tell},
        {"name": "received: duplicate", "rules": ["RCV-5"], "protocol": "Desk", "function": RECEIVED,
         "record": seller_has_ask, "sent": sent_ask},
        {"name": "received: duplicate, a value written in another form", "rules": ["RCV-5"], "protocol": "Desk", "function": RECEIVED,
         "record": buyer_has_quote, "sent": _changed(sent_quote, lambda s: s["out"].update(price="5.0"))},
        {"name": "received: refused, another value for an entry key", "rules": ["RCV-5", "OUT-7"], "protocol": "Desk",
         "function": RECEIVED, "record": nobody, "sent": _changed(sent_ask, lambda s: s["keys"].update(id="D-2"))},
        {"name": "received: refused, another value for an external parameter than the seed", "rules": ["RCV-5", "OUT-12", "OUT-6"],
         "protocol": "Desk", "function": RECEIVED, "record": nobody, "sent": _changed(sent_ask, lambda s: s["in"].update(limit=11))},
        {"name": "received: the two reasons, by the name of the parameter", "rules": ["OUT-12", "OUT-7", "ORD-1"], "protocol": "Desk",
         "function": RECEIVED, "record": nobody,
         "sent": _changed(sent_ask, lambda s: (s["keys"].update(id="D-2"), s["in"].update(limit=11)))},
        {"name": "received: another enactment comes before duplicate", "rules": ["RCV-5"], "protocol": "Desk", "function": RECEIVED,
         "record": seller_has_ask, "sent": _changed(sent_ask, lambda s: s["keys"].update(id="D-2"))},
        {"name": "received: conflict, a second value for a parameter", "rules": ["RCV-5", "OUT-10", "OUT-9"],
         "protocol": "Desk", "function": RECEIVED, "record": buyer_has_quote, "sent": sent_offer},
        {"name": "received: accepted, a second production with an equal value", "rules": ["OUT-10", "RCV-5"], "protocol": "Desk",
         "function": RECEIVED, "record": buyer_has_quote, "sent": sent_offer_same},
        {"name": "received: conflict with a slot that has the value as an input", "rules": ["OUT-10"], "protocol": "Desk",
         "function": RECEIVED, "record": clerk_has_tell, "sent": _changed(sent_ask, lambda s: s["out"].update(item="pears"))},
        {"name": "received: a slot of the record of another agent, which this record has not", "rules": ["UNI-2", "RCV-5"],
         "protocol": "Desk", "function": RECEIVED, "record": buyer_asked, "sent": sent_quote},
        {"name": "received: a slot of the record of another agent, which this record has", "rules": ["UNI-2", "RCV-5"],
         "protocol": "Desk", "function": RECEIVED, "record": seller_told, "sent": sent_ask},
        {"name": "a sent message that is no object", "rules": ["RCV-1", "OUT-4"], "protocol": "Desk", "function": RECEIVED,
         "record": nobody, "sent": "Ask"},
        {"name": "a sent message without its inputs and with a member more", "rules": ["RCV-1", "ORD-2"], "protocol": "Desk",
         "function": RECEIVED, "record": nobody, "sent": {**_desk("Ask", {"item": "figs"}), "extra": 1}},
        {"name": "a sent message for another protocol", "rules": ["RCV-2"], "protocol": "Desk", "function": RECEIVED,
         "record": nobody, "sent": _changed(sent_ask, lambda s: s.update(protocol="sha256:" + "0" * 64))},
        {"name": "a sent message for a message that the protocol has not", "rules": ["RCV-2"], "protocol": "Desk",
         "function": RECEIVED, "record": nobody, "sent": _changed(sent_ask, lambda s: s.update(message="Nope"))},
        {"name": "a sent message with wrong names and wrong types under keys, in and out", "rules": ["RCV-3", "RCV-4", "ORD-2"],
         "protocol": "Desk", "function": RECEIVED, "record": nobody,
         "sent": {"protocol": DESK, "message": "Quote", "keys": {"id": 7, "zz": 1}, "in": {}, "out": {"price": 5, "aa": 1}}},
    ]


def _answer(vector: dict[str, Any]) -> Any:
    """What the reference engine gives for *vector*: the value that the
    function returns, or the word ``refused`` with the rules it names."""
    engine = ENGINES[vector["protocol"]]
    try:
        match vector["function"]:
            case "outcome":
                return engine.decide(vector["record"], vector["transaction"])
            case "next record":
                return engine.apply(vector["record"], vector["outcome"])
            case "templates":
                return engine.enabled(vector["record"], vector["role"])
            case "done":
                return engine.done(vector["record"])
            case "received":
                return engine.receive(vector["record"], vector["sent"])
            case other:
                raise AssertionError(f"{other!r} is not a function of an engine")
    except (InvalidRecord, UnknownRole) as refused:
        return [REFUSED, refused.answer()["rules"]]


def build_vectors() -> dict[str, Any]:
    vectors = []
    for case in _cases():
        vector = copy.deepcopy(case)
        given = _answer(case)
        if "breaks" in case:
            assert isinstance(given, list) and given[0] == REFUSED, (case["name"], given)
            vector["answer"] = REFUSED
        else:
            assert not (isinstance(given, list) and given[:1] == [REFUSED]), (case["name"], given)
            vector["answer"] = given
        vectors.append(vector)
    return {
        "description": (
            "Calls of the functions of an engine and the answer to each (CONF-2; the specification, sections 9 and 10). "
            "A vector names a protocol of this file, a function (outcome, next record, templates, done, received), the inputs of the "
            "function and the answer. An engine passes a vector when its answer is equal to 'answer' as JSON values. Where "
            "'answer' is the word 'refused', 'breaks' lists every rule that the input breaks, and an engine passes when it "
            "refuses the input and names one or more of those rules and no other. 'rules' lists the rules that the vector tests."
        ),
        "protocols": {name: protocol.to_body() for name, protocol in PROTOCOLS.items()},
        "vectors": vectors,
    }


VECTORS = build_vectors()["vectors"]


def test_the_vectors_file_is_what_the_cases_build() -> None:
    assert json.loads(VECTORS_PATH.read_text(encoding="utf-8")) == json.loads(json.dumps(build_vectors()))


def test_each_vector_has_a_name_of_its_own_and_the_members_of_its_function() -> None:
    names = [vector["name"] for vector in VECTORS]
    assert len(names) == len(set(names))
    inputs = {"outcome": {"record", "transaction"}, "next record": {"record", "outcome"}, "templates": {"record", "role"},
              "done": {"record"}, "received": {"record", "sent"}}
    for vector in VECTORS:
        assert vector["function"] in FUNCTIONS
        expected = {"name", "rules", "protocol", "function", "answer"} | inputs[vector["function"]]
        if vector["answer"] == REFUSED:
            expected |= {"breaks"}
        assert set(vector) == expected, vector["name"]
        assert vector["protocol"] in PROTOCOLS


@pytest.mark.parametrize("vector", VECTORS, ids=[vector["name"] for vector in VECTORS])
def test_the_reference_engine_passes_each_vector(vector: dict[str, Any]) -> None:
    """Read from the file, as another implementation reads it: the protocol
    from its body, the inputs as they are written."""
    held = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    [written] = [v for v in held["vectors"] if v["name"] == vector["name"]]
    engine = Engine(Protocol.from_body(held["protocols"][written["protocol"]]))
    try:
        match written["function"]:
            case "outcome":
                given: Any = engine.decide(written["record"], written["transaction"])
            case "next record":
                given = engine.apply(written["record"], written["outcome"])
            case "templates":
                given = engine.enabled(written["record"], written["role"])
            case "received":
                given = engine.receive(written["record"], written["sent"])
            case _:
                given = engine.done(written["record"])
    except (InvalidRecord, UnknownRole) as refused:
        assert written["answer"] == REFUSED, written["name"]
        named = refused.answer()["rules"]
        assert len(named) > 0 and all(rule in written["breaks"] for rule in named)
        return
    assert written["answer"] != REFUSED, written["name"]
    assert same_value(given, written["answer"]) and given == written["answer"]


def _rules_of_section_9() -> list[str]:
    text = SPECIFICATION.read_text(encoding="utf-8")
    section = text[text.index("## 9. The engine"):text.index("## 10. ")]
    return re.findall(r"^\*\*([A-Z]+-[0-9]+)\.\*\*", section, flags=re.MULTILINE)


def test_every_rule_of_section_9_has_a_vector() -> None:
    tested = {rule for vector in VECTORS for rule in vector["rules"]}
    rules = _rules_of_section_9()
    assert len(rules) == 49
    assert sorted(tested) == sorted(rules)


def test_two_messages_in_two_orders_make_one_record() -> None:
    """``UNI-1``: the answer of the vector that adds ``Ask`` after ``Quote``
    is the record of the vectors that have ``Quote`` after ``Ask``."""
    [other_order] = [v for v in VECTORS if v["name"] == "two messages in the other order make the same record"]
    [this_order] = [v for v in VECTORS if v["name"] == "received: conflict, a second value for a parameter"]
    assert other_order["answer"] == this_order["record"]
    assert json.dumps(other_order["answer"], sort_keys=True) == json.dumps(this_order["record"], sort_keys=True)


def test_a_refused_record_breaks_each_rule_that_its_vector_lists() -> None:
    """``breaks`` lists every rule that the record breaks.  One vector
    breaks two: the reference engine names the first that it finds."""
    two = [v["name"] for v in VECTORS if v.get("breaks") and len(v["breaks"]) > 1]
    assert two == ["a message of a round whose value is in the cell of another round"]


def test_each_of_the_five_outcomes_and_each_reason_and_problem_is_an_answer_of_a_vector() -> None:
    for function in (OUTCOME, RECEIVED):
        answers = [v["answer"] for v in VECTORS if v["function"] == function and v["answer"] != REFUSED]
        assert {answer["outcome"] for answer in answers} == {"accepted", "duplicate", "refused", "malformed", "conflict"}
        problems = {p["problem"] for answer in answers for p in answer.get("problems", [])}
        assert problems == {"missing", "not expected", "wrong type", "another protocol", "unknown message"}
    reasons = {r["reason"] for v in VECTORS if v["function"] == OUTCOME and v["answer"] != REFUSED for r in v["answer"].get("reasons", [])}
    assert reasons == {"unknown", "already known", "must be unknown", "another enactment"}
    reasons = {r["reason"] for v in VECTORS if v["function"] == RECEIVED and v["answer"] != REFUSED for r in v["answer"].get("reasons", [])}
    assert reasons == {"another enactment", "another seed"}
    assert {v["answer"] for v in VECTORS if v["function"] == DONE and v["answer"] != REFUSED} == {True, False}


def test_the_file_of_vectors_is_not_nested_deeper_than_a_document_may_be() -> None:
    assert not nests_deeper_than(json.loads(VECTORS_PATH.read_text(encoding="utf-8")), 64)


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/engine/test_vectors.py --write")
    VECTORS_PATH.parent.mkdir(exist_ok=True)
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {VECTORS_PATH}")
