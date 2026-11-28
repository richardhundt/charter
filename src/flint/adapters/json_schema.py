"""The JSON Schema of a declared type and of a message.

:func:`json_schema` and :func:`message_schema` write the rule of the check
of a value (:mod:`flint.model.check`) as a JSON Schema, for a form, a
constrained decoder or any other system that reads one.  It is written in a
keyword subset such a decoder enforces as well (``type``, ``properties``,
``required``, ``additionalProperties``, ``items``, ``enum``, ``anyOf``,
``pattern``, ``minimum``, ``maximum``), positively, without ``format``,
``contentEncoding``, conditionals or lookaround.  ``x-type`` and ``x-ref``
are annotations, which nothing relies on.

Nothing here runs a schema, and the engine reads none: the tests hold the
published schema to the check, value by value, with a JSON Schema validator
of their own.  The patterns are the model's (:mod:`flint.model.patterns`).
"""

from __future__ import annotations

from typing import Any

from flint.model.models import (
    Adornment,
    EnumType,
    ListType,
    MessageDefinition,
    OptionalType,
    ParamType,
    StructType,
    RefType,
    Scalar,
    ScalarType,
)
from flint.model.names import sorted_names
from flint.model.patterns import PLAIN_DECIMAL_PATTERN, STRING_PATTERNS, URI_PATTERN, digits_pattern
from flint.model.protocol import Protocol
from flint.model.values import MAX_SAFE_INTEGER

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
"""The dialect every message schema names in ``$schema`` and is validated in."""

JsonSchema = dict[str, Any]
"""A JSON Schema, as a JSON object."""

X_TYPE_SCALARS = frozenset({
    Scalar.DECIMAL, Scalar.DATE, Scalar.DATETIME, Scalar.DURATION, Scalar.URI, Scalar.UUID, Scalar.BYTES, Scalar.INTEGER,
    Scalar.FLOAT, Scalar.JSON,
})
"""The scalars whose schema carries ``x-type``: those the JSON type alone
does not name, and ``Integer`` and ``Float``.  ``String`` and ``Boolean`` are
their JSON type."""


def json_schema(t: ParamType) -> JsonSchema:
    """JSON Schema for a declared parameter type.

    ``T?`` admits ``null`` (:func:`_optional_schema`); structs close over
    their fields; an ``Integer`` is bounded by ±(2^53 − 1); a ``Decimal`` is
    a plain decimal string, never a number, which normalisation turns into
    its canonical string; a string scalar is its pattern
    (:data:`flint.model.patterns.STRING_PATTERNS`); a ``Ref<K>`` is
    :func:`_ref_schema`.
    ``x-type`` (the name of the scalar, :data:`X_TYPE_SCALARS`, as ``x-ref``
    names ``K``) is an annotation, for forms, which nothing relies on.  No
    schema has ``format`` or ``contentEncoding``.
    """
    match t:
        case ScalarType():
            return _scalar_schema(t)
        case OptionalType():
            return _optional_schema(t)
        case ListType(item=item):
            return {"type": "array", "items": json_schema(item)}
        case RefType():
            return _ref_schema(t)
        case EnumType(values=values):
            return {"type": "string", "enum": list(values)}
        case StructType(fields=fields):
            return {
                "type": "object",
                "properties": {struct_field.name: json_schema(struct_field.type) for struct_field in fields},
                "required": sorted_names(struct_field.name for struct_field in fields),
                "additionalProperties": False,
            }
        case _:
            raise TypeError(f"{t!r} is not a parameter type")


