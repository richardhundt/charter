"""A private parameter must be produced (issue 51, BSPL follow-ups).

BSPL's well-formedness rule (Singh, "BSPL, the Blindingly Simple Protocol
Language", April 2011, slide 24): a private parameter must be adorned
``out`` in at least one reference.  The charter compiler refuses a
``@private`` binding no message binds ``out`` at its declaration
(``InvalidAnnotation``); the verifier reports the same as
``completeness:private_production`` for a protocol document, which reaches
it without passing the compiler.

``vectors/private_production.json`` holds the cases; the Rust plane reads
the same file (``crates/flint-wire/tests/private_production.rs``).
Regenerate with::

    python tests/wire/test_private_production.py --write
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from spall import compile_charter
from spall.charter import CharterError
from spall.document import protocol_from_document
from spall.identity import canonical_form
from spall.models import Protocol
from spall.verify import verify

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
    """``Quote`` as its canonical document (``spall.identity.canonical_form``),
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
            "note": "a protocol document declaring a private note nothing binds: the verifier reports it",
            "document": _document(produced=False),
        },
        {
            "id": "document-produced",
            "note": "the same document with Answer binding note out: nothing to report",
            "document": _document(produced=True),
        },
    ]


def _private_production(protocol: Protocol) -> list[dict[str, Any]]:
    return [
        {"message": v.message, "context": v.context}
        for v in verify(protocol)
        if v.check == "completeness:private_production"
    ]


def _observe(case: dict[str, Any]) -> dict[str, Any]:
    if "document" in case:
        return {"refused": None, "private_production": _private_production(protocol_from_document(case["document"]))}
    source = case["charter"]
    try:
        protocol = compile_charter(source)["Quote"]
    except CharterError as err:
        line, column = err.span.line_col(source) if err.span else (0, 0)
        return {
            "refused": {"code": err.code, "message": err.message, "line": line, "column": column},
            "private_production": None,
        }
    return {"refused": None, "private_production": _private_production(protocol)}


def build_vectors() -> dict[str, Any]:
    return {
        "spec": "BSPL well-formedness: a private parameter must be out in at least one message; the charter "
                "compiler refuses it at the declaration, the verifier reports completeness:private_production",
        "cases": [{**case, **_observe(case)} for case in _cases()],
    }


def _vectors() -> list[dict[str, Any]]:
    return json.loads(VECTORS_PATH.read_text())["cases"]


def test_vectors_are_current() -> None:
    assert json.loads(VECTORS_PATH.read_text()) == build_vectors()


def test_the_vectors_cover_each_situation() -> None:
    by_id = {c["id"]: c for c in _vectors()}
    refused = by_id["charter-unproduced"]["refused"]
    assert refused["code"] == "InvalidAnnotation"
    assert refused["message"] == "binding 'note' is private and no message binds it"
    assert "note: String @private;" in by_id["charter-unproduced"]["charter"].splitlines()[refused["line"] - 1]
    assert by_id["charter-nil-only"]["refused"]["code"] == "InvalidAnnotation"
    assert by_id["charter-produced"] == {**by_id["charter-produced"], "refused": None, "private_production": []}
    assert by_id["document-unproduced"]["private_production"] == [
        {"message": "Parameter 'note' is private and no message binds it", "context": {"parameter": "note"}},
    ]
    assert by_id["document-produced"]["private_production"] == []


@pytest.mark.parametrize("case_id", [c["id"] for c in _cases()])
def test_case(case_id: str) -> None:
    case = next(c for c in _vectors() if c["id"] == case_id)
    observed = _observe(case)
    assert observed == {k: case[k] for k in ("refused", "private_production")}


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
