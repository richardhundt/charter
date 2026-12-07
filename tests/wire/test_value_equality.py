"""Equality of two values (``charter.model.values``), and the rules that use it.

Decided on 2026-11-25 (``docs/founding.md``): two values are equal when they
are of the same JSON type and the same value.  The rules as borrowed compared
with Python's equality, under which ``True == 1``: with a seed ``p = true``
of type ``JSON`` both ``Read(true)`` and ``Read(1)`` were enabled, and an
engine in another language would have disagreed
(``docs/theory/slot_rebuild_proofs.md``, ``JsonRead``).

The first tests are the definition, case by case.  The rest hold each rule
that compares values to it: agreement and enablement, insertion, a repeat,
and completion.
"""

from __future__ import annotations

from typing import Any

import pytest

from charter.ail import Charters
from charter.verifier.history import (
    History,
    Instance,
    Refused,
    blockers,
    enabled_candidates,
    give,
    insert,
    is_done,
    is_enabled,
    tasks,
)
from charter.model.protocol import Protocol
from charter.model.values import among, same_value
from tests.support import validate_out_values


@pytest.mark.parametrize(("a", "b", "equal"), [
    (True, True, True), (False, False, True), (True, False, False),
    (True, 1, False), (False, 0, False), (1, True, False), (True, 1.0, False), (True, "true", False),
    (1, 1, True), (1, 1.0, True), (1.0, 1, True), (0, -0.0, True), (1, 2, False), (0.1, 0.1, True),
    # Two numbers are compared as doubles: beyond 2^53 two integers can be one double.
    (2**60, 2**60 + 1, True), (2**53, 2**53 + 1, True), (2**53 - 1, 2**53, False), (2**53 + 1, float(2**53), True),
    ("a", "a", True), ("a", "A", False), ("1", 1, False), ("", None, False),
    (None, None, True), (None, 0, False), (None, False, False), (None, [], False), (None, {}, False),
    ([], [], True), ([1, 2], [1, 2], True), ([1, 2], [2, 1], False), ([1], [1, 1], False), ([True], [1], False),
    ([1.0], [1], True), ([], {}, False), ([], "", False),
    ({}, {}, True), ({"a": 1, "b": 2}, {"b": 2, "a": 1}, True), ({"a": 1}, {"a": 1, "b": 2}, False),
    ({"a": True}, {"a": 1}, False), ({"a": {"b": [None, 1]}}, {"a": {"b": [None, 1.0]}}, True),
    ({"a": {"b": [None, True]}}, {"a": {"b": [None, 1]}}, False), ({"a": None}, {}, False),
], ids=lambda v: None)
def test_the_definition(a: Any, b: Any, equal: bool) -> None:
    assert same_value(a, b) is equal
    assert same_value(b, a) is equal


def test_among_is_membership_by_that_equality() -> None:
    assert among(1, [True, 1.0]) and not among(True, [1, 1.0, "true"])
    assert among({"a": [1]}, [{"a": [1.0]}]) and not among([True], [[1]])


def test_what_is_not_a_json_value_is_not_compared() -> None:
    with pytest.raises(TypeError, match="are not both JSON values"):
        same_value({1, 2}, {1, 2})


def _one(source: str) -> Protocol:
    (protocol,) = Charters().compile(source).values()
    return protocol


JSON_READ = _one("""protocol JsonRead {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; p: JSON @external; }
  messages { a -> b.Read { in id; in p; } }
}""")


@pytest.mark.parametrize(("seed", "offered", "enabled"), [
    (True, True, True), (True, 1, False), (1, True, False), (1, 1.0, True),
    ({"v": [True]}, {"v": [True]}, True), ({"v": [True]}, {"v": [1]}, False), ({"v": [1]}, {"v": [1.0]}, True),
    ({"a": 1, "b": None}, {"b": None, "a": 1}, True),
], ids=lambda v: repr(v))
def test_a_value_read_agrees_only_with_an_equal_value(seed: Any, offered: Any, enabled: bool) -> None:
    """``JsonRead``: the seed holds ``p``; a candidate offering another value
    for it finds no row that agrees, so ``p`` is not known for it."""
    history = History(initial={"id": "I", "p": seed})
    candidate = Instance("Read", {"id": "I", "p": offered})
    assert is_enabled(JSON_READ, history, candidate) is enabled
    if not enabled:
        assert "p" in [b.parameter for b in blockers(JSON_READ, history, candidate)]


def test_an_instance_is_a_repeat_only_of_an_equal_instance() -> None:
    history = History(initial={"id": "I", "p": 1})
    first = Instance("Read", {"id": "I", "p": 1})
    held = insert(JSON_READ, history, first)
    assert insert(JSON_READ, held, Instance("Read", {"id": "I", "p": 1.0})) is held   # the same number: a repeat
    assert Instance("Read", {"id": "I", "p": True}) != first
    assert Instance("Read", {"id": "I", "p": True}) not in held.instances
    with pytest.raises(Refused) as refused:                                            # another value at the same key
        insert(JSON_READ, held, Instance("Read", {"id": "I", "p": True}))
    assert refused.value.code.value == "Inconsistent"


