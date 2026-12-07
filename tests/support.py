"""The model's classes to and from plain dicts, for tests.

Several tests take a well-formed protocol, change one member and hand the
result to the model, to show that the model itself refuses it.  They write
the change as a dict, with ``is`` for the adornment and a type as the
canonical form writes one.  These two functions go between that shape and
the classes.  They are for tests only: the form a protocol travels in is the
document (``charter.document``), and it has its own reader.

Nothing is checked here beyond naming a member the class does not have; the
classes check what they are built from.
"""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from enum import Enum
from typing import Any

from jsonschema import Draft202012Validator, ValidationError, validators
from jsonschema.protocols import Validator

from charter.ail.printer import describe_type
from charter.adapters.json_schema import json_schema
from charter.model.check import _ecma_regex, type_problem
from charter.model.normal_form import normalize_value
from charter.model.models import (
    Adornment,
    EnumType,
    ListType,
    MessageDefinition,
    MessageParameter,
    OptionalType,
    ParameterDefinition,
    StructField,
    StructType,
    RefType,
    RoleDefinition,
    RoleTypeDefinition,
    ScalarType,
    type_from_body,
)
from charter.model.protocol import Protocol

_KIND = {ScalarType: "scalar", OptionalType: "optional", ListType: "list", StructType: "struct", RefType: "ref", EnumType: "enum"}


def as_dict(value: Any) -> Any:
    """*value* as plain data: a class of the model as a dict of the fields it
    is built from, a list item by item, an enumeration member as its value.
    Two members are written as a body writes them: a parameter of a protocol
    has ``is``, ``in`` when it is external and ``out`` when it is not, and a
    parameter in a message has ``is`` for its adornment.  A type has its
    ``type``, and a scalar no digits that it does not declare.  The hash of
    a protocol is not among the members: it is worked out when a protocol is
    built and is not handed in."""
    if isinstance(value, ParameterDefinition):
        return {
            "name": value.name, "is": "in" if value.external else "out", "key": value.key, "type": as_dict(value.type),
            "role": value.role, "private": value.private, "nilable": value.nilable, "personal": value.personal,
        }
    if isinstance(value, MessageParameter):
        return {"name": value.name, "is": value.adornment.value}
    if is_dataclass(value) and not isinstance(value, type):
        out = {f.name: as_dict(getattr(value, f.name)) for f in fields(value) if f.init}
        if type(value) in _KIND:
            out = {"type": _KIND[type(value)], **out}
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


def _type(value: Any) -> Any:
    return type_from_body(value) if isinstance(value, dict) else value


def _external(value: Any) -> Any:
    """``in`` is external and ``out`` is not; anything else is handed on as
    it is, for the model to refuse."""
    if value in ("in", "out"):
        return value == "in"
    return value


def _adornment(value: Any) -> Any:
    return Adornment(value) if isinstance(value, str) and not isinstance(value, Adornment) else value


_READ: dict[type, dict[str, Any]] = {
    Protocol: {
        "roles": lambda v: _each(RoleDefinition, v),
        "parameters": lambda v: _each(ParameterDefinition, v),
        "messages": lambda v: _each(MessageDefinition, v),
        "role_types": lambda v: _each(RoleTypeDefinition, v),
    },
    ParameterDefinition: {"is": _external, "type": _type},
    MessageDefinition: {"parameters": lambda v: _each(MessageParameter, v)},
    MessageParameter: {"is": _adornment},
    StructField: {"type": _type},
}

_MEMBER: dict[type, dict[str, str]] = {
    ParameterDefinition: {"is": "external"},
    MessageParameter: {"is": "adornment"},
}
"""The member of the class that a name in a dict stands for, where the two
differ."""


def from_dict(cls: type, data: Any) -> Any:
    """An instance of *cls* from *data*, a dict as :func:`as_dict` writes one
    (an instance is returned as it is).  A parameter type is read with
    :func:`_type`, by its ``type``.  A member the class does not have is
    a ``TypeError``, from the class."""
    if not isinstance(data, dict):
        return data
    if cls in _KIND:
        return type_from_body(data)
    read = _READ.get(cls, {})
    member = _MEMBER.get(cls, {})
    return cls(**{member.get(k, k): read.get(k, lambda v: v)(v) for k, v in data.items()})



# -- the published schema, held to the engine's check ----------------------------------------
#
# The engine checks a value against its declared type directly
# (``charter.model.check.type_problem``) and runs no schema.  The JSON Schema it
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


def accepts(value: Any, t: Any) -> bool:
    """Whether *value* is a value of the declared type *t*: the check of the
    types has no refusal for it."""
    return type_problem(value, t, []) is None


def validate_out_values(message: MessageDefinition, protocol: Protocol, values: Any) -> dict[str, Any]:
    """The tests' way to hand values to the check of the types through one
    message, with no state: a value for each parameter the message adorns
    ``out`` and no other name, each of its declared type
    (``charter.model.check.type_problem``), and the accepted values in their
    normal form (``normalize_value``).  The first thing wrong is a
    ``ValueError``; for a value of the wrong type its text names the
    parameter, its declared type, and the problem as ``kind at place``.  The
    engine applies the same rule to the ``out`` of a transaction and reports
    every problem as data (``Engine.decide``); this helper is not part
    of the reference."""
    if not isinstance(values, dict):
        raise ValueError(f"Message '{message.name}': the values are an object, not {values!r}")
    outs = [mp.name for mp in message.parameters if mp.adornment is Adornment.OUT]
    for name in outs:
        if name not in values:
            raise ValueError(f"Message '{message.name}': a value for '{name}' is required")
    extra = sorted(str(name) for name in values if name not in outs)
    if extra:
        raise ValueError(f"Message '{message.name}': '{extra[0]}' is not a parameter the message produces")
    for name in outs:
        declared = protocol.parameter(name).type
        found = type_problem(values[name], declared, [name])
        if found is not None:
            place = ".".join(str(step) for step in found["at"])
            raise ValueError(f"Parameter '{name}': expected type '{describe_type(declared)}'; {found['problem']} at {place}")
    return {name: normalize_value(value, protocol.parameter(name).type) for name, value in values.items()}
