"""A record of the wrong form is refused, with the rule that it breaks.

Specification section 9.1: a record has a canonical cell form (``REC-1`` to
``REC-4`` and ``REC-15`` to ``REC-22``), and every engine refuses a record that
breaks one of those rules (``REC-10``), returning ``{"record": "refused",
"rules": [...]}``.  Value types inside a record are the caller's responsibility
(``REC-9``): the engine checks structural form only.

Each entry key is stored once under ``entry``, and each other value is stored
once in the cell for its home keys; rules ``REC-20``, ``REC-21``, and
``REC-22`` verify value/message consistency and canonical ordering.
"""

from __future__ import annotations

import ast
import copy
import re
from pathlib import Path
from typing import Any, Callable

import pytest

from charter.ail import Compiler, parse_charter
from charter.engine import Engine, InvalidOutcome, InvalidRecord

ROOT = Path(__file__).parents[2]

RACE = """protocol Race {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; r: String @key; p: String; q: String; }
  messages {
    a -> c.Left { in id; out p; }
    b -> c.Right { in id; out p; }
    a -> c.More { in id; out q; }
    c -> a.Round { in id; in p; out r; }
  }
}"""

PROTOCOL = Compiler().compile_one(parse_charter(RACE), "Race", RACE)
ENGINE = Engine(PROTOCOL)
HASH = PROTOCOL.content_hash
LEFT = {"protocol": HASH, "message": "Left", "keys": {"id": "R-1"}, "out": {"p": "from a"}}
RIGHT = {"protocol": HASH, "message": "Right", "keys": {"id": "R-1"}, "out": {"p": "from b"}}
MORE = {"protocol": HASH, "message": "More", "keys": {"id": "R-1"}, "out": {"q": "more"}}
ROUND = {"protocol": HASH, "message": "Round", "keys": {"id": "R-1"}, "out": {"r": "1"}}


def _record(*transactions: dict[str, Any]) -> dict[str, Any]:
    """The record after each of *transactions* is accepted."""
    record = ENGINE.initial_record({"id": "R-1"})
    for transaction in transactions:
        record = ENGINE.apply(record, ENGINE.decide(record, transaction))
    return copy.deepcopy(record)


def _good() -> dict[str, Any]:
    """A record with two cells: the cell of the task, with ``Left`` and
    ``More`` and their values, and the cell of the round ``1``, with
    ``Round``."""
    return _record(LEFT, MORE, ROUND)


def test_the_record_of_the_cases_is_this_record() -> None:
    assert _good() == {
        "protocol": HASH,
        "seed": {"id": "R-1"},
        "entry": {},
        "cells": [
            {"keys": {}, "values": {"p": "from a", "q": "more"}, "messages": ["Left", "More"]},
            {"keys": {"r": "1"}, "values": {}, "messages": ["Round"]},
        ],
    }
    assert ENGINE.decide(_good(), RIGHT)["outcome"] == "conflict"


def _without(record: dict[str, Any], member: str) -> None:
    del record[member]


CHECKED = (1, 2, 3, 4, 15, 16, 17, 18, 19, 20, 21, 22)
"""The rules of a record that an engine checks, by number.  ``REC-9`` is not
checked, and ``REC-10`` says what an engine does."""

