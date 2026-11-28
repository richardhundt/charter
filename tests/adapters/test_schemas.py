"""The schemas adapter: what a message template asks for, as JSON Schema.

``flint.adapters.schemas`` is the first adapter: a convenience around the
core, decided on 2026-11-25 (``docs/founding.md``, "Direction").  The engine
names what a sender must supply; this writes it as a schema for a form, and
writes one schema over several message templates for a sender that chooses
and fills in at once.  The tests hold both to the engine: what a schema
accepts, filled into a template, is a transaction the engine does not call
malformed, and what the engine accepts is a document the union accepts.

A JSON Schema validator is used here, in the tests only.  No constrained
decoder is: none of this is checked against one.
"""

from __future__ import annotations

import ast
import json
import time
from itertools import product
from pathlib import Path
from typing import Any

import pytest

from flint.adapters.schemas import Schemas
from flint.ail import Charters
from flint.engine import Engine
from flint.model.integrity import KeyIntegrity
from flint.model.models import Adornment
from flint.model.protocol import Protocol
from flint.adapters.json_schema import message_schema
from flint.model.normal_form import normalize_value
from flint.verifier.synthetic import synthetic_value
from tests.support import schema_validator

ROOT = Path(__file__).parents[2]
DIALECT = "https://json-schema.org/draft/2020-12/schema"


def _one(source: str) -> Protocol:
    (protocol,) = Charters().compile(source).values()
    return protocol


REVIEW = _one("""protocol Review {
  roles { author: Agent; reviewer: Agent; }
  bindings { id: String @key @external; spec: String @external; r: String @key; code: String; verdict: String; }
  messages {
    author -> reviewer.Submit { in id; in spec; out r; out code; }
    reviewer -> author.Review { in id; in r; in code; out verdict; }
  }
}""")
SEED = {"id": "PR-482", "spec": "Rate-limit the upload endpoint"}
H = REVIEW.content_hash


