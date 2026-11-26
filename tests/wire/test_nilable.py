"""``@nilable`` (record 0016; spec 0.4 R-9.11-1 to R-9.11-7).

A nilable parameter is public, not a key, and a complete enactment may leave
it unbound.  It changes nothing but completion.  The compiler refuses it on a
key (``KeyConflict``), on a private and on an ``@external`` parameter
(``InvalidAnnotation``), and so does the model however a protocol is loaded.
Under composition an aliased parameter is nilable only when every member of
its class is.  The canonical form carries ``"nilable": true`` only when it is
set, so a protocol without it keeps its hash.

``vectors/nilable.json`` holds the cases; the Rust plane reads the same file
(``crates/flint-wire/tests/nilable.rs``).  Regenerate with::

    python tests/wire/test_nilable.py --write
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.verifier.history import History, is_complete, unbound_parameters
from flint.ail import CharterError
from flint.ail.printer import to_charter
from flint.model.identity import canonical_form, content_hash
from flint.document import protocol_from_body
from flint.model.models import Protocol
from flint.verifier.verify import verify

ROOT = Path(__file__).parents[2]
VECTORS_PATH = Path(__file__).parent / "vectors" / "nilable.json"
CART = ROOT / "tests" / "wire" / "protocols" / "cart-nilable.charter"

ONE = """\
roleType User
protocol Line {{
  roles {{
    buyer: User;
    seller: Agent;
  }}

  bindings {{
    lineId: String @key{key};
    qty: Integer{qty};
    outcome: String;
  }}

  messages {{
    buyer -> seller.Add {{
      out lineId;
      out qty;
      out outcome;
    }}
  }}
}}
"""

def _document(*, key: dict[str, Any] | None = None, qty: dict[str, Any] | None = None) -> dict[str, Any]:
    """``Line`` as its canonical document (``flint.model.identity.canonical_form``),
    with members added to ``lineId`` and to ``qty``.  A ``qty`` taken ``in``
    is adorned ``in`` in ``Add`` as well."""
    document = canonical_form(compile_charter(ONE.format(key="", qty=""))["Line"])
    changes = {"lineId": key or {}, "qty": qty or {}}
    document["parameters"] = [{**p, **changes.get(p["name"], {})} for p in document["parameters"]]
    if (qty or {}).get("is") == "in":
        [add] = document["messages"]
        document["messages"] = [{**add, "in": ["qty"], "out": [n for n in add["out"] if n != "qty"]}]
    return document


COMPOSED = """\
roleType User
protocol Line {{
  roles {{
    buyer: User;
    seller: Agent;
  }}

  bindings {{
    lineId: String @key;
    qty: Integer @nilable;
    outcome: String;
  }}

  messages {{
    buyer -> seller.Add {{
      out lineId;
      out qty;
      out outcome;
    }}

    buyer -> seller.Drop {{
      in lineId;
      nil qty;
      out outcome;
    }}
  }}
}}

protocol Count {{
  roles {{
    clerk: Agent;
    auditor: Agent;
  }}

  bindings {{
    lineId: String @key;
    qty: Integer{qty};
  }}

  messages {{
    clerk -> auditor.Tally {{
      out lineId;
      out qty;
    }}
  }}
}}

protocol Both {{
  include Line as line;
  include Count as count;