# The rule, what is wrong, and the change to the good record that makes it so.
# Each change breaks that rule and no other.
CASES: list[tuple[str, str, Callable[[dict[str, Any]], Any]]] = [
    ("REC-1", "a member more", lambda r: r.update(extra=1)),
    ("REC-1", "no seed", lambda r: _without(r, "seed")),
    ("REC-1", "slots in place of cells", lambda r: (_without(r, "cells"), _without(r, "entry"), r.update(slots=[]))),
    ("REC-2", "the hash of another protocol", lambda r: r.update(protocol="sha256:" + "0" * 64)),
    ("REC-3", "a seed without an external parameter", lambda r: r.update(seed={})),
    ("REC-3", "a seed with another name", lambda r: r["seed"].update(other=1)),
    ("REC-3", "a seed that is no object", lambda r: r.update(seed=["R-1"])),
    ("REC-4", "cells that are no list", lambda r: r.update(cells={})),
    ("REC-15", "an entry that is no object", lambda r: r.update(entry=[])),
    ("REC-15", "an external entry key under entry", lambda r: r.update(entry={"id": "R-1"})),
    ("REC-16", "a cell with a member more", lambda r: r["cells"][0].update(extra=1)),
    ("REC-16", "a cell that is no object", lambda r: r["cells"].append("Left")),
    ("REC-16", "a cell whose keys are no object", lambda r: r["cells"][1].update(keys=["r"])),
    ("REC-16", "a cell whose messages are no list", lambda r: r["cells"][1].update(messages="Round")),
    ("REC-17", "a message that the protocol has not", lambda r: r["cells"][0]["messages"].append("Nope")),
    ("REC-17", "a name that is no string", lambda r: r["cells"][0]["messages"].append(["Left"])),
    ("REC-17", "a message of the task in the cell of a round", lambda r: r["cells"][1]["messages"].insert(0, "Left")),
    ("REC-18", "a value of the task also in the cell of a round", lambda r: r["cells"][1]["values"].update(p="from a")),
    ("REC-18", "a key among the values of a cell", lambda r: r["cells"][1]["values"].update(r="1")),
    ("REC-19", "a cell with no message and no value", lambda r: r["cells"].append({"keys": {"r": "9"}, "values": {}, "messages": []})),
    ("REC-20", "a message without the value of its output", lambda r: r["cells"][0]["values"].pop("q")),
    ("REC-20", "a message without the value of an input", lambda r: (r["cells"][0]["values"].pop("p"), r["cells"][0]["messages"].remove("Left"))),
    ("REC-21", "a value that no message has", lambda r: r["cells"][0]["messages"].remove("More")),
    ("REC-22", "two cells in the other order", lambda r: r["cells"].reverse()),
    ("REC-22", "two cells at the same keys", lambda r: r["cells"].append(copy.deepcopy(r["cells"][1]))),
    ("REC-22", "the messages of a cell in the other order", lambda r: r["cells"][0]["messages"].reverse()),
    ("REC-22", "a message twice in a cell", lambda r: r["cells"][1]["messages"].append("Round")),
]


@pytest.mark.parametrize(("rule", "what", "change"), CASES, ids=[f"{rule} {what}" for rule, what, _ in CASES])
def test_every_function_that_takes_a_record_refuses_one_of_the_wrong_form(
    rule: str, what: str, change: Callable[[dict[str, Any]], Any],
) -> None:
    record = _good()
    change(record)
    for call in (
        lambda: ENGINE.decide(record, RIGHT),
        lambda: ENGINE.step(record, RIGHT),
        lambda: ENGINE.receive(record, {**RIGHT, "in": {}}),
        lambda: ENGINE.enabled(record, "b"),
        lambda: ENGINE.done(record),
    ):
        with pytest.raises(InvalidRecord) as refused:
            call()
        assert refused.value.rules == [rule], what
        assert refused.value.answer() == {"record": "refused", "rules": [rule]}
        assert isinstance(refused.value, ValueError) and len(str(refused.value)) > 0


def test_the_values_inside_a_record_are_not_checked() -> None:
    """``REC-9`` is the caller's to keep.  A value of the wrong type in the
    seed or in a cell is not refused: the engine gives an outcome, and the
    specification defines none for such a record."""
    record = _good()
    record["seed"]["id"] = 7
    assert ENGINE.decide(record, RIGHT) == {"outcome": "refused", "reasons": [{"parameter": "id", "reason": "another enactment"}]}
    record = _good()
    record["cells"][0]["values"]["p"] = 7
    assert ENGINE.decide(record, RIGHT)["outcome"] == "conflict"