def _object(**properties: dict[str, Any]) -> dict[str, Any]:
    """The schema of an object with exactly these members."""
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def _alternative(message: str, keys: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    """One alternative of the union: the schema of one template's whole transaction."""
    return _object(
        protocol={"const": H}, message={"const": message}, keys=_object(**{k: {"const": v} for k, v in keys.items()}), out=out,
    )


def _two_rounds() -> dict[str, Any]:
    record = Engine(REVIEW).initial_record(SEED)
    for r in ("1", "2"):
        submit = {"protocol": H, "message": "Submit", "keys": {"id": "PR-482"}, "out": {"r": r, "code": f"commit {r}"}}
        record = Engine(REVIEW).step(record, submit)["record"]
    return record


# -- what one template asks for ----------------------------------------------------------------------


def test_the_supply_schema_is_the_published_schema_of_the_templates_message() -> None:
    start = Engine(REVIEW).initial_record(SEED)
    [template] = Engine(REVIEW).enabled(start, "author")
    assert template["supply"] == ["code", "r"]
    schema = Schemas(REVIEW).supply(template)
    assert schema == {"$schema": DIALECT, **_object(code={"type": "string"}, r={"type": "string"})}
    [submit] = [m for m in REVIEW.messages if m.name == template["message"]]
    assert schema == message_schema(submit, REVIEW)
    assert schema["required"] == template["supply"]


def test_what_the_supply_schema_accepts_makes_a_transaction_and_what_it_refuses_a_malformed_one() -> None:
    """A person at a form: the template's fixed parts are shown, each member of
    the schema is an input, and what is entered is validated against it."""
    start = Engine(REVIEW).initial_record(SEED)
    [template] = Engine(REVIEW).enabled(start, "author")
    accepts = schema_validator(Schemas(REVIEW).supply(template)).is_valid
    good = {"r": "1", "code": "commit 9f3c1e7"}
    assert accepts(good)
    assert Engine(REVIEW).decide(start, Engine.fill(template, good))["outcome"] == "accepted"
    for bad in ({"r": "1"}, {"r": "1", "code": 7}, {"r": "1", "code": "c", "spec": "x"}, {"code": "c"}):
        assert not accepts(bad)
        assert Engine(REVIEW).decide(start, Engine.fill(template, bad))["outcome"] == "malformed"


def test_a_schema_cannot_say_that_a_minted_key_is_new() -> None:
    record = _two_rounds()
    [template] = Engine(REVIEW).enabled(record, "author")
    used = {"r": "1", "code": "another"}
    assert schema_validator(Schemas(REVIEW).supply(template)).is_valid(used)
    assert schema_validator(Schemas(REVIEW).transaction([template])).is_valid(Engine.fill(template, used))
    assert Engine(REVIEW).decide(record, Engine.fill(template, used))["outcome"] == "refused"


# -- one schema for several message templates ------------------------------------------------------------------


def test_the_union_is_one_schema_for_the_templates_together() -> None:
    """A model decoding a message: it chooses and fills in at once.  Two
    rounds of one message have the same supply schema; the keys, as
    constants, tell them apart."""
    record = _two_rounds()
    templates = Engine(REVIEW).enabled(record, "reviewer")
    assert [(e["message"], e["keys"]) for e in templates] == [
        ("Review", {"id": "PR-482", "r": "1"}), ("Review", {"id": "PR-482", "r": "2"}),
    ]
    assert Schemas(REVIEW).supply(templates[0]) == Schemas(REVIEW).supply(templates[1])
    union = Schemas(REVIEW).transaction(templates)
    verdict = _object(verdict={"type": "string"})
    assert union == {
        "$schema": DIALECT,
        "anyOf": [
            _alternative("Review", {"id": "PR-482", "r": "1"}, verdict),
            _alternative("Review", {"id": "PR-482", "r": "2"}, verdict),
        ],
    }
    whole = schema_validator(union)
    each = [schema_validator(alternative) for alternative in union["anyOf"]]
    for r in ("1", "2"):
        document = {"protocol": H, "message": "Review", "keys": {"id": "PR-482", "r": r}, "out": {"verdict": "approved"}}
        assert whole.is_valid(document)
        assert [v.is_valid(document) for v in each] == [r == "1", r == "2"]     # exactly one alternative
        assert Engine(REVIEW).decide(record, document)["outcome"] == "accepted"         # the document is a transaction
    good = {"protocol": H, "message": "Review", "keys": {"id": "PR-482", "r": "1"}, "out": {"verdict": "x"}}
    assert whole.is_valid(good)
    for other in (
        {**good, "keys": {"id": "PR-482", "r": "3"}},                       # a round that is not open
        {**good, "keys": {"id": "PR-482"}},                                 # no round
        {**good, "message": "Submit", "keys": {"id": "PR-482"}, "out": {"r": "3", "code": "c"}},   # not this role's
        {**good, "out": {"verdict": 1}},                                    # a value of the wrong type
        {**good, "in": {"code": "commit 1"}},                               # what the message reads, copied back
        {**good, "protocol": "sha256:" + "0" * 64},                         # another protocol
        {k: v for k, v in good.items() if k != "protocol"},                 # no protocol
    ):
        assert not whole.is_valid(other)


def test_the_union_of_one_template_is_anyof_of_one_and_of_none_is_an_error() -> None:
    start = Engine(REVIEW).initial_record(SEED)
    templates = Engine(REVIEW).enabled(start, "author")
    assert Schemas(REVIEW).transaction(templates) == {
        "$schema": DIALECT,
        "anyOf": [_alternative("Submit", {"id": "PR-482"}, _object(code={"type": "string"}, r={"type": "string"}))],
    }
    assert Engine(REVIEW).enabled(start, "reviewer") == []
    with pytest.raises(ValueError, match="no message template: nothing is enabled, so there is no transaction to describe"):
        Schemas(REVIEW).transaction([])
    with pytest.raises(ValueError, match="the message templates: a list is expected"):
        Schemas(REVIEW).transaction(templates[0])


def test_a_template_that_is_not_one_of_this_protocols_is_refused() -> None:
    """A template names its protocol by hash and does not carry it, so the
    adapter is handed the protocol and refuses a template of another."""
    start = Engine(REVIEW).initial_record(SEED)
    [template] = Engine(REVIEW).enabled(start, "author")
    form = "a message template: an object with exactly 'protocol', 'message', 'keys', 'in' and 'supply' is expected"
    for wrong, sentence in (
        ("Submit", form),
        ({"message": "Submit"}, form),
        ({**template, "sender": "author"}, form),
        ({k: v for k, v in template.items() if k != "protocol"}, form),
        ({**template, "protocol": "sha256:" + "0" * 64}, "a message template: it is of protocol 'sha256:0{64}', and this is protocol 'Review'"),
        ({**template, "message": "Merge"}, "a message template: 'Merge' is not a message of protocol 'Review'"),
        ({**template, "supply": ["code"]},
         "a message template: 'Submit' of protocol 'Review' produces \\['code', 'r'\\], and the template's supply is \\['code'\\]"),
    ):
        with pytest.raises(ValueError, match=sentence):
            Schemas(REVIEW).supply(wrong)
        with pytest.raises(ValueError, match=sentence):
            Schemas(REVIEW).transaction([wrong])


# -- the seam ---------------------------------------------------------------------------------------


def test_the_adapter_reads_the_core_and_the_core_does_not_read_it() -> None:
    """What the seam is: the adapter takes the protocol model from the core,
    the message schema from the writer beside it
    (``flint.adapters.json_schema``), and the message templates as data.  It
    calls nothing of the engine.  The writer reads the model and nothing
    else.  Nothing in the package imports an adapter."""
    source = ROOT / "src" / "flint"
    imported = _imports_of_the_package(source / "adapters" / "schemas.py")
    assert imported == {
        ("flint.model.models", "Adornment"), ("flint.model.models", "MessageDefinition"), ("flint.model.protocol", "Protocol"),
        ("flint.engine.types", "Template"),     # the shape of a message template, as a typed dictionary
        ("flint.model.names", "sorted_names"),
        ("flint.adapters.json_schema", "JSON_SCHEMA_DIALECT"), ("flint.adapters.json_schema", "JsonSchema"),
        ("flint.adapters.json_schema", "message_schema"),
    }
    writer = _imports_of_the_package(source / "adapters" / "json_schema.py")
    assert {module for module, _ in writer} == {
        "flint.model.models", "flint.model.names", "flint.model.patterns", "flint.model.protocol", "flint.model.values",
    }
    for path in source.rglob("*.py"):
        if "adapters" in path.relative_to(source).parts:
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            names += [alias.name for alias in node.names] if isinstance(node, (ast.Import, ast.ImportFrom)) else []
            assert not any("adapters" in name for name in names), path


def _imports_of_the_package(path: Path) -> set[tuple[str, str]]:
    """Each name that the module at *path* imports from this package, with
    the module it comes from."""
    tree = ast.parse(path.read_text())
    return {
        (node.module, alias.name)
        for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and (node.level or node.module.startswith("flint"))
        for alias in node.names
    }


# -- every fixture -------------------------------------------------------------------------------------

LINES = 150
SECONDS = 20.0


def _fixtures() -> list[Any]:
    found = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
            if KeyIntegrity(protocol).violations:       # the engine refuses it; the engine's tests hold that
                continue
            found.append(pytest.param(protocol, id=f"{path.relative_to(ROOT)}:{name}"))
    return found


@pytest.mark.parametrize("protocol", _fixtures())
def test_on_every_fixture_the_schemas_agree_with_the_engine(protocol: Protocol) -> None:
    """A walk by the engine alone, over at most ``LINES`` lines and
    ``SECONDS`` seconds of each fixture: at every line and for every role,
    each message template is filled in from a small palette.  Each filled
    template is a document its supply schema and the union accept, and never
    malformed; and one that is accepted extends the walk."""
    types = {p.name: p.type for p in protocol.parameters}
    keys = {p.name for p in protocol.parameters if p.key}
    external = [p.name for p in protocol.parameters if p.external]
    seed = {name: normalize_value(synthetic_value(types[name], name, 0), types[name]) for name in external}
    by_name = {m.name: m for m in protocol.messages}
    start = Engine(protocol).initial_record(seed)
    seen = {json.dumps(start, sort_keys=True, default=float)}
    queue = [start]
    deadline = time.monotonic() + SECONDS
    filled = accepted = 0
    while queue and time.monotonic() < deadline:
        record = queue.pop()
        for role in protocol.roles:
            templates = Engine(protocol).enabled(record, role.name)
            if not templates:
                continue
            union = schema_validator(Schemas(protocol).transaction(templates))
            for template in templates:
                schema = Schemas(protocol).supply(template)
                assert schema == message_schema(by_name[template["message"]], protocol)
                assert schema["required"] == template["supply"]
                supply = schema_validator(schema)
                # two values for a key the message mints, one for anything else
                choices = [[synthetic_value(types[n], n, i) for i in range(2 if n in keys else 1)] for n in template["supply"]]
                for chosen in product(*choices):
                    supplied = dict(zip(template["supply"], chosen, strict=True))
                    transaction = Engine.fill(template, supplied)
                    assert transaction["protocol"] == protocol.content_hash
                    filled += 1
                    assert supply.is_valid(supplied), (protocol.name, template["message"], supplied)
                    assert union.is_valid(transaction), (protocol.name, transaction)
                    result = Engine(protocol).step(record, transaction)
                    assert result["outcome"]["outcome"] != "malformed", (protocol.name, transaction, result["outcome"])
                    if result["outcome"]["outcome"] == "accepted":
                        accepted += 1
                        key = json.dumps(result["record"], sort_keys=True, default=float)
                        if key not in seen and len(seen) < LINES:
                            seen.add(key)
                            queue.append(result["record"])
    # every fixture's opening message is offered and can be filled in
    assert filled > 0 and accepted > 0, protocol.name
