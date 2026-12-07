"""JSON Schema generation for declared parameter types and protocol messages.

:func:`json_schema` and :func:`message_schema` translate the value validation
rules in :mod:`charter.model.check` into JSON Schema for form generators,
constrained decoders, and other external consumers. Generated schemas stay
within a positive keyword subset supported by constrained decoders (``type``,
``properties``, ``required``, ``additionalProperties``, ``items``, ``enum``,
``anyOf``, ``pattern``, ``minimum``, ``maximum``), avoiding ``format``,
``contentEncoding``, conditionals, and lookaround. ``x-type`` and ``x-ref``
are non-functional annotations.

This module does not execute schemas, and the engine never reads them; the test
suite verifies schema-to-checker equivalence value-by-value using an external
JSON Schema validator. Regex patterns are shared directly from
:mod:`charter.model.patterns`.
"""

from __future__ import annotations

from typing import Any

from charter.model.models import (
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
from charter.model.names import sorted_names
from charter.model.patterns import PLAIN_DECIMAL_PATTERN, STRING_PATTERNS, URI_PATTERN, digits_pattern
from charter.model.protocol import Protocol
from charter.model.values import MAX_SAFE_INTEGER

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
"""JSON Schema dialect URI emitted in ``$schema`` for every message schema."""

JsonSchema = dict[str, Any]
"""JSON Schema document represented as a JSON-compatible mapping."""

X_TYPE_SCALARS = frozenset({
    Scalar.DECIMAL, Scalar.DATE, Scalar.DATETIME, Scalar.DURATION, Scalar.URI, Scalar.UUID, Scalar.BYTES, Scalar.INTEGER,
    Scalar.FLOAT, Scalar.JSON,
})
"""Scalars annotated with ``x-type`` in generated schemas.

Includes every scalar not uniquely identified by its JSON type alone, plus
``Integer`` and ``Float``; ``String`` and ``Boolean`` map directly to their
native JSON types.
"""


def json_schema(t: ParamType) -> JsonSchema:
    """Build the JSON Schema corresponding to a declared parameter type.

    Type mappings:
        - ``T?`` permits ``null`` via :func:`_optional_schema`.
        - Structs close over their declared fields (``additionalProperties: false``).
        - ``Integer`` is bounded to ±(2^53 − 1).
        - ``Decimal`` is encoded as a plain decimal string (never a JSON number)
          so normalization produces its canonical string representation.
        - String scalars use their regex from
          :data:`charter.model.patterns.STRING_PATTERNS`.
        - ``Ref<K>`` delegates to :func:`_ref_schema`.
        - ``x-type`` (:data:`X_TYPE_SCALARS`) and ``x-ref`` are non-binding
          annotations for UI/form tooling. No ``format`` or ``contentEncoding``
          keywords are emitted.

    Args:
        t: Declared parameter type to translate.

    Returns:
        A JSON Schema object matching the validation rules for ``t``.

    Raises:
        TypeError: If ``t`` is not a recognized :class:`ParamType`.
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
    """Build the schema for a scalar type, adding ``x-type`` for members of
    :data:`X_TYPE_SCALARS`."""
    schema: JsonSchema
    match t.name:
        case Scalar.JSON:
            # Any JSON value except top-level null; nested nulls are valid data.
            schema = {"anyOf": [{"type": kind} for kind in ("string", "number", "boolean", "object", "array")]}
        case Scalar.DECIMAL if t.precision is not None and t.scale is not None:
            schema = _digits_schema(t.precision, t.scale)
        case Scalar.DECIMAL:
            # String only: JSON numbers are IEEE-754 doubles and lose decimal
            # precision. Values are stored as normalized decimal strings.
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
            schema = {"type": "string"}     # Plain String scalar.
    if t.name in X_TYPE_SCALARS:
        schema["x-type"] = t.name.value
    return schema


_ONE_TYPE = "one type"
_ALTERNATIVES = "alternatives"
_WIDENED = "widened"


def _schema_shape(t: ParamType) -> str:
    """Classify the structural shape of ``json_schema(t)`` from ``t`` alone.

    Returns one of three sentinels:
        - ``_ONE_TYPE``: single string ``type`` keyword (default for most types).
        - ``_ALTERNATIVES``: ``anyOf`` without a top-level ``type`` (``JSON``,
          or ``T?`` where ``T`` is not ``_ONE_TYPE``).
        - ``_WIDENED``: list-valued ``type`` containing ``"null"`` (``T?``
          where ``T`` is ``_ONE_TYPE``).
    """
    match t:
        case OptionalType(inner=inner):
            return _WIDENED if _schema_shape(inner) == _ONE_TYPE else _ALTERNATIVES
        case ScalarType(name=Scalar.JSON):
            return _ALTERNATIVES
        case _:
            return _ONE_TYPE


def _optional_schema(t: OptionalType) -> JsonSchema:
    """Build the schema for ``T?``, admitting ``null`` according to the shape
    of ``T`` (:func:`_schema_shape`)."""
    inner = json_schema(t.inner)
    shape = _schema_shape(t.inner)
    if shape == _ONE_TYPE:
        # Widen the single string type to [type, "null"]; enums also include null.
        widened: dict[str, Any] = {**inner, "type": [inner["type"], "null"]}
        if isinstance(t.inner, EnumType):
            widened["enum"] = [*inner["enum"], None]
        return widened
    if shape == _ALTERNATIVES:
        # Append null as another anyOf branch while preserving sibling annotations.
        return {**inner, "anyOf": [*inner["anyOf"], {"type": "null"}]}
    # Inner type is already optional with a list-valued ``type``; wrap in anyOf.
    return {"anyOf": [inner, {"type": "null"}]}


def _digits_schema(precision: int, scale: int) -> JsonSchema:
    """Build the schema for ``Decimal(precision, scale)`` with pattern
    validation and ``x-type``/``x-precision``/``x-scale`` annotations."""
    return {
        "type": "string", "pattern": digits_pattern(precision, scale),
        "x-type": "Decimal", "x-precision": precision, "x-scale": scale,
    }


def _ref_schema(t: RefType) -> JsonSchema:
    """Build the schema for ``Ref<K>`` as an unconstrained-scheme URI
    (:data:`charter.model.patterns.URI_PATTERN`) with a non-binding ``x-ref``
    annotation naming ``K``."""
    return {"type": "string", "pattern": URI_PATTERN, "x-ref": t.of}


def message_schema(message: MessageDefinition, protocol: Protocol) -> JsonSchema:
    """Build the JSON Schema for the ``out`` payload of a protocol message.

    Describes an object containing exactly the parameters adorned ``out`` on
    ``message`` (including any key minted by the message), each constrained to
    its declared type in ``protocol``. This mirrors the engine's structural
    validation of transaction ``out`` payloads.

    ``required`` is sorted canonically by parameter name (matching struct
    schemas) so the output is a deterministic function of ``protocol`` and
    ``message`` regardless of declaration order. Cross-implementation test
    vectors live in ``tests/wire/vectors/message_schemas.json``.

    Args:
        message: Message definition whose ``out`` parameters are described.
        protocol: Protocol declaring the parameter types referenced by ``message``.

    Returns:
        A Draft 2020-12 JSON Schema object with ``$schema`` set to
        :data:`JSON_SCHEMA_DIALECT`.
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
