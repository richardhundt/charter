"""A protocol as a document (``spall.document``): the canonical form read back.

The document an engine is handed is the canonical form the hash is taken of
(``spall.identity.canonical_form``).  These tests hold the reader to it:

* every protocol in the charter files under ``tests/`` and ``specs/`` reads
  back from its canonical form to a protocol with the same canonical form
  and the same hash, as a value and as JSON text;
* the order of the document's entries does not matter;
* the document's own shape is checked, each refusal naming what is wrong.

That the model refuses a document describing a protocol that breaks a rule
is ``test_protocol_rules.py``'s.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spall.charter import compile_charter
from spall.document import load_protocol_document, load_protocol_file, protocol_from_document
from spall.identity import FORM, canonical_form, content_hash
from spall.models import Protocol

ROOT = Path(__file__).parents[2]


def _corpus() -> list[tuple[str, Protocol]]:
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in compile_charter(path.read_text()).items():
            found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    return found


CORPUS = _corpus()

GOOD = """protocol P {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; e: String @external; v: String; }
  messages {
    a -> b.Open { in id; in e; out v; }
  }
}
"""


def _good() -> dict[str, Any]:
    return canonical_form(compile_charter(GOOD)["P"])


def test_the_corpus_is_not_empty() -> None:
    assert len(CORPUS) >= 40


@pytest.mark.parametrize(("where", "protocol"), CORPUS, ids=[w for w, _ in CORPUS])
def test_a_protocol_reads_back_from_its_canonical_form(where: str, protocol: Protocol) -> None:
    document = canonical_form(protocol)
    read = protocol_from_document(document)
    assert canonical_form(read) == document
    assert content_hash(read) == content_hash(protocol)
    from_text = load_protocol_document(json.dumps(document))
    assert content_hash(from_text) == content_hash(protocol)


def test_the_order_of_the_entries_does_not_change_the_protocol_read() -> None:
    document = _good()
    reversed_document = {
        **document,
        "roles": document["roles"][::-1],
        "parameters": document["parameters"][::-1],
        "messages": [{**m, "in": m["in"][::-1]} for m in document["messages"]],
    }
    assert reversed_document != document
    assert content_hash(protocol_from_document(reversed_document)) == content_hash(protocol_from_document(document))


def test_a_file_is_read_as_a_charter_or_as_a_document(tmp_path: Path) -> None:
    charter = tmp_path / "p.charter"
    charter.write_text(GOOD)
    document = tmp_path / "p.json"
    document.write_text(json.dumps(_good()))
    assert content_hash(load_protocol_file(charter)) == content_hash(load_protocol_file(document))


def test_a_member_written_twice_in_the_text_is_refused() -> None:
    text = json.dumps(_good()).replace('"name": "P"', '"name": "P", "name": "Q"')
    assert text.count('"name": "Q"') == 1
    with pytest.raises(ValueError, match="the member 'name' is written twice in one object"):
        load_protocol_document(text)


@pytest.mark.parametrize(("change", "sentence"), [
    (lambda d: d.pop("messages"), "the document: the member 'messages' is missing"),
    (lambda d: d.update(note="x"), "the document: the member 'note' is not one a protocol document has"),
    (lambda d: d.update(form="another/1"), f"the document: the form 'another/1' is not '{FORM}', the one this reads"),
    (lambda d: d.update(roles={"a": "agent"}), "roles: a list is expected, not dict"),
    (lambda d: d["roles"][0].pop("type"), "a role: the member 'type' is missing"),
    (lambda d: d["parameters"][0].update(datatype={}), "a parameter: the member 'datatype' is not one a protocol document has"),
    (lambda d: d["parameters"][0].pop("key"), "a parameter: the member 'key' is missing"),
    (lambda d: d["parameters"][0].update(type={"kind": "nothing"}), "parameter 'e': invalid datatype"),
    (lambda d: d["messages"][0].pop("nil"), "a message: the member 'nil' is missing"),
    (lambda d: d["messages"][0].update(instruction="x"), "a message: the member 'instruction' is not one a protocol document has"),
    (lambda d: d["messages"][0].update(out="v"), "message 'Open', 'out': a list is expected, not str"),
], ids=[
    "a missing member", "an unknown member", "another form", "roles not a list", "a role without its type",
    "the legacy member of a parameter", "a parameter without its key flag", "an unknown type",
    "a message without nil", "an instruction", "an adornment not a list",
])
def test_the_shape_of_the_document_is_checked(change: Any, sentence: str) -> None:
    document = json.loads(json.dumps(_good()))
    change(document)
    with pytest.raises(ValueError) as refused:
        protocol_from_document(document)
    assert sentence in str(refused.value)


def test_what_is_not_an_object_is_refused() -> None:
    with pytest.raises(ValueError, match="the document: an object is expected, not list"):
        protocol_from_document([])


def test_a_document_that_names_text_as_a_type_is_refused() -> None:
    """``Text`` is not a type: ``String`` is the one name for a string of any
    length (decided 2026-11-24).  The model refuses it, so the document does."""
    document = _good()
    typed = next(p for p in document["parameters"] if p["name"] == "v")
    assert typed["type"] == {"kind": "scalar", "name": "String"}
    typed["type"] = {"kind": "scalar", "name": "Text"}
    with pytest.raises(ValueError, match="Text"):
        protocol_from_document(document)