def test_initial_knowledge_given_again_is_the_same_only_when_equal() -> None:
    history = give(JSON_READ, History(), {"id": "I", "p": 1})
    assert give(JSON_READ, history, {"id": "I", "p": 1.0}) is history
    with pytest.raises((Refused, ValueError)):
        give(JSON_READ, history, {"id": "I", "p": True})


KEYED = _one("""protocol Keyed {
  roles { a: Agent; b: Agent; }
  bindings { k: JSON @key; v: String; }
  messages {
    a -> b.Open { out k; out v; }
    b -> a.Close { in k; in v; }
  }
}""")


def _line(*rows: Instance) -> dict[str, History]:
    histories = {"a": History(), "b": History()}
    for row in rows:
        for role in histories:
            histories[role] = insert(KEYED, histories[role], row)
    return histories


def test_a_key_true_and_a_key_1_are_two_keys() -> None:
    """Keys are compared by the same equality: ``true`` and ``1`` name two
    tasks, and a row of one teaches nothing to a candidate of the other."""
    histories = _line(Instance("Open", {"k": True, "v": "x"}), Instance("Open", {"k": 1, "v": "y"}))
    assert len(histories["b"].instances) == 2
    assert [t["k"] for t in tasks(KEYED, histories)] == [True, 1]
    assert is_enabled(KEYED, histories["b"], Instance("Close", {"k": True, "v": "x"}))
    assert not is_enabled(KEYED, histories["b"], Instance("Close", {"k": True, "v": "y"}))
    assert is_enabled(KEYED, histories["b"], Instance("Close", {"k": 1, "v": "y"}))
    assert is_done(KEYED, histories)   # each of the two tasks has its v


def test_a_key_1_and_a_key_1_point_0_are_one_key() -> None:
    held = _line(Instance("Open", {"k": 1, "v": "x"}))
    with pytest.raises(Refused):
        insert(KEYED, held["b"], Instance("Open", {"k": 1.0, "v": "y"}))
    assert is_enabled(KEYED, held["b"], Instance("Close", {"k": 1.0, "v": "x"}))
    assert [t["k"] for t in tasks(KEYED, held)] == [1]


def test_candidates_are_offered_once_for_each_distinct_value() -> None:
    """``enabled_candidates`` lists the values a role could read, each once:
    ``1`` and ``1.0`` are one value, ``true`` is another."""
    reader = _one("""protocol Reader {
      roles { a: Agent; b: Agent; }
      bindings { k: JSON @key; r: String @key; }
      messages { a -> b.Open { out k; } b -> a.Round { in k; out r; } }
    }""")
    history = History()
    for k in (1, True, 1.0):
        history = insert(reader, history, Instance("Open", {"k": k}))
    offered = [c.inputs["k"] for c in enabled_candidates(reader, history, "b") if c.message == "Round"]
    assert len(offered) == 2 and among(1, offered) and among(True, offered)


def test_values_accepted_for_a_message_are_compared_as_they_are_stored() -> None:
    """Typed positions never let ``true`` and ``1`` meet: a ``Boolean`` refuses
    ``1`` and an ``Integer`` refuses ``true``; only a ``JSON`` position admits
    both, and there they are two values."""
    typed = _one("""protocol Typed {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key; flag: Boolean; count: Integer; any: JSON; }
      messages { a -> b.M { out id; out flag; out count; out any; } }
    }""")
    [m] = typed.messages
    with pytest.raises(ValueError, match="'Boolean'"):
        validate_out_values(m, typed, {"id": "i", "flag": 1, "count": 1, "any": 1})
    with pytest.raises(ValueError, match="'Integer'"):
        validate_out_values(m, typed, {"id": "i", "flag": True, "count": True, "any": 1})
    one = validate_out_values(m, typed, {"id": "i", "flag": True, "count": 1, "any": 1})
    other = validate_out_values(m, typed, {"id": "i", "flag": True, "count": 1.0, "any": True})
    assert same_value(one["count"], other["count"]) and not same_value(one["any"], other["any"])


def test_a_refusal_names_a_json_kind_and_never_a_type_of_the_host() -> None:
    from charter.model.values import kind_of

    kinds = [(None, "null"), (True, "a boolean"), (0, "a number"), (1.5, "a number"), ("", "a string"), ([], "a list"), ({}, "an object")]
    for value, kind in kinds:
        assert kind_of(value) == kind
    assert kind_of(object()) == "a value that is not JSON"
