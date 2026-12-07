"""The sentences an adapter writes for the problems of a ``malformed``
outcome.  A sentence is for a person; no answer that is compared holds one."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest

from charter.adapters.texts import Diagnostics, place_text
from charter.engine import Engine
from tests.engine.test_problems import GOOD, H, ORDER, START, out, transaction

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(("handed", "sentences"), [
    ("Place", ['a transaction is an object, not "Place"']),
    ({"protocol": H, "message": "Place", "keys": {}}, ["the transaction has no 'out'"]),
    (transaction(sender="a"), ["'sender' is not a member of a transaction"]),
    (transaction(protocol="sha256:" + "0" * 64),
     [f"the transaction is for protocol \"sha256:{'0' * 64}\", and this is protocol 'Order' ({H})"]),
    (transaction(message="Cancel"), ["\"Cancel\" is not a message of protocol 'Order'"]),
    (transaction(out=[]), ["'out' is an object, not []"]),
    (transaction(out={k: v for k, v in GOOD.items() if k != "n"}), ["out: a value for 'n' is required"]),
    (out(x=1), ["out: 'x' is not something that 'Place' produces"]),
    (transaction(keys={"id": "o-1"}), ["keys: 'id' is not a key that 'Place' reads"]),
    (out(id=True), ["out.id: true is not of type 'String'"]),
    (out(n=2**60), ["out.n: 1152921504606846976 is not of type 'Integer'"]),
    (out(tags="a"), ["out.tags: \"a\" is not of type 'String[]'"]),
    (out(tags=["a", 5]), ["out.tags[1]: 5 is not of type 'String'"]),
    (out(total=3), ["out.total: 3 is not of type '{ amount: Decimal; currency: String; }'"]),
    (out(total={"amount": "1"}), ["out.total: the field 'currency' is missing"]),
    (out(total={"amount": "1", "currency": "EUR", "tax": 1}), ["out.total: 'tax' is not a field of the struct"]),
    (out(total={"amount": "x", "currency": "EUR"}), ["out.total.amount: \"x\" is not of type 'Decimal'"]),
    (out(id=None), ["out.id: null is not of type 'String'"]),
    (out(note=7), ["out.note: 7 is not of type 'String?'"]),
])
def test_one_sentence_for_each_problem(handed: Any, sentences: list[str]) -> None:
    outcome = Engine(ORDER).decide(START, handed)
    assert Diagnostics(ORDER, handed, outcome).sentences() == sentences


def test_a_value_is_shown_as_json_and_never_as_the_host_shows_it() -> None:
    outcome = Engine(ORDER).decide(START, out(id=True, note={"a": None}))
    assert Diagnostics(ORDER, out(id=True, note={"a": None}), outcome).sentences() == [
        "out.id: true is not of type 'String'", "out.note: {\"a\": null} is not of type 'String?'",
    ]


def test_a_place_in_words() -> None:
    assert place_text([]) == "the transaction"
    assert place_text(["out", "tags", 1]) == "out.tags[1]"
    assert place_text(["out", "lines", 0, "qty"]) == "out.lines[0].qty"


def test_an_unknown_kind_is_refused() -> None:
    with pytest.raises(ValueError, match="'odd' is not a problem the engine reports"):
        odd = {"problem": "odd", "at": []}
        Diagnostics(ORDER, transaction(), {"outcome": "malformed", "problems": [odd]}).sentence(odd)


def test_the_sentences_are_outside_the_core() -> None:
    """The adapter imports the engine, the model and the language's printer.
    Nothing in the engine, the model, the document reader or the verifier
    imports it, so nothing there can write a sentence of this kind."""
    for package in ("engine", "model", "protocol", "verifier"):
        for path in sorted((ROOT / "src" / "charter" / package).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    assert not node.module.startswith(("charter.adapters", "charter.ail")), path