def test_two_cells_are_two_places_when_the_values_of_their_keys_are_not_equal() -> None:
    """The place of a cell is compared with the equality of the
    specification's section 6, not with the host's: ``true`` and ``1`` are
    two values of the type ``JSON``, and a round at each is a cell each
    (``JsonRound`` of ``docs/theory/compact_record_proofs.md``)."""
    source = """protocol JsonRound {
      roles { a: Agent; b: Agent; }
      bindings { t: String @external @key; r: JSON @key; p: String; }
      messages { a -> b.Start { in t; out r; } b -> a.Report { in t; in r; out p; } }
    }"""
    protocol = Compiler().compile_one(parse_charter(source), "JsonRound", source)
    engine = Engine(protocol)
    record = engine.initial_record({"t": "T"})
    for value in (True, 1):
        start = {"protocol": protocol.content_hash, "message": "Start", "keys": {"t": "T"}, "out": {"r": value}}
        record = engine.apply(record, engine.decide(record, start))
    assert [cell["keys"] for cell in record["cells"]] == [{"r": 1}, {"r": True}]
    assert [type(cell["keys"]["r"]) for cell in record["cells"]] == [int, bool]
    report = {"protocol": protocol.content_hash, "message": "Report", "keys": {"t": "T", "r": True}, "out": {"p": "P"}}
    record = engine.apply(record, engine.decide(record, report))
    assert record["cells"][0]["values"] == {} and record["cells"][1]["values"] == {"p": "P"}
    # The value at ``true`` is not the value at ``1``: a record with the
    # message at the one and the value at the other is refused.
    apart = copy.deepcopy(record)
    apart["cells"][0]["values"], apart["cells"][1]["values"] = {"p": "P"}, {}
    with pytest.raises(InvalidRecord) as refused:
        engine.done(apart)
    assert refused.value.rules == ["REC-20"]


def test_the_next_record_checks_the_form_of_what_it_is_handed() -> None:
    """``apply`` validates the record's header and the shape of each cell
    (``REC-1`` to ``REC-4``, ``REC-15``, ``REC-16``).  ``decide`` and
    ``receive`` validate the remaining rules before returning an outcome.
    An accepted outcome that conflicts with the record raises
    ``InvalidOutcome``."""
    start = ENGINE.initial_record({"id": "R-1"})
    outcome = ENGINE.decide(start, LEFT)
    with pytest.raises(InvalidRecord) as refused:
        ENGINE.apply({"protocol": HASH, "seed": {"id": "R-1"}}, outcome)     # type: ignore[typeddict-item]
    assert refused.value.rules == ["REC-1"]
    with pytest.raises(InvalidRecord) as refused:
        ENGINE.apply({"protocol": HASH, "seed": {"id": "R-1"}, "entry": {}, "cells": {}}, outcome)     # type: ignore[typeddict-item]
    assert refused.value.rules == ["REC-4"]
    with pytest.raises(InvalidRecord) as refused:
        ENGINE.apply({"protocol": HASH, "seed": {"id": "R-1"}, "entry": {}, "cells": ["Left"]}, outcome)     # type: ignore[list-item]
    assert refused.value.rules == ["REC-16"]
    for seed in ({}, {"id": "R-1", "other": 1}, None):
        with pytest.raises(InvalidRecord) as refused:
            ENGINE.apply({**start, "seed": seed}, outcome)     # type: ignore[typeddict-item]
        assert refused.value.rules == ["REC-3"]
    for entry in ([], 5, None, {"id": "R-1"}):
        with pytest.raises(InvalidRecord) as refused:
            ENGINE.apply({**start, "entry": entry}, outcome)     # type: ignore[typeddict-item]
        assert refused.value.rules == ["REC-15"]

    has_left = ENGINE.apply(start, outcome)
    with pytest.raises(InvalidOutcome, match="already has the message 'Left'"):
        ENGINE.apply(has_left, outcome)
    with pytest.raises(InvalidOutcome, match="another value for 'p'"):
        ENGINE.apply(has_left, {"outcome": "accepted", "message": "Right", "keys": {"id": "R-1"}, "in": {}, "out": {"p": "from b"}})
    with pytest.raises(InvalidOutcome, match="'Nope' is not a message"):
        ENGINE.apply(start, {"outcome": "accepted", "message": "Nope", "keys": {"id": "R-1"}, "in": {}, "out": {}})
    with pytest.raises(InvalidOutcome, match="its 'out' has a value for each of"):
        ENGINE.apply(start, {"outcome": "accepted", "message": "Left", "keys": {"id": "R-1"}, "in": {}, "out": {}})