def _scalar_schema(t: ScalarType) -> JsonSchema:
    """The schema of a scalar, with ``x-type`` when the JSON type alone does
    not name it (:data:`X_TYPE_SCALARS`)."""
    schema: JsonSchema
    match t.name:
        case Scalar.JSON:
            # Any JSON value but ``null``: a null inside one is data.
            schema = {"anyOf": [{"type": kind} for kind in ("string", "number", "boolean", "object", "array")]}
        case Scalar.DECIMAL if t.precision is not None and t.scale is not None:
            schema = _digits_schema(t.precision, t.scale)
        case Scalar.DECIMAL:
            # A string only: a JSON number is a double and cannot carry
            # exact digits.  It is held as the normalised string.
            schema = {"type": "string", "pattern": PLAIN_DECIMAL_PATTERN}
        case Scalar.FLOAT:
            schema = {"type": "number"}
        case Scalar.INTEGER:
            schema = {"type": "integer", "minimum": -MAX_SAFE_INTEGER, "maximum": MAX_SAFE_INTEGER}
        case Scalar.BOOLEAN:
            schema = {"type": "boolean"}
        case name if name in STRING_PATTERNS:
            schema = {"type": "string", "pattern": STRING_PATTERNS[name]}
        case _:
            schema = {"type": "string"}     # a String
    if t.name in X_TYPE_SCALARS:
        schema["x-type"] = t.name.value
    return schema


_ONE_TYPE = "one type"
_ALTERNATIVES = "alternatives"
_WIDENED = "widened"


def _schema_shape(t: ParamType) -> str:
    """Which of three shapes the schema of *t* has, said from *t* alone:

    * one ``type`` that is a string: every type but those below;
    * alternatives under ``anyOf`` and no ``type``: ``JSON``, and ``T?``
      when the schema of ``T`` is not of the first shape;
    * a ``type`` that is a list with ``"null"`` in it: ``T?`` when the
      schema of ``T`` is of the first shape."""
    match t:
        case OptionalType(inner=inner):
            return _WIDENED if _schema_shape(inner) == _ONE_TYPE else _ALTERNATIVES
        case ScalarType(name=Scalar.JSON):
            return _ALTERNATIVES
        case _:
            return _ONE_TYPE


def _optional_schema(t: OptionalType) -> JsonSchema:
    """The schema of ``T?``: that of ``T``, with ``null`` let in in the way
    that fits its shape (:func:`_schema_shape`)."""
    inner = json_schema(t.inner)
    shape = _schema_shape(t.inner)
    if shape == _ONE_TYPE:
        # The one type becomes a list of that type and "null".  An
        # enumeration also lists null among its values.
        widened: dict[str, Any] = {**inner, "type": [inner["type"], "null"]}
        if isinstance(t.inner, EnumType):
            widened["enum"] = [*inner["enum"], None]
        return widened
    if shape == _ALTERNATIVES:
        # Null is one more alternative, and the annotations stay beside them.
        return {**inner, "anyOf": [*inner["anyOf"], {"type": "null"}]}
    # ``T`` is itself optional and its ``type`` is already a list.
    return {"anyOf": [inner, {"type": "null"}]}


def _digits_schema(precision: int, scale: int) -> JsonSchema:
    """``Decimal(p, s)``: a string only, its pattern the validity.  The three
    ``x-`` members are annotations."""
    return {
        "type": "string", "pattern": digits_pattern(precision, scale),
        "x-type": "Decimal", "x-precision": precision, "x-scale": scale,
    }


def _ref_schema(t: RefType) -> JsonSchema:
    """``Ref<K>``: a URI, as the scalar ``URI`` is
    (:data:`flint.model.patterns.URI_PATTERN`), of
    any scheme.  ``x-ref`` names ``K``; it is an annotation, and nothing
    checks the value against it."""
    return {"type": "string", "pattern": URI_PATTERN, "x-ref": t.of}


def message_schema(message: MessageDefinition, protocol: Protocol) -> JsonSchema:
    """The JSON Schema of the values a sender supplies for *message*: a
    value for each parameter the message adorns ``out`` and for no other
    name, each of its declared type.  That is the rule the engine applies
    to the ``out`` of a transaction, written as a schema.

    A key the message mints is among them: the sender makes its value.  The
    ``required`` is by name, as the ``required`` of a struct is, so the
    schema is a function of the protocol and the message alone, whatever
    order the protocol's parts were written in;
    ``tests/wire/vectors/message_schemas.json`` holds it for every
    implementation.
    """
    properties: dict[str, Any] = {}
    required: list[str] = []

    for mp in message.parameters:
        if mp.adornment != Adornment.OUT:
            continue
        properties[mp.name] = json_schema(protocol.parameter(mp.name).type)
        required.append(mp.name)
    required = sorted_names(required)

    return {
        "$schema": JSON_SCHEMA_DIALECT,
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }
