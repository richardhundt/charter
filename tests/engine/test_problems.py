"""The problems of a ``malformed`` outcome, as data.

A problem is ``{"problem": kind, "at": place}``.  The kind is one of five.
The place is a list of steps from the top of the transaction: a string for
a member of an object, a whole number for a position in a list.  A problem
holds no text; ``tests/adapters/test_texts.py`` has the sentences that are
written from one.
"""

from __future__ import annotations

from typing import Any

import pytest

from flint.ail import compile_charter
from flint.engine import Engine, PROBLEMS

ORDER = compile_charter("""protocol Order {
  roles { a: Agent; b: Agent; }
  bindings {
    id: String @key; total: { amount: Decimal; currency: String; }; tags: String[]; n: Integer; note: String?; done: Boolean;
  }
  messages { a -> b.Place { out id; out total; out tags; out n; out note; } b -> a.Ack { in id; out done; } }
}""")["Order"]
H = ORDER.content_hash
START = Engine(ORDER).initial_record({})
GOOD = {"id": "o-1", "total": {"amount": "9.99", "currency": "EUR"}, "tags": ["a"], "n": 1, "note": None}


def transaction(**members: Any) -> dict[str, Any]:
    whole = {"protocol": H, "message": "Place", "keys": {}, "out": dict(GOOD)}
    whole.update(members)
    return whole


def out(**values: Any) -> dict[str, Any]:
    return transaction(out={**GOOD, **values})


CASES = [
    ("the transaction is no object", "Place", [("wrong type", [])]),
    ("a member is missing", {"protocol": H, "message": "Place", "keys": {}}, [("missing", ["out"])]),
    ("a member is not one of a transaction's", transaction(sender="a"), [("not expected", ["sender"])]),
    ("another protocol", transaction(protocol="sha256:" + "0" * 64), [("another protocol", ["protocol"])]),
    ("a message the protocol does not have", transaction(message="Cancel"), [("unknown message", ["message"])]),
    ("the message is no string", transaction(message=7), [("unknown message", ["message"])]),
    ("'out' is no object", transaction(out=[]), [("wrong type", ["out"])]),
    ("'keys' is no object", transaction(keys="o-1"), [("wrong type", ["keys"])]),
    ("a value is missing under 'out'", transaction(out={k: v for k, v in GOOD.items() if k != "n"}), [("missing", ["out", "n"])]),
    ("a name the message does not produce", out(x=1), [("not expected", ["out", "x"])]),
    ("a key the message does not read", transaction(keys={"id": "o-1"}), [("not expected", ["keys", "id"])]),
    ("a scalar of the wrong type", out(id=True), [("wrong type", ["out", "id"])]),
    ("an integer beyond 2^53 - 1", out(n=2**60), [("wrong type", ["out", "n"])]),
    ("no list where a list belongs", out(tags="a"), [("wrong type", ["out", "tags"])]),
    ("an item of a list", out(tags=["a", 5]), [("wrong type", ["out", "tags", 1])]),
    ("no object where a struct belongs", out(total=3), [("wrong type", ["out", "total"])]),
    ("a field of a struct is missing", out(total={"amount": "1"}), [("missing", ["out", "total", "currency"])]),
    ("a member that is no field of the struct", out(total={"amount": "1", "currency": "EUR", "tax": 1}),
     [("not expected", ["out", "total", "tax"])]),
    ("a field of a struct of the wrong type", out(total={"amount": "x", "currency": "EUR"}), [("wrong type", ["out", "total", "amount"])]),
    ("null where the type is not optional", out(id=None), [("wrong type", ["out", "id"])]),
    ("every problem at once, in the stated order",
     transaction(keys={"id": 1}, out={"id": 7, "total": GOOD["total"], "tags": [1], "note": None, "x": 0, "b": 0}),
     [("not expected", ["keys", "id"]), ("missing", ["out", "n"]), ("not expected", ["out", "b"]), ("not expected", ["out", "x"]),
      ("wrong type", ["out", "id"]), ("wrong type", ["out", "tags", 0])]),
]


@pytest.mark.parametrize(("handed", "problems"), [(handed, problems) for _, handed, problems in CASES], ids=[name for name, _, _ in CASES])
def test_what_is_wrong_with_a_transaction_is_data(handed: Any, problems: list[tuple[str, list[Any]]]) -> None:
    outcome = Engine(ORDER).decide(START, handed)
    assert outcome == {"outcome": "malformed", "problems": [{"problem": kind, "at": at} for kind, at in problems]}


def test_null_is_a_value_of_an_optional_type() -> None:
    assert Engine(ORDER).decide(START, out(note=None))["outcome"] == "accepted"


def test_the_kinds_of_problem_are_a_closed_set_and_each_has_a_case() -> None:
    assert PROBLEMS == ("missing", "not expected", "wrong type", "another protocol", "unknown message")
    seen = {kind for _, _, problems in CASES for kind, _ in problems}
    assert seen == set(PROBLEMS)


def test_a_problem_holds_a_kind_and_a_place_and_nothing_else() -> None:
    """No text, not the faulty value, not the type that was expected."""
    for _, handed, _ in CASES:
        for problem in Engine(ORDER).decide(START, handed)["problems"]:
            assert set(problem) == {"problem", "at"}
            assert problem["problem"] in PROBLEMS
            assert all(isinstance(step, (str, int)) and not isinstance(step, bool) for step in problem["at"])


def test_a_place_leads_to_the_faulty_value_or_to_where_one_is_missing() -> None:
    """Every step of a place but the last can be followed in the
    transaction.  The last one leads to the value, or, for a problem of the
    kind ``missing``, to where no value is."""
    for _, handed, _ in CASES:
        for problem in Engine(ORDER).decide(START, handed)["problems"]:
            value = handed
            for step in problem["at"][:-1]:
                value = value[step]
            if len(problem["at"]) > 0:
                last = problem["at"][-1]
                present = last in value if isinstance(value, dict) else 0 <= last < len(value)
                assert present == (problem["problem"] != "missing")
