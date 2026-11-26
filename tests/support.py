"""The model's classes to and from plain dicts, for tests.

Several tests take a well-formed protocol, change one member and hand the
result to the model, to show that the model itself refuses it.  They write
the change as a dict, with ``is`` for the adornment and a type as the
canonical form writes one.  These two functions go between that shape and
the classes.  They are for tests only: the form a protocol travels in is the
document (``flint.document``), and it has its own reader.

Nothing is checked here beyond naming a member the class does not have; the
classes check what they are built from.
"""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from enum import Enum
from typing import Any

from jsonschema import Draft202012Validator, ValidationError, validators
from jsonschema.protocols import Validator

from flint.document import _type
from flint.model.schema import _ecma_regex, accepts, json_schema
from flint.model.models import (
    Designation,
    EnumType,
    ListType,
    MessageDefinition,
    MessageParameter,
    OptionalType,
    ParameterDefinition,
    Protocol,
    RecordField,
    RecordType,
    RefType,
    RoleDefinition,
    RoleTypeDefinition,
    ScalarType,
)

_KIND = {ScalarType: "scalar", OptionalType: "optional", ListType: "list", RecordType: "record", RefType: "ref", EnumType: "enum"}


def as_dict(value: Any) -> Any:
    """*value* as plain data: a class of the model as a dict of its fields
    (``is`` for the adornment; a type with its ``kind``, a scalar without
    digits it does not declare), a list item by item, an enumeration member
    as its value."""
    if is_dataclass(value) and not isinstance(value, type):
        out = {("is" if f.name == "is_" else f.name): as_dict(getattr(value, f.name)) for f in fields(value)}
        if type(value) in _KIND:
            out = {"kind": _KIND[type(value)], **out}
        if isinstance(value, ScalarType):
            out = {k: v for k, v in out.items() if v is not None}
        return out
    if isinstance(value, (list, tuple)):
        return [as_dict(v) for v in value]
    if isinstance(value, dict):
        return {k: as_dict(v) for k, v in value.items()}
    if isinstance(value, Enum):
        return value.value
    return value


def _each(cls: type, items: Any) -> Any:
    return [from_dict(cls, item) for item in items] if isinstance(items, (list, tuple)) else items


def _datatype(value: Any) -> Any:
    return _type(value) if isinstance(value, dict) else value


def _adornment(value: Any) -> Any:
    return Designation(value) if isinstance(value, str) and not isinstance(value, Designation) else value


_READ: dict[type, dict[str, Any]] = {
    Protocol: {
        "roles": lambda v: _each(RoleDefinition, v),
        "parameters": lambda v: _each(ParameterDefinition, v),
        "messages": lambda v: _each(MessageDefinition, v),
        "role_types": lambda v: _each(RoleTypeDefinition, v),
    },
    ParameterDefinition: {"is": _adornment, "datatype": _datatype},
    MessageDefinition: {"parameters": lambda v: _each(MessageParameter, v)},
    MessageParameter: {"is": _adornment},
    RecordField: {"type": _datatype},
}


def from_dict(cls: type, data: Any) -> Any:
    """An instance of *cls* from *data*, a dict as :func:`as_dict` writes one
    (an instance is returned as it is).  A parameter type is read with
    :func:`_datatype`, by its ``kind``.  A member the class does not have is
    a ``TypeError``, from the class."""
    if not isinstance(data, dict):
        return data
    if cls in _KIND:
        return _type(data)
    read = _READ.get(cls, {})
    return cls(**{("is_" if k == "is" else k): read.get(k, lambda v: v)(v) for k, v in data.items()})



# -- the published schema, held to the engine's check ----------------------------------------
#
# The engine checks a value against its declared type directly
# (``flint.model.schema.type_refusal``) and runs no schema.  The JSON Schema it
# publishes for others says the same rule; these helpers are how the tests
# hold the two together, with a JSON Schema validator that only the tests
# depend on.


def _pattern(validator: Validator, pattern: str, instance: Any, schema: dict[str, Any]) -> Any:
    if validator.is_type(instance, "string") and _ecma_regex(pattern).search(instance) is None:
        yield ValidationError(f"{instance!r} does not match {pattern!r}")


_SchemaValidator: type[Validator] = validators.extend(Draft202012Validator, {"pattern": _pattern})
"""Draft 2020-12 with ``pattern`` read as ECMA-262 anchors it, the dialect
JSON Schema names.  The published schemas carry no ``format``."""


def schema_validator(schema: dict[str, Any]) -> Validator:
    """A JSON Schema validator for a published *schema*."""
    _SchemaValidator.check_schema(schema)
    return _SchemaValidator(schema)


def both_accept(value: Any, t: Any) -> bool:
    """Whether *value* is a value of the declared type *t* by the engine's
    check, having asserted that the schema published for *t* says the same."""
    direct = accepts(value, t)
    by_schema = schema_validator(json_schema(t)).is_valid(value)
    assert by_schema is direct, f"the check says {direct} and the published schema {by_schema}: {value!r} as {t!r}"
    return direct
