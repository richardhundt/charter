"""Message schemas across implementations (spec 6.10, docs/refs.md section 10).

Validity is the message schema: a payload is accepted when a compliant JSON
Schema validator accepts it against the schema of its message, and on no
other rule.  ``vectors/message_schemas.json`` holds that schema document
for every message of four protocols, and a table of payloads with the
verdict a compliant validator gives each, so that every implementation (the
Rust port first) derives the same document and accepts the same payloads:

- the conformance ``refund.charter`` and ``render.charter``
  (tests/conformance/fixtures);
- the Submission example of spec 6.10, with ``kind Reviewer;``
  (``protocols/submission.charter``);
- ``protocols/types.charter``, which declares every parameter type: each
  scalar, an optional, an enumeration, a record, lists, ``Decimal`` and
  ``Ref<K>`` for every built-in kind.  The charter has no map type; ``JSON``
  is any JSON value but ``null``.

Each case is a whole message payload, as JSON, with ``valid`` and the
reason.  Regenerate after a deliberate change with::

    python tests/wire/test_message_schemas.py --write

and review the diff: a changed schema for an unchanged protocol is a
change to what every plane accepts.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from spall.charter import compile_charter
from spall.identity import canonical_json, content_hash
from spall.models import (
    Designation,
    EnumType,
    ListType,
    OptionalType,
    ParamType,
    Protocol,
    RecordType,
    RefType,
    ScalarType,
)
from spall.schema import (
    JSON_SCHEMA_DIALECT,
    X_TYPE_SCALARS,
    message_schema,
    schema_validator,
    validate_out_values,
)

ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = Path(__file__).parent / "vectors" / "message_schemas.json"

SOURCES = (
    "tests/conformance/fixtures/refund.charter",
    "tests/conformance/fixtures/render.charter",
    "tests/wire/protocols/submission.charter",
    "tests/wire/protocols/types.charter",
)

KEYWORDS = frozenset({
    "$schema", "type", "properties", "required", "additionalProperties", "items",
    "enum", "const", "anyOf", "pattern", "minimum", "maximum", "minItems", "maxItems",
    "title", "description", "x-entity", "x-ref", "x-type", "x-precision", "x-scale",
})
"""The keywords a message schema may use: those a compliant validator
enforces and a constrained decoder enforces as well (docs/refs.md section
10), plus annotations, which nothing relies on: the Studio's ``x-ref``,
naming ``K`` on every ``Ref<K>`` (spec 6.10), ``x-entity``, and ``x-type``,
naming the charter scalar (``Decimal``, ``Date``, ``UUID``, ...), with
``x-precision`` and ``x-scale`` on a ``Decimal(p, s)`` (record 0030).  No
``format`` or ``contentEncoding`` (record 0034), no ``if``/``then``/``else``,
no ``oneOf``/``allOf``/``not``, no ``$ref``/``$defs``."""

HASH = "sha256:" + "ab" * 32
BAD_HASH = "sha256:" + "AB" * 32
MISSING = object()
"""An override that removes the member from the payload."""

_SCALAR_SAMPLES: dict[str, Any] = {
    "String": "x",
    "Text": "some text",
    "Boolean": True,
    "Integer": 7,
    "Decimal": "9.99",
    "Float": 0.5,
    "Date": "2026-11-04",
    "DateTime": "2026-11-04T10:00:00Z",
    "Duration": "PT2H",
    "URI": "https://example.org/a",
    "UUID": "0193b8a2-7c1e-7d3a-9f00-1c2d3e4f5a6b",
    "Bytes": "aGVsbG8",
    "JSON": {"a": [1, "b", None, True]},
}


def _tag(uri_kind: str) -> str:
    return f"tag:acme,2026:{uri_kind}/01M6H125J37Y04QS16X3GR49NZ"


def sample(t: ParamType) -> Any:
    """A value of *t* every compliant validator accepts."""
    if isinstance(t, ScalarType):
        return _SCALAR_SAMPLES[t.name]
    if isinstance(t, OptionalType):
        return sample(t.inner)
    if isinstance(t, ListType):
        return [sample(t.item)]
    if isinstance(t, RecordType):
        return {f.name: sample(f.type) for f in t.fields}
    if isinstance(t, EnumType):
        return t.values[0]
    assert isinstance(t, RefType)
    return {"uri": _tag(t.uri_kind), "hash": HASH}


def _protocols() -> list[tuple[str, Protocol]]:
    found = []
    for source in SOURCES:
        for protocol in compile_charter((ROOT / source).read_text()).values():
            found.append((source, protocol))
    return found


def _base(protocol: Protocol, message: str) -> dict[str, Any]:
    msg = next(m for m in protocol.messages if m.name == message)
    defs = protocol.param_defs
    return {mp.name: sample(defs[mp.name].datatype) for mp in msg.parameters if mp.is_ == Designation.OUT}


# (protocol, message, overrides, valid, reason)
_VARIATIONS: list[tuple[str, str, dict[str, Any], bool, str]] = [
    # Scalars.
    ("Types", "Scalars", {"amount": 9.99}, True, "a Decimal as a JSON number"),
    ("Types", "Scalars", {"amount": 3}, True, "a Decimal as a JSON integer"),
    ("Types", "Scalars", {"amount": "9.990"}, True, "a Decimal as a plain decimal string, normalised after acceptance"),
    ("Types", "Scalars", {"amount": "-0.25"}, True, "a negative Decimal string"),
    ("Types", "Scalars", {"amount": "1e3"}, False, "a Decimal string has no exponent"),
    ("Types", "Scalars", {"amount": ".5"}, False, "a Decimal string has digits before the point"),
    ("Types", "Scalars", {"amount": "9.99\n"}, False, "a pattern's $ matches only at the end (ECMA-262)"),
    ("Types", "Scalars", {"amount": True}, False, "a boolean is not a Decimal"),
    ("Types", "Scalars", {"count": "7"}, False, "an Integer is not a string"),
    ("Types", "Scalars", {"count": 2.5}, False, "a fractional number is not an Integer"),
    ("Types", "Scalars", {"count": 3.0}, True, "an integral number is an Integer (JSON Schema 2020-12)"),
    ("Types", "Scalars", {"count": 9007199254740991}, True, "an Integer at 2^53 - 1"),
    ("Types", "Scalars", {"count": 9007199254740992}, False, "an Integer beyond 2^53 - 1"),
    ("Types", "Scalars", {"count": -9007199254740992}, False, "an Integer below -(2^53 - 1)"),
    ("Types", "Scalars", {"count": False}, False, "a boolean is not an Integer"),
    ("Types", "Scalars", {"score": 0.1}, True, "a fractional Float"),
    ("Types", "Scalars", {"score": 3}, True, "an integer is a Float"),
    ("Types", "Scalars", {"score": "0.5"}, False, "a Float is never a string"),
    ("Types", "Scalars", {"flag": "true"}, False, "a Boolean is not a string"),
    ("Types", "Scalars", {"flag": 1}, False, "a Boolean is not a number"),
    ("Types", "Scalars", {"text": 1}, False, "Text is a string"),
    ("Types", "Scalars", {"day": "next tuesday"}, False, "a Date is a real calendar date (record 0029)"),
    ("Types", "Scalars", {"day": 20261104}, False, "a Date is a string"),
    ("Types", "Scalars", {"link": "not a uri"}, False, "a URI has a scheme and no space (record 0029)"),
    ("Types", "Scalars", {"at": "2026-11-04T11:00:00+01:00"}, True, "a DateTime with a numeric offset, bound in UTC"),
    ("Types", "Scalars", {"uuid": "0193B8A2-7C1E-7D3A-9F00-1C2D3E4F5A6B"}, True, "an upper-case UUID, bound lower case"),
    ("Types", "Scalars", {"uuid": None}, False, "null only under an optional type"),
    ("Types", "Scalars", {"data": {}}, True, "JSON is any value but null"),
    ("Types", "Scalars", {"data": [1, None]}, True, "a null inside a JSON value is data"),
    ("Types", "Scalars", {"data": None}, False, "a plain JSON refuses null (spec 6.1)"),
    ("Types", "Scalars", {"id": MISSING}, False, "every out parameter is required"),
    ("Types", "Scalars", {"extra": 1}, False, "no member beyond the out parameters"),
    # Optionals, enumerations, records, lists.
    ("Types", "Shapes", {"note": None}, True, "an optional String takes null"),
    ("Types", "Shapes", {"note": MISSING}, False, "an optional parameter is still required; null is its absence of value"),
    ("Types", "Shapes", {"maybeAmount": None}, True, "an optional Decimal takes null"),
    ("Types", "Shapes", {"maybeAmount": 1.5}, True, "an optional Decimal takes a number"),
    ("Types", "Shapes", {"maybeAmount": "abc"}, False, "an optional Decimal refuses a non-decimal string"),
    ("Types", "Shapes", {"maybeData": None}, True, "an optional JSON takes null"),
    ("Types", "Shapes", {"priority": "high"}, True, "an enumeration's value"),
    ("Types", "Shapes", {"priority": "urgent"}, False, "a string outside the enumeration"),
    ("Types", "Shapes", {"priority": None}, False, "a plain enumeration refuses null"),
    ("Types", "Shapes", {"size": None}, True, "an optional enumeration takes null"),
    ("Types", "Shapes", {"size": "medium"}, False, "an optional enumeration refuses a string outside it"),
    ("Types", "Shapes", {"total": {"amount": 10, "currency": "EUR"}}, True, "a record with a Decimal number"),
    ("Types", "Shapes", {"total": {"amount": "10"}}, False, "a record needs every field"),
    ("Types", "Shapes", {"total": {"amount": "10", "currency": "EUR", "x": 1}}, False, "a record is closed"),
    ("Types", "Shapes", {"tags": []}, True, "an empty list"),
    ("Types", "Shapes", {"tags": ["a", 1]}, False, "a list's items are of its type"),
    ("Types", "Shapes", {"lines": [{"sku": "A", "qty": 2, "price": 1.25}]}, True, "a list of records"),
    ("Types", "Shapes", {"lines": [{"sku": "A", "qty": 2.5, "price": "1"}]}, False, "an Integer field in a list of records"),
    # References.
    ("Types", "Refs", {"blob": {"uri": _tag("blob")}}, False, "a tag reference carries its hash"),
    ("Types", "Refs", {"blob": {"uri": _tag("document"), "hash": HASH}}, False, "a document URI in a Ref<Blob> slot"),
    ("Types", "Refs", {"blob": {"uri": "https://example.org/code.py"}}, True, "an https reference without hash"),
    ("Types", "Refs", {"blob": {"uri": "http://example.org/code.py", "hash": HASH}}, True, "an http reference with hash"),
    ("Types", "Refs", {"blob": {"uri": "https://example.org/code.py", "hash": BAD_HASH}}, False, "a hash is sha256: and 64 lowercase hex digits"),
    ("Types", "Refs", {"blob": {"uri": _tag("blob"), "hash": "sha256:ab"}}, False, "a short hash"),
    ("Types", "Refs", {"blob": {"uri": _tag("blob"), "hash": HASH, "size": 3}}, False, "a reference carries only uri and hash"),
    ("Types", "Refs", {"blob": {"hash": HASH}}, False, "a reference needs its uri"),
    ("Types", "Refs", {"blob": _tag("blob")}, False, "a reference is an object, not a string"),
    ("Types", "Refs", {"blob": {"uri": "urn:isbn:0451450523"}}, False, "schemes are enumerated: tag, https, http"),
    ("Types", "Refs", {"blob": {"uri": "ftp://example.org/code.py"}}, False, "schemes are enumerated: tag, https, http"),
    ("Types", "Refs", {"blob": {"uri": "TAG:acme,2026:blob/01M6", "hash": HASH}}, True, "a scheme is case-insensitive"),
    ("Types", "Refs", {"blob": {"uri": "tag:acme,2026-11-04:blob/01M6", "hash": HASH}}, True, "a tag date YYYY-MM-DD"),
    ("Types", "Refs", {"blob": {"uri": "tag:acme,2026-11:blob/01M6", "hash": HASH}}, True, "a tag date YYYY-MM"),
    ("Types", "Refs", {"blob": {"uri": "tag:acme,26:blob/01M6", "hash": HASH}}, False, "a tag date has four digits of year"),
    ("Types", "Refs", {"blob": {"uri": "tag:acme:blob/01M6", "hash": HASH}}, False, "a tag URI has a date"),
    ("Types", "Refs", {"blob": {"uri": "tag:acme,2026:blob/", "hash": HASH}}, False, "a tag URI's id is not empty"),
    ("Types", "Refs", {"blob": {"uri": "tag:acme,2026:Blob/01M6", "hash": HASH}}, False, "the kind segment is lower case"),
    ("Types", "Refs", {"blob": {"uri": _tag("blob") + "\n", "hash": HASH}}, False, "a pattern's $ matches only at the end (ECMA-262)"),
    ("Types", "Refs", {"document": {"uri": _tag("blob"), "hash": HASH}}, False, "a blob URI in a Ref<Document> slot"),
    ("Types", "Refs", {"entity": {"uri": _tag("document"), "hash": HASH}}, False, "a document URI in a Ref<Entity> slot"),
    ("Types", "Refs", {"protocolRef": {"uri": _tag("transaction"), "hash": HASH}}, False, "a transaction URI in a Ref<Protocol> slot"),
    ("Types", "Refs", {"trail": {"uri": _tag("protocol"), "hash": HASH}}, False, "a protocol URI in a Ref<Transaction> slot"),
    ("Types", "Refs", {"trail": {"uri": "https://example.org/trail"}}, True, "an https reference carries no kind"),
    ("Types", "Refs", {"attachments": []}, True, "an empty list of references"),
    ("Types", "Refs", {"attachments": [{"uri": _tag("document")}]}, False, "a tag reference in a list carries its hash"),
    ("Types", "Refs", {"cover": None}, True, "an optional reference takes null"),
    ("Types", "Refs", {"cover": {"uri": _tag("document"), "hash": HASH}}, False, "a document URI in a Ref<Blob>? slot"),
    ("Submission", "Submit", {"assignee": {"uri": _tag("document"), "hash": HASH}}, False,
     "a declared kind keeps the entity/ grammar"),
    ("Submission", "Submit", {"manuscript": {"uri": _tag("document")}}, False, "a tag reference carries its hash"),
    ("Submission", "Submit", {"submissionId": None}, False, "a key is not optional"),
    ("Submission", "Report", {"report": None}, True, "an optional reference takes null"),
    ("Render", "Rendered", {"code": {"uri": _tag("document"), "hash": HASH}}, False, "a document URI in a Ref<Blob> slot"),
    ("Render", "Rendered", {"report": {"uri": _tag("blob"), "hash": HASH}}, False, "a blob URI in a Ref<Document> slot"),
    ("Refund", "Refund", {"amount": 12.5}, True, "a Decimal as a JSON number"),
    ("Refund", "Refund", {"amount": "12,50"}, False, "a Decimal string has a point, not a comma"),
]


def _apply(base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    payload = dict(base)
    for name, value in overrides.items():
        if value is MISSING:
            del payload[name]
        else:
            payload[name] = value
    return payload


def build_vectors() -> dict[str, Any]:
    protocols = _protocols()
    by_name = {p.name: p for _, p in protocols}
    cases: list[dict[str, Any]] = []
    for _, protocol in protocols:
        for msg in protocol.messages:
            cases.append({
                "protocol": protocol.name, "message": msg.name,
                "payload": _base(protocol, msg.name), "valid": True,
                "reason": "every out parameter a well-typed value",
            })
    for name, message, overrides, valid, reason in _VARIATIONS:
        cases.append({
            "protocol": name, "message": message,
            "payload": _apply(_base(by_name[name], message), overrides),
            "valid": valid, "reason": reason,
        })
    return {
        "dialect": JSON_SCHEMA_DIALECT,
        "keywords": sorted(KEYWORDS),
        "protocols": [
            {
                "source": source,
                "name": protocol.name,
                "protocol_hash": content_hash(protocol),
                "messages": [
                    {"name": msg.name, "schema": message_schema(msg, protocol)} for msg in protocol.messages
                ],
            }
            for source, protocol in protocols
        ],
        "cases": cases,
    }


def _render(vectors: dict[str, Any]) -> str:
    return json.dumps(vectors, indent=2, ensure_ascii=False) + "\n"


def _vectors() -> dict[str, Any]:
    return json.loads(VECTORS_PATH.read_text())


def test_vectors_are_current():
    """The file is what the generator writes, byte for byte: every schema
    document, protocol hash and case."""
    assert VECTORS_PATH.read_text() == _render(build_vectors())


def test_every_schema_is_derived_byte_identically():
    vectors = _vectors()
    protocols = {p.name: p for _, p in _protocols()}
    for entry in vectors["protocols"]:
        protocol = protocols[entry["name"]]
        assert content_hash(protocol) == entry["protocol_hash"]
        for msg_entry in entry["messages"]:
            msg = next(m for m in protocol.messages if m.name == msg_entry["name"])
            assert canonical_json(message_schema(msg, protocol)) == canonical_json(msg_entry["schema"])
            assert json.dumps(message_schema(msg, protocol)) == json.dumps(msg_entry["schema"])


def _case_ids() -> list[Any]:
    """One test per case, named from the generator (the file is read in the
    test, so a missing file fails the tests rather than their collection)."""
    return [
        pytest.param(i, id=f"{case['protocol']}.{case['message']}-{i}-{'valid' if case['valid'] else 'invalid'}")
        for i, case in enumerate(build_vectors()["cases"])
    ]


@pytest.mark.parametrize("index", _case_ids())
def test_case_through_the_validator(index: int):
    """The verdict of the compliant validator on the vector's own schema
    document, and acceptance (:func:`validate_out_values`) agreeing with it."""
    vectors = _vectors()
    case = vectors["cases"][index]
    entry = next(p for p in vectors["protocols"] if p["name"] == case["protocol"])
    schema = next(m["schema"] for m in entry["messages"] if m["name"] == case["message"])
    assert schema_validator(schema).is_valid(case["payload"]) is case["valid"], case["reason"]

    protocol = next(p for _, p in _protocols() if p.name == case["protocol"])
    msg = next(m for m in protocol.messages if m.name == case["message"])
    if case["valid"]:
        accepted = validate_out_values(msg, protocol, case["payload"])
        # Normalisation takes everything the validator accepted, and the
        # result is canonical JSON (what is stored and hashed).
        canonical_json(accepted)
    else:
        with pytest.raises(ValueError):
            validate_out_values(msg, protocol, case["payload"])


def _schema_keywords(schema: Any, path: str) -> list[tuple[str, str]]:
    """Every (path, keyword) in *schema*, descending into the keywords that
    hold subschemas."""
    assert isinstance(schema, dict), path
    found = [(path, k) for k in schema]
    for name, sub in schema.get("properties", {}).items():
        found += _schema_keywords(sub, f"{path}/properties/{name}")
    if "items" in schema:
        found += _schema_keywords(schema["items"], f"{path}/items")
    for i, sub in enumerate(schema.get("anyOf", [])):
        found += _schema_keywords(sub, f"{path}/anyOf/{i}")
    if isinstance(schema.get("additionalProperties"), dict):
        found += _schema_keywords(schema["additionalProperties"], f"{path}/additionalProperties")
    return found


def _patterns(schema: dict[str, Any]) -> list[str]:
    found = [schema["pattern"]] if "pattern" in schema else []
    for sub in schema.get("properties", {}).values():
        found += _patterns(sub)
    if "items" in schema:
        found += _patterns(schema["items"])
    for sub in schema.get("anyOf", []):
        found += _patterns(sub)
    return found


def test_every_schema_keeps_to_the_keyword_subset():
    """Every message schema of every vector protocol uses only
    :data:`KEYWORDS`, and its patterns no group construct (``(?``: no
    lookaround, no inline flags), so a constrained decoder enforces the same
    document the validator does (docs/refs.md section 10).  The ``x-``
    keywords are annotations: ``x-type`` sits on every scalar of
    :data:`~spall.schema.X_TYPE_SCALARS` and nowhere else."""
    vectors = _vectors()
    assert vectors["keywords"] == sorted(KEYWORDS)
    for entry in vectors["protocols"]:
        for msg in entry["messages"]:
            schema = msg["schema"]
            stray = [(p, k) for p, k in _schema_keywords(schema, msg["name"]) if k not in KEYWORDS]
            assert not stray, stray
            assert all("(?" not in pattern for pattern in _patterns(schema))
            assert schema["$schema"] == vectors["dialect"]
            x_types = [s["x-type"] for s in _subschemas(schema) if "x-type" in s]
            assert all(name in X_TYPE_SCALARS for name in x_types), x_types


def _members(value: Any) -> list[str]:
    """Every member name anywhere in *value*, at any depth."""
    if isinstance(value, dict):
        return [name for k, v in value.items() for name in (k, *_members(v))]
    if isinstance(value, list):
        return [name for v in value for name in _members(v)]
    return []


def test_no_message_schema_has_a_format():
    """Record 0034: a decoder reads ``format`` in place of the pattern, or
    refuses the schema for one it does not know, so no message schema has
    ``format`` or ``contentEncoding`` anywhere, whatever the keyword list
    says."""
    for entry in _vectors()["protocols"]:
        for msg in entry["messages"]:
            found = {"format", "contentEncoding"} & set(_members(msg["schema"]))
            assert not found, (entry["name"], msg["name"], found)


def _subschemas(schema: dict[str, Any]) -> list[dict[str, Any]]:
    found = [schema]
    for sub in schema.get("properties", {}).values():
        found += _subschemas(sub)
    if "items" in schema:
        found += _subschemas(schema["items"])
    for sub in schema.get("anyOf", []):
        found += _subschemas(sub)
    return found


def test_x_type_names_the_charter_scalar():
    """Each scalar the JSON type does not name carries its charter name, an
    optional one too, so a form keys on it (as the Studio does)."""
    vectors = _vectors()
    types = next(p for p in vectors["protocols"] if p["name"] == "Types")
    scalars = next(m for m in types["messages"] if m["name"] == "Scalars")["schema"]["properties"]
    expected = {"count": "Integer", "amount": "Decimal", "score": "Float", "day": "Date", "at": "DateTime",
                "span": "Duration", "link": "URI", "uuid": "UUID", "bytes": "Bytes", "data": "JSON"}
    assert {name: s["x-type"] for name, s in scalars.items() if "x-type" in s} == expected
    shapes = next(m for m in types["messages"] if m["name"] == "Shapes")["schema"]["properties"]
    assert shapes["maybeAmount"]["x-type"] == "Decimal"
    assert [alt.get("type") for alt in shapes["maybeAmount"]["anyOf"]] == ["number", "string", "null"]
    assert shapes["maybeData"]["x-type"] == "JSON"
    assert [alt["type"] for alt in shapes["maybeData"]["anyOf"]] == [
        "string", "number", "boolean", "object", "array", "null"]


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_message_schemas.py --write")
    VECTORS_PATH.parent.mkdir(exist_ok=True)
    VECTORS_PATH.write_text(_render(build_vectors()))
    print(f"wrote {VECTORS_PATH}")
