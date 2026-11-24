"""The values of the string scalars (record 0029), on the shared vector.

``vectors/scalars.json`` holds, for ``Date``, ``DateTime``, ``Duration``,
``URI``, ``UUID`` and ``Bytes``, the schema a type lowers to, values it
accepts with the normalised form each is bound in, and values it refuses.
Every value a pattern accepts has a normalised form the pattern accepts too
(record 0031).  The Rust plane reads the same file
(``crates/flint-wire/tests/scalar_values.rs``).  The pattern is the whole of
a type's validity: these tests ask the compliant validator, never a parser.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from spall.charter import compile_charter
from spall.errors import InvalidValues
from spall.models import ScalarType
from spall.schema import json_schema, normalize_value, normalize_values, type_validator, validate_out_values

VECTORS: dict[str, Any] = json.loads((Path(__file__).parent / "vectors" / "scalars.json").read_text())["types"]

NAMES = sorted(VECTORS)

def _scalar(name: str) -> ScalarType:
    return ScalarType.model_validate({"kind": "scalar", "name": name})


@pytest.mark.parametrize("name", NAMES)
def test_the_schema_is_the_vectors(name: str) -> None:
    """The type lowers to the vector's schema, byte for byte, and the
    schema is a valid schema of the dialect the message schemas name."""
    schema = json_schema(_scalar(name))
    assert schema == VECTORS[name]["schema"]
    assert json.dumps(schema) == json.dumps(VECTORS[name]["schema"])
    Draft202012Validator.check_schema(schema)
    assert "(?" not in schema["pattern"], "no lookaround, no inline flag"


@pytest.mark.parametrize("name", NAMES)
def test_accepted_values_are_bound_normalised(name: str) -> None:
    t = _scalar(name)
    validator = type_validator(t)
    for case in VECTORS[name]["accepted"]:
        assert validator.is_valid(case["value"]), case["reason"]
        assert normalize_value(case["value"], t) == case["normalised"], case["reason"]
        # The normalised form is a value of the type, and its own form.
        assert validator.is_valid(case["normalised"]), case["reason"]
        assert normalize_value(case["normalised"], t) == case["normalised"], case["reason"]


@pytest.mark.parametrize("name", NAMES)
def test_refused_values_are_refused(name: str) -> None:
    validator = type_validator(_scalar(name))
    for case in VECTORS[name]["refused"]:
        assert not validator.is_valid(case["value"]), case["reason"]


@pytest.mark.parametrize("name", NAMES)
def test_a_key_scope_is_matched_normalised(name: str) -> None:
    """A key bound from each accepted value is reached by a key scope that
    spells it as the vector does, not only as it is bound: a key scope is
    normalised as the values are (spec 6.8; issue 134)."""
    protocol = compile_charter(f"""
roleType User
protocol Keyed {{
  roles {{ a: Agent; b: User; }}
  bindings {{ k: {name} @key; done: String; }}
  messages {{ a -> b.Open {{ out k; }} a -> b.Close {{ in k; out done; }} }}
}}
""")["Keyed"]
    [open_] = [m for m in protocol.messages if m.name == "Open"]
    for case in VECTORS[name]["accepted"]:
        bound = validate_out_values(open_, protocol, {"k": case["value"]})
        assert bound == normalize_values(protocol, {"k": case["value"]}) == {"k": case["normalised"]}, case["reason"]


PROTOCOL = compile_charter("""
roleType User
protocol Stamp {
  roles { clerk: Agent; desk: User; }
  bindings { id: String @key; at: DateTime; }
  messages { clerk -> desk.Stamped { out id; out at; } }
}
""")["Stamp"]


def test_a_refused_value_names_the_parameter_and_the_pattern() -> None:
    [message] = PROTOCOL.messages
    with pytest.raises(InvalidValues) as refused:
        validate_out_values(message, PROTOCOL, {"id": "s-1", "at": "2026-11-04T09:30:00"})
    pattern = VECTORS["DateTime"]["schema"]["pattern"]
    assert str(refused.value) == f"Parameter 'at': expected type 'DateTime'; $.at: '2026-11-04T09:30:00' does not match {pattern!r}"