  aliases {{
    lineId: line.lineId | count.lineId;
    qty: line.qty | count.qty;
  }}
}}
"""

# A removed line of the cart, as one role's initial knowledge: every public
# parameter but qty (flint.verifier.history.unbound_parameters).
REMOVED_LINE = {"ID": "C1", "lineID": "L1", "item": "apple", "price": "2.00", "lineOutcome": "removed", "finalize": "discarded"}
LINE = {"ID": "C1", "lineID": "L1"}
"""The removed line's enactment: a binding of the cart's whole key."""


def _cases() -> list[dict[str, Any]]:
    cart = CART.read_text()
    return [
        {"id": "refused-on-a-key", "note": "R-9.11-2", "charter": ONE.format(key=" @nilable", qty="")},
        {"id": "refused-on-a-private", "note": "R-9.11-3", "charter": ONE.format(key="", qty=" @private @nilable")},
        {"id": "refused-on-an-external", "note": "R-9.11-4", "charter": ONE.format(key="", qty=" @external @nilable")
            .replace("out qty;", "in qty;")},
        {"id": "document-refuses-a-key", "note": "R-9.11-2, however the protocol was written",
         "document": _document(key={"nilable": True})},
        {"id": "document-refuses-a-private", "note": "R-9.11-3, however the protocol was written",
         "document": _document(qty={"private": True, "nilable": True})},
        {"id": "document-refuses-an-external", "note": "R-9.11-4, however the protocol was written",
         "document": _document(qty={"is": "in", "nilable": True})},
        {"id": "document-accepts", "note": "a public non-key parameter, from a document",
         "document": _document(qty={"nilable": True})},
        {"id": "composed-all-nilable", "note": "R-9.11-6: every member nilable, so the class is",
         "charter": COMPOSED.format(qty=" @nilable"), "protocol": "Both"},
        {"id": "composed-one-required", "note": "R-9.11-6: one member required, so the class is required",
         "charter": COMPOSED.format(qty=""), "protocol": "Both"},
        {"id": "cart-with-nilable", "note": "spec 0.4 section 30.7: the canonical form carries \"nilable\": true",
         "charter": cart, "protocol": "Cart", "initial": REMOVED_LINE},
        {"id": "cart-without-nilable", "note": "the same cart with qty required: no member, another hash; "
                                               "the removed line is then not complete",
         "charter": cart.replace("qty: Integer @nilable;", "qty: Integer;"), "protocol": "Cart", "initial": REMOVED_LINE},
    ]


def _parameters(protocol: Protocol) -> list[dict[str, Any]]:
    return canonical_form(protocol)["parameters"]


def _observe(case: dict[str, Any]) -> dict[str, Any]:
    if "document" in case:
        try:
            protocol = protocol_from_body(case["document"])
        except ValueError as err:
            reason = next(line for line in str(err).splitlines() if "cannot be nilable" in line)
            return {"refused": {"reason": reason.split("parameter ", 1)[1].split(" [", 1)[0]}}
        return {"refused": None, "parameters": _parameters(protocol)}
    source = case["charter"]
    try:
        protocol = compile_charter(source)[case.get("protocol", "Line")]
    except CharterError as err:
        line, column = err.span.line_col(source) if err.span else (0, 0)
        return {"refused": {"code": err.code, "message": err.message, "line": line, "column": column}}
    observed: dict[str, Any] = {"refused": None, "parameters": _parameters(protocol), "hash": content_hash(protocol)}
    if "initial" in case:
        observed["incomplete"] = unbound_parameters(protocol, {"buyer": History(initial=case["initial"])}, LINE)
        observed["verify"] = sorted({v.check for v in verify(protocol)})
    return observed


def build_vectors() -> dict[str, Any]:
    return {
        "spec": "@nilable (record 0016; spec 0.4 R-9.11-1 to R-9.11-7): refused on a key, a private and an "
                "@external parameter, by the compiler and by the model; nilable under composition only when every "
                "member is; \"nilable\": true in the canonical form only when set; completion skips it",
        "cases": [{**case, **_observe(case)} for case in _cases()],
    }


def _vectors() -> list[dict[str, Any]]:
    return json.loads(VECTORS_PATH.read_text())["cases"]


def test_vectors_are_current() -> None:
    assert json.loads(VECTORS_PATH.read_text()) == build_vectors()


@pytest.mark.parametrize("case_id", [c["id"] for c in _cases()])
def test_case(case_id: str) -> None:
    case = next(c for c in _vectors() if c["id"] == case_id)
    observed = _observe(case)
    assert observed == {k: case[k] for k in observed}


def _qty(case_id: str) -> dict[str, Any]:
    case = next(c for c in _vectors() if c["id"] == case_id)
    return next(p for p in case["parameters"] if p["name"] in ("qty", "line.qty"))


def test_the_vectors_say_what_the_rules_say() -> None:
    by_id = {c["id"]: c for c in _vectors()}
    assert by_id["refused-on-a-key"]["refused"]["code"] == "KeyConflict"
    assert by_id["refused-on-a-private"]["refused"]["code"] == "InvalidAnnotation"
    assert by_id["refused-on-an-external"]["refused"]["code"] == "InvalidAnnotation"
    for case_id in ("document-refuses-a-key", "document-refuses-a-private", "document-refuses-an-external"):
        assert "cannot be nilable" in by_id[case_id]["refused"]["reason"]
    assert _qty("document-accepts").get("nilable") is True
    assert _qty("composed-all-nilable").get("nilable") is True
    assert "nilable" not in _qty("composed-one-required")
    assert _qty("cart-with-nilable")["nilable"] is True
    assert "nilable" not in _qty("cart-without-nilable")
    assert by_id["cart-with-nilable"]["hash"] != by_id["cart-without-nilable"]["hash"]
    assert by_id["cart-with-nilable"]["incomplete"] == []
    assert by_id["cart-without-nilable"]["incomplete"] == ["qty"]
    # The verifier's guarded-choice report skips a nilable parameter (the note after R-9.11-7).
    assert by_id["cart-with-nilable"]["verify"] == []
    assert by_id["cart-without-nilable"]["verify"] == ["liveness:guarded_choice_completion"]


def test_the_printer_writes_it_back() -> None:
    cart = compile_charter(CART.read_text())["Cart"]
    printed = to_charter(cart)
    assert "qty: Integer @nilable;" in printed
    assert content_hash(compile_charter(printed)["Cart"]) == content_hash(cart)


def test_completion_skips_it_and_nothing_else() -> None:
    cart = compile_charter(CART.read_text())["Cart"]
    without_outcome = History(initial={k: v for k, v in REMOVED_LINE.items() if k != "lineOutcome"})
    assert unbound_parameters(cart, {"buyer": without_outcome}, LINE) == ["lineOutcome"]
    assert not is_complete(cart, {"buyer": without_outcome}, LINE)


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_nilable.py --write")
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {VECTORS_PATH}")
