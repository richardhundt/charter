"""A parameter must be produced, a private one included (the platform's issue 51).

BSPL, section 3.3: "a parameter that is adorned out in the declaration must
be out in at least one reference".  The platform held this for a private parameter
only, the compiler refusing it and the verifier reporting it for a protocol
document.  Since 2026-11-26 it holds here for every parameter that is not
``@external`` (``MSG-7`` of the specification): the charter compiler refuses
the binding at its declaration (``UnproducedBinding``), and the model
refuses a protocol document that declares one, so nothing is left for a
verifier to report.

``vectors/private_production.json`` holds the cases, which keep their
private note.  Regenerate with::

    python tests/wire/test_private_production.py --write
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.ail import CharterError
from flint.document import protocol_from_body
from flint.model.identity import canonical_form

VECTORS_PATH = Path(__file__).parent / "vectors" / "private_production.json"

QUOTE = """\
roleType User
protocol Quote {{
  roles {{
    buyer: User;
    seller: Agent;
  }}

  bindings {{
    quoteId: String @key;
    item: String;
    outcome: String;
    note: String @private;
  }}

  messages {{
    buyer -> seller.Ask {{
      out quoteId;
      out item;
    }}

    seller -> buyer.Answer {{
      in quoteId;
      in item;
      out outcome;
{note}
    }}
  }}
}}
"""

def _document(*, produced: bool) -> dict[str, Any]:
    """``Quote`` as its canonical document (``flint.model.identity.canonical_form``),
    with ``Answer`` binding the private note ``out``, or with no message
    mentioning it, which only a document can say: the compiler refuses that
    charter."""
    document = canonical_form(compile_charter(QUOTE.format(note="      out note;"))["Quote"])
    if not produced:
        document["messages"] = [{**m, "out": [n for n in m["out"] if n != "note"]} for m in document["messages"]]
    return document


def _cases() -> list[dict[str, Any]]:
    return [
        {
            "id": "charter-unproduced",
            "note": "no message mentions the private note: refused at its declaration",
            "charter": QUOTE.format(note=""),
        },
        {
            "id": "charter-nil-only",
            "note": "nil binds nothing, so a private note only ever nilled is not produced",
            "charter": QUOTE.format(note="      nil note;"),
        },
        {
            "id": "charter-produced",
            "note": "Answer binds the private note out: well-formed",
            "charter": QUOTE.format(note="      out note;"),
        },
        {
            "id": "document-unproduced",
            "note": "a protocol document declaring a private note nothing binds: the model refuses it",
            "document": _document(produced=False),
        },
        {
            "id": "document-produced",
            "note": "the same document with Answer binding note out: well-formed",
            "document": _document(produced=True),
        },
    ]


def _observe(case: dict[str, Any]) -> dict[str, Any]:
    """Whether the case is refused, and how: a charter by the compiler, with
    its code and place; a document by the model, with its sentence."""
    if "document" in case:
        try:
            protocol_from_body(case["document"])
        except ValueError as err:
            return {"refused": {"message": str(err)}}
        return {"refused": None}
    source = case["charter"]
    try:
        compile_charter(source)
    except CharterError as err:
        line, column = err.span.line_col(source) if err.span else (0, 0)
        return {"refused": {"code": err.code, "message": err.message, "line": line, "column": column}}
    return {"refused": None}


def build_vectors() -> dict[str, Any]:
    return {
        "spec": "BSPL section 3.3: a parameter that is not @external must be out in at least one message, a "
                "private one included; the charter compiler refuses it at the declaration, and the model refuses "
                "a protocol document that declares one",
        "cases": [{**case, **_observe(case)} for case in _cases()],
    }


def _vectors() -> list[dict[str, Any]]:
    return json.loads(VECTORS_PATH.read_text())["cases"]


def test_vectors_are_current() -> None:
    assert json.loads(VECTORS_PATH.read_text()) == build_vectors()


def test_the_vectors_cover_each_situation() -> None:
    by_id = {c["id"]: c for c in _vectors()}
    refused = by_id["charter-unproduced"]["refused"]
    assert refused["code"] == "UnproducedBinding"
    assert refused["message"] == "binding 'note' is not @external and no message binds it out"
    assert "note: String @private;" in by_id["charter-unproduced"]["charter"].splitlines()[refused["line"] - 1]
    assert by_id["charter-nil-only"]["refused"]["code"] == "UnproducedBinding"
    assert by_id["charter-produced"]["refused"] is None
    assert "Parameter 'note' is not @external and no message adorns it out" in by_id["document-unproduced"]["refused"]["message"]
    assert by_id["document-produced"]["refused"] is None


@pytest.mark.parametrize("case_id", [c["id"] for c in _cases()])
def test_case(case_id: str) -> None:
    case = next(c for c in _vectors() if c["id"] == case_id)
    assert _observe(case) == {"refused": case["refused"]}


def test_a_binding_that_is_not_private_is_held_to_the_same() -> None:
    source = QUOTE.format(note="").replace("note: String @private;", "note: String;")
    with pytest.raises(CharterError, match="binding 'note' is not @external and no message binds it out"):
        compile_charter(source)


def test_a_private_binding_an_included_protocol_produces_is_produced() -> None:
    """Composition: the composite's flattened messages produce the
    included protocol's private binding, so the composite compiles."""
    source = QUOTE.format(note="      out note;") + """
protocol Desk {
  include Quote as q;

  aliases {
    customer: q.buyer;
    clerk: q.seller;
    quoteId: q.quoteId;
    note: q.note;
  }
}
"""
    protocol = compile_charter(source)["Desk"]
    assert [p.name for p in protocol.parameters if p.private] == ["note"]


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_private_production.py --write")
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {VECTORS_PATH}")
