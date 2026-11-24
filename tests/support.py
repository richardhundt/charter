"""The model's classes to and from plain dicts, for tests.

Several tests take a well-formed protocol, change one member and hand the
result to the model, to show that the model itself refuses it.  They write
the change as a dict, with ``is`` for the adornment and a type as the
canonical form writes one.  These two functions go between that shape and
the classes.  They are for tests only: the form a protocol travels in is the
document (``spall.document``), and it has its own reader.

Nothing is checked here beyond naming a member the class does not have; the
classes check what they are built from.
"""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from enum import Enum
from typing import Any

from spall.document import _type
from spall.models import (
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