def test_apply_rejects_a_record_of_another_version_of_the_protocol() -> None:
    """Both versions declare ``X`` and ``Y`` identically, and the second adds
    ``Z``.  If ``apply`` accepted the first version's record, a ``Y`` decided
    under the second version would produce a record that is valid under the
    first, and no later check would detect the mix-up."""
    source = """protocol P {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key; p: String; q: String; r: String; }
      messages { a -> b.X { out id; out p; } b -> a.Y { in id; in p; out q; } %s }
    }"""
    first, second = (
        Engine(Compiler().compile_one(parse_charter(text), "P", text))
        for text in (source.replace(" r: String;", "") % "", source % "b -> a.Z { in id; in p; out r; }")
    )

    def after_x(engine: Engine) -> Any:
        x = {"protocol": engine.rules.hash, "message": "X", "keys": {}, "out": {"id": "I", "p": "one"}}
        return engine.step(engine.initial_record({}), x)["record"]

    of_first, of_second = after_x(first), after_x(second)
    assert {**of_first, "protocol": None} == {**of_second, "protocol": None}
    for message, out in (("Y", {"q": "two"}), ("Z", {"r": "three"})):
        accepted = second.decide(of_second, {"protocol": second.rules.hash, "message": message, "keys": {"id": "I"}, "out": out})
        assert accepted["outcome"] == "accepted"
        for outcome in (accepted, {"outcome": "duplicate"}):
            with pytest.raises(InvalidRecord) as refused:
                second.apply(of_first, outcome)     # type: ignore[arg-type]
            assert refused.value.rules == ["REC-2"]


def test_the_next_record_does_not_change_the_record_that_it_is_handed() -> None:
    before = _good()
    kept = copy.deepcopy(before)
    after = ENGINE.apply(before, ENGINE.decide(before, {"protocol": HASH, "message": "Round", "keys": {"id": "R-1"}, "out": {"r": "0"}}))
    assert before == kept
    assert [cell["keys"] for cell in after["cells"]] == [{}, {"r": "0"}, {"r": "1"}]


def test_each_rule_of_a_records_form_has_one_check_named_by_its_identifier() -> None:
    """``REC-3`` is checked by ``_check_rec_3`` and by no other function, as
    the rules of section 5 are in the model."""
    raised: list[tuple[str, str]] = []
    for path in sorted((ROOT / "src" / "charter" / "engine").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef):
                continue
            for node in ast.walk(function):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "InvalidRecord" and node.args:
                    rule = node.args[0]
                    assert isinstance(rule, ast.Constant) and isinstance(rule.value, str)
                    raised.append((function.name, rule.value))
    assert sorted(raised) == sorted((f"_check_rec_{n}", f"REC-{n}") for n in CHECKED)


def test_the_rules_of_a_record_are_rules_of_the_specification() -> None:
    text = (ROOT / "docs" / "specification.md").read_text(encoding="utf-8")
    written = set(re.findall(r"^\*\*(REC-[0-9]+)\.\*\*", text, flags=re.MULTILINE))
    assert written == {f"REC-{n}" for n in (1, 2, 3, 4, 9, 10, 15, 16, 17, 18, 19, 20, 21, 22)}
    assert {rule for rule, _, _ in CASES} == {f"REC-{n}" for n in CHECKED}


ORDER = """protocol Order {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; item: String; price: String; }
  messages {
    a -> b.Ask { out id; out item; }
    b -> a.Quote { in id; in item; out price; }
  }
}"""


