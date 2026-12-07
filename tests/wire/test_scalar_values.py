"""String-scalar validation and normalization over ``vectors/scalars.json``.

``vectors/scalars.json`` holds, for ``Date``, ``DateTime``, ``Duration``,
``URI``, ``UUID``, and ``Bytes``, the schema each type lowers to, accepted
values with their normalized forms, and rejected values.  Every accepted value
normalizes to a form that the pattern also accepts.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from charter.ail import Charters
from charter.model.models import Scalar, ScalarType
from charter.adapters.json_schema import json_schema
from charter.model.normal_form import normalize_value
from tests.support import both_accept, validate_out_values

VECTORS: dict[str, Any] = json.loads((Path(__file__).parent / "vectors" / "scalars.json").read_text())["types"]

NAMES = sorted(VECTORS)

def _scalar(name: str) -> ScalarType:
    return ScalarType(Scalar(name))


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
    for case in VECTORS[name]["accepted"]:
        assert both_accept(case["value"], t), case["reason"]
        assert normalize_value(case["value"], t) == case["normalised"], case["reason"]
        # The normalised form is a value of the type, and its own form.
        assert both_accept(case["normalised"], t), case["reason"]
        assert normalize_value(case["normalised"], t) == case["normalised"], case["reason"]


@pytest.mark.parametrize("name", NAMES)
def test_refused_values_are_refused(name: str) -> None:
    for case in VECTORS[name]["refused"]:
        assert not both_accept(case["value"], _scalar(name)), case["reason"]


@pytest.mark.parametrize("name", NAMES)
def test_a_key_scope_is_matched_normalised(name: str) -> None:
    """Key scopes normalize values identically to message bindings (section 6.5)."""
    protocol = Charters().compile(f"""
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
        assert bound == {"k": normalize_value(case["value"], protocol.parameter("k").type)} == {"k": case["normalised"]}, case["reason"]


PROTOCOL = Charters().compile("""
roleType User
protocol Stamp {
  roles { clerk: Agent; desk: User; }
  bindings { id: String @key; at: DateTime; }
  messages { clerk -> desk.Stamped { out id; out at; } }
}
""")["Stamp"]


def test_a_refused_value_names_the_parameter_and_its_type() -> None:
    [message] = PROTOCOL.messages
    with pytest.raises(ValueError) as refused:
        validate_out_values(message, PROTOCOL, {"id": "s-1", "at": "2026-11-04T09:30:00"})
    assert str(refused.value) == "Parameter 'at': expected type 'DateTime'; wrong type at at"
