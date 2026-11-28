"""A record of the wrong form is refused, with the rule that it breaks.

The specification's section 9.1: a record has a form (``REC-1`` to
``REC-8``), and every engine refuses a record that breaks one of those rules
(``REC-10``), with the answer ``{"record": "refused", "rules": [...]}``.  The
values inside a record are the caller's to keep (``REC-9``): no engine has to
check them, and the reference does not (Richard, 2026-11-28: "Yes, form
only").
"""

from __future__ import annotations

import ast
import copy
import re
from pathlib import Path
from typing import Any, Callable

import pytest

from flint.ail import Compiler, parse_charter
from flint.engine import Engine, InvalidRecord

ROOT = Path(__file__).parents[2]

RACE = """protocol Race {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; p: String; }
  messages {
    a -> c.Left { in id; out p; }
    b -> c.Right { in id; out p; }
  }
}"""

PROTOCOL = Compiler([]).compile_one(parse_charter(RACE), "Race", RACE)
ENGINE = Engine(PROTOCOL)
LEFT = {"protocol": PROTOCOL.content_hash, "message": "Left", "keys": {"id": "R-1"}, "out": {"p": "from a"}}
RIGHT = {"protocol": PROTOCOL.content_hash, "message": "Right", "keys": {"id": "R-1"}, "out": {"p": "from b"}}


def _record() -> dict[str, Any]:
    """A record of the protocol with one slot."""
    start = ENGINE.initial_record({"id": "R-1"})
    return copy.deepcopy(ENGINE.apply(start, ENGINE.decide(start, LEFT)))


def _without(record: dict[str, Any], member: str) -> None:
    del record[member]


# The rule, what is wrong, and the change to a good record that makes it so.
CASES: list[tuple[str, str, Callable[[dict[str, Any]], Any]]] = [
    ("REC-1", "a member more", lambda r: r.update(extra=1)),
    ("REC-1", "no seed", lambda r: _without(r, "seed")),
    ("REC-2", "the hash of another protocol", lambda r: r.update(protocol="sha256:" + "0" * 64)),
    ("REC-3", "a seed without an external parameter", lambda r: r.update(seed={})),
    ("REC-3", "a seed with another name", lambda r: r["seed"].update(other=1)),
    ("REC-3", "a seed that is no object", lambda r: r.update(seed=["R-1"])),
    ("REC-4", "slots that are no list", lambda r: r.update(slots={})),
    ("REC-5", "a slot with a member more", lambda r: r["slots"][0].update(extra=1)),
    ("REC-5", "a slot that is no object", lambda r: r["slots"].append("Left")),
    ("REC-6", "a slot of a message that the protocol has not", lambda r: r["slots"][0].update(message="Nope")),
    ("REC-7", "a slot without a key of its message", lambda r: r["slots"][0].update(keys={})),
    ("REC-8", "a slot with an output that its message has not", lambda r: r["slots"][0]["out"].update(n=1)),
]


def test_the_record_of_the_cases_is_a_record() -> None:
    assert ENGINE.decide(_record(), RIGHT)["outcome"] == "conflict"


@pytest.mark.parametrize(("rule", "what", "change"), CASES, ids=[f"{rule} {what}" for rule, what, _ in CASES])
def test_every_function_that_takes_a_record_refuses_one_of_the_wrong_form(
    rule: str, what: str, change: Callable[[dict[str, Any]], Any],
) -> None:
    record = _record()
    change(record)
    for call in (
        lambda: ENGINE.decide(record, RIGHT),
        lambda: ENGINE.step(record, RIGHT),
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
    seed or in a slot is not refused: the engine gives an outcome, and the
    specification defines none for such a record."""
    record = _record()
    record["seed"]["id"] = 7
    assert ENGINE.decide(record, RIGHT)["outcome"] in ("refused", "conflict", "accepted", "duplicate")
    record = _record()
    record["slots"][0]["out"]["p"] = 7
    assert ENGINE.decide(record, RIGHT)["outcome"] == "conflict"


def test_the_next_record_reads_no_protocol_and_checks_what_it_can() -> None:
    """``apply`` is defined for an outcome that ``decide`` gave for the same
    record, so the record's form was checked then.  It reads no protocol;
    of a record it checks the members and that the slots are a list."""
    outcome = ENGINE.decide(ENGINE.initial_record({"id": "R-1"}), LEFT)
    with pytest.raises(InvalidRecord) as refused:
        Engine.apply({"protocol": PROTOCOL.content_hash, "seed": {"id": "R-1"}}, outcome)     # type: ignore[typeddict-item]
    assert refused.value.rules == ["REC-1"]
    with pytest.raises(InvalidRecord) as refused:
        Engine.apply({"protocol": PROTOCOL.content_hash, "seed": {"id": "R-1"}, "slots": {}}, outcome)     # type: ignore[typeddict-item]
    assert refused.value.rules == ["REC-4"]


def test_each_rule_of_a_records_form_has_one_check_named_by_its_identifier() -> None:
    """``REC-3`` is checked by ``_check_rec_3`` and by no other function, as
    the rules of section 5 are in the model."""
    raised: list[tuple[str, str]] = []
    for path in sorted((ROOT / "src" / "flint" / "engine").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef):
                continue
            for node in ast.walk(function):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "InvalidRecord" and node.args:
                    rule = node.args[0]
                    assert isinstance(rule, ast.Constant) and isinstance(rule.value, str)
                    raised.append((function.name, rule.value))
    assert sorted(raised) == sorted((f"_check_rec_{n}", f"REC-{n}") for n in range(1, 9))


def test_the_rules_of_a_record_are_rules_of_the_specification() -> None:
    text = (ROOT / "docs" / "specification.md").read_text(encoding="utf-8")
    written = set(re.findall(r"^\*\*(REC-[0-9]+)\.\*\*", text, flags=re.MULTILINE))
    assert written == {f"REC-{n}" for n in range(1, 11)}
    assert {rule for rule, _, _ in CASES} == {f"REC-{n}" for n in range(1, 9)}