def test_a_record_has_one_value_for_an_entry_key_that_a_message_mints() -> None:
    """``id`` is an entry key that ``Ask`` mints; the seed has no value for
    it.  The record has the value once, under ``entry``, from the first
    message.  A second ``Ask`` at another value is refused.  A record with
    cells and without that value, or with a value more, is refused by each
    function, with ``REC-15``."""
    protocol = Compiler().compile_one(parse_charter(ORDER), "Order", ORDER)
    engine = Engine(protocol)
    ask = {"protocol": protocol.content_hash, "message": "Ask", "keys": {}, "out": {"id": "A", "item": "apples"}}
    quote = {"protocol": protocol.content_hash, "message": "Quote", "keys": {"id": "A"}, "out": {"price": "2"}}
    more = {"protocol": protocol.content_hash, "message": "Quote", "keys": {"id": "A"}, "out": {"price": "3"}}
    sent = {"protocol": protocol.content_hash, "message": "Quote", "keys": {"id": "A"}, "in": {"item": "apples"}, "out": {"price": "2"}}
    record = engine.initial_record({})
    assert record["entry"] == {}
    for transaction in (ask, quote):
        record = engine.apply(record, engine.decide(record, transaction))
    assert record["entry"] == {"id": "A"}
    assert engine.done(record)
    second = {"protocol": protocol.content_hash, "message": "Ask", "keys": {}, "out": {"id": "B", "item": "pears"}}
    assert engine.decide(record, second) == {"outcome": "refused", "reasons": [{"parameter": "id", "reason": "another enactment"}]}

    without = copy.deepcopy(record)
    without["entry"] = {}
    one_more = copy.deepcopy(record)
    one_more["entry"]["item"] = "apples"
    before_the_first = engine.initial_record({})
    before_the_first["entry"] = {"id": "A"}
    for wrong in (without, one_more, before_the_first):
        for call in (
            lambda: engine.decide(wrong, more),
            lambda: engine.step(wrong, more),
            lambda: engine.receive(wrong, sent),
            lambda: engine.enabled(wrong, "b"),
            lambda: engine.done(wrong),
        ):
            with pytest.raises(InvalidRecord) as refused:
                call()
            assert refused.value.answer() == {"record": "refused", "rules": ["REC-15"]}


def test_a_role_that_the_protocol_has_not_is_refused_with_its_rule() -> None:
    """The specification's ``TPL-1``: the answer is
    ``{"role": "refused", "rules": ["TPL-1"]}``, and no list of templates."""
    from charter.engine import UnknownRole

    with pytest.raises(UnknownRole) as refused:
        ENGINE.enabled(_record(LEFT), "nobody")
    assert refused.value.rules == ["TPL-1"]
    assert refused.value.answer() == {"role": "refused", "rules": ["TPL-1"]}
    assert [template["message"] for template in ENGINE.enabled(_record(LEFT), "c")] == ["Round"]
    assert ENGINE.enabled(_record(), "c") == []


def test_section_9_has_these_rules() -> None:
    """The identifiers of the rules of section 9, so that a rule that is
    added or removed is seen here."""
    text = (ROOT / "docs" / "specification.md").read_text(encoding="utf-8")
    section = text[text.index("## 9. The engine"):text.index("## Appendix A. ")]
    written = re.findall(r"^\*\*([A-Z]+-[0-9]+)\.\*\*", section, flags=re.MULTILINE)
    assert len(written) == len(set(written))
    expected = (
        [f"REC-{n}" for n in (1, 2, 3, 4, 9, 10, 15, 16, 17, 18, 19, 20, 21, 22)]
        + [f"TRN-{n}" for n in range(1, 7)] + [f"OUT-{n}" for n in range(1, 11)] + ["OUT-12"]
        + ["ENG-1", "ENG-2"] + ["TPL-1", "TPL-2", "TPL-3"] + ["DON-1"] + [f"ORD-{n}" for n in (1, 2, 3, 5)]
        + [f"RCV-{n}" for n in range(1, 7)] + ["UNI-1", "UNI-2"]
    )
    assert sorted(written) == sorted(expected)
