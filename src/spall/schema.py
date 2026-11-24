"""JSON Schema generation for BSPL enabled messages and protocol state, and
acceptance through it.

Validity is the message schema (spec 6.10, docs/refs.md section 10): a
message's out values are accepted when a compliant JSON Schema validator
accepts them against :func:`message_schema`, and on no other rule.  The
schema is written in a keyword subset a constrained decoder enforces as
well (``type``, ``properties``, ``required``, ``additionalProperties``,
``items``, ``enum``, ``anyOf``, ``pattern``, ``minimum``, ``maximum``),
positively, without ``format``, ``contentEncoding``, conditionals or
lookaround (record 0034): a decoder may read ``format`` in place of the
pattern, or refuse the schema for it.  ``x-type``, ``x-ref`` and
``x-entity`` are annotations, which nothing relies on.  The typed walk
(:func:`normalize_value`) only normalises what was accepted.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterator
from decimal import Decimal
from functools import lru_cache
from typing import Any

from jsonschema import Draft202012Validator, ValidationError, validators
from jsonschema.exceptions import relevance
from jsonschema.protocols import Validator

from .errors import InvalidValues
from .identity import (
    MAX_SAFE_INTEGER,
    PLAIN_DECIMAL_PATTERN,
    CanonicalFloat,
    normalize_datetime,
    normalize_decimal,
)
from .models import (
    Designation,
    EnumType,
    ListType,
    MessageDefinition,
    OptionalType,
    ParamType,
    Protocol,
    RecordType,
    RefType,
    ScalarType,
)
from .refs import HASH_PATTERN, HTTP_URI_PATTERN, tag_uri_pattern

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
"""The dialect every message schema names in ``$schema`` and is validated in."""

X_TYPE_SCALARS = frozenset(
    {"Decimal", "Date", "DateTime", "Duration", "URI", "UUID", "Bytes", "Integer", "Float", "JSON"}
)
"""The scalars whose schema carries ``x-type``: those the JSON type alone
does not name, and ``Integer`` and ``Float``.  ``String``, ``Text`` and
``Boolean`` are their JSON type."""


# -- The string scalars' values (record 0029) ---------------------------------
#
# Each pattern is all of its type's validity: a value is exactly a string the
# pattern accepts, and nothing is checked beside it.  They are written for
# every regular-expression dialect a validator or a constrained decoder
# speaks: character classes, groups, alternation and counted repetition; no
# lookaround, no backreference, no inline flag, no shorthand class (``\d`` is
# Unicode in some engines).  The Rust plane composes the same text
# (``flint_wire::schema``); ``tests/wire/vectors/scalars.json`` holds both
# planes to it.

_YEAR = "(000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})"
_INNER_YEAR = "(000[2-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-8][0-9]{3}|9[0-8][0-9]{2}|99[0-8][0-9]|999[0-8])"
"""The years 0002 to 9998, in which any offset keeps the instant in the
years 0001 to 9999 (record 0031)."""
_MONTH_DAY = "((0[1-9]|1[0-2])-(0[1-9]|1[0-9]|2[0-8])|(0[13-9]|1[0-2])-(29|30)|(0[13578]|1[02])-31)"
_LEAP_YEAR = "([0-9]{2}(0[48]|[2468][048]|[13579][26])|(0[48]|[2468][048]|[13579][26])00)"
_DATE = f"({_YEAR}-{_MONTH_DAY}|{_LEAP_YEAR}-02-29)"
"""A real calendar date of the years 0001 to 9999: February has its 29th in
a leap year, a year divisible by 4 and not by 100 unless by 400."""
_INNER_DATE = f"({_INNER_YEAR}-{_MONTH_DAY}|{_LEAP_YEAR}-02-29)"
"""A real calendar date of the years 0002 to 9998.  The years 0001 and 9999
are not leap years, so a date of theirs is ``(0001|9999)-`` and a month and
day."""
_TIME = r"([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](\.[0-9]{1,6}0*)?"
"""No leap second; fractional digits past the sixth only zeros, so a value
is never rounded."""
_OFFSET = "(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])"

_DUR_TIME = "T([0-9]+H([0-9]+M([0-9]+S)?)?|[0-9]+M([0-9]+S)?|[0-9]+S)"
_DUR_DATE = f"([0-9]+D|[0-9]+M([0-9]+D)?|[0-9]+Y([0-9]+M([0-9]+D)?)?)({_DUR_TIME})?"

_PCT = "%[0-9A-Fa-f]{2}"
_UNRESERVED_SUB = "A-Za-z0-9._~!$&'()*+,;="
"""RFC 3986's ``unreserved`` and ``sub-delims`` but ``-``, which each class
below puts last."""
_PCHAR = f"([{_UNRESERVED_SUB}:@-]|{_PCT})"
_SEGMENT_NZ = f"{_PCHAR}+"
_SEGMENTS = f"(/{_PCHAR}*)*"
_H16 = "[0-9A-Fa-f]{1,4}"
_DEC_OCTET = "(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])"
_IPV4 = rf"{_DEC_OCTET}\.{_DEC_OCTET}\.{_DEC_OCTET}\.{_DEC_OCTET}"
_LS32 = f"({_H16}:{_H16}|{_IPV4})"
_IPV6 = "(" + "|".join((
    f"({_H16}:){{6}}{_LS32}",
    f"::({_H16}:){{5}}{_LS32}",
    f"({_H16})?::({_H16}:){{4}}{_LS32}",
    f"(({_H16}:)?{_H16})?::({_H16}:){{3}}{_LS32}",
    f"(({_H16}:){{0,2}}{_H16})?::({_H16}:){{2}}{_LS32}",
    f"(({_H16}:){{0,3}}{_H16})?::{_H16}:{_LS32}",
    f"(({_H16}:){{0,4}}{_H16})?::{_LS32}",
    f"(({_H16}:){{0,5}}{_H16})?::{_H16}",
    f"(({_H16}:){{0,6}}{_H16})?::",
)) + ")"
_IP_LITERAL = rf"\[({_IPV6}|[Vv][0-9A-Fa-f]+\.[{_UNRESERVED_SUB}:-]+)\]"
_AUTHORITY = f"(([{_UNRESERVED_SUB}:-]|{_PCT})*@)?({_IP_LITERAL}|([{_UNRESERVED_SUB}-]|{_PCT})*)(:[0-9]*)?"
"""``[userinfo "@"] host [":" port]``.  A host is an IP literal or a
registered name; an IPv4 address is spelled as a registered name is, so it
needs no alternative of its own."""
_QUERY = f"([{_UNRESERVED_SUB}:@/?-]|{_PCT})*"

DATE_PATTERN = f"^{_DATE}$"
"""A ``Date``: ``YYYY-MM-DD``, a real calendar date, years 0001 to 9999."""

DATETIME_PATTERN = f"^({_INNER_DATE}T{_TIME}{_OFFSET}|(0001|9999)-{_MONTH_DAY}T{_TIME}(Z|[+-]00:00))$"
"""A ``DateTime``: an RFC 3339 ``date-time`` with ``T``, and ``Z`` or a
numeric offset; a value without one names no instant.  In the years 0001
and 9999 the offset is zero (record 0031), so every value's instant is in
the years 0001 to 9999 and it has a normalised form."""

DURATION_PATTERN = f"^P({_DUR_DATE}|{_DUR_TIME}|[0-9]+W)$"
"""A ``Duration``: RFC 3339 appendix A, ``P3D``, ``PT1H30M``, ``P2W``."""

URI_PATTERN = (
    f"^[A-Za-z][A-Za-z0-9+.-]*:(//{_AUTHORITY}{_SEGMENTS}|/({_SEGMENT_NZ}{_SEGMENTS})?|{_SEGMENT_NZ}{_SEGMENTS})?"
    rf"(\?{_QUERY})?(#{_QUERY})?$"
)
"""A ``URI``: RFC 3986's ``URI``, a scheme and its hierarchical part (an
authority and a path, an absolute, rootless or empty path), an optional
query and fragment; ASCII."""

UUID_PATTERN = "^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$"
"""A ``UUID``: ``8-4-4-4-12`` hexadecimal digits in either case."""

BYTES_PATTERN = "^([A-Za-z0-9_-]{4})*([A-Za-z0-9_-]{2}[AEIMQUYcgkosw048]|[A-Za-z0-9_-][AQgw])?$"
"""``Bytes``: base64url without padding (RFC 4648 section 5), in its one
spelling: the bits a last group leaves over are zero (section 3.5)."""

_STRING_PATTERNS: dict[str, str] = {
    "Date": DATE_PATTERN,
    "DateTime": DATETIME_PATTERN,
    "Duration": DURATION_PATTERN,
    "URI": URI_PATTERN,
    "UUID": UUID_PATTERN,
    "Bytes": BYTES_PATTERN,
}
"""The patterns of the six string scalars, each its type's whole validity.
The schema is ``"type": "string"``, the pattern and ``x-type``, and no
``format`` or ``contentEncoding`` (record 0034)."""


def json_schema(t: ParamType) -> dict[str, Any]:
    """JSON Schema for a declared parameter type.

    ``T?`` admits ``null`` (spec 6.3); records close over their fields; an
    ``Integer`` is bounded by ±(2^53 − 1); a ``Decimal`` is a number or a
    plain decimal string, which normalisation turns into its canonical
    string; a string scalar is its pattern (:data:`_STRING_PATTERNS`); a
    ``Ref<K>`` is :func:`_ref_schema`.  ``x-type`` (the charter type name,
    :data:`X_TYPE_SCALARS`, as ``x-ref`` names ``K``) is an annotation, for
    forms, which nothing relies on.  No schema has ``format`` or
    ``contentEncoding`` (record 0034).
    """
    if isinstance(t, ScalarType):
        schema: dict[str, Any]
        if t.name == "JSON":
            # Any JSON value but ``null`` (spec 6.1): a null inside one is data.
            schema = {"anyOf": [{"type": kind} for kind in ("string", "number", "boolean", "object", "array")]}
        elif t.name == "Decimal" and t.precision is not None and t.scale is not None:
            schema = _digits_schema(t.precision, t.scale)
        elif t.name == "Decimal":
            # Submitted as a number or a decimal string; stored as the
            # normalised string (spec 6.1), which the string branch admits.
            schema = {"anyOf": [{"type": "number"}, {"type": "string", "pattern": PLAIN_DECIMAL_PATTERN}]}
        elif t.name in _STRING_PATTERNS:
            schema = {"type": "string", "pattern": _STRING_PATTERNS[t.name]}
        elif t.name == "Float":
            schema = {"type": "number"}
        elif t.name == "Integer":
            schema = {"type": "integer", "minimum": -MAX_SAFE_INTEGER, "maximum": MAX_SAFE_INTEGER}
        elif t.name == "Boolean":
            schema = {"type": "boolean"}
        else:
            schema = {"type": "string"}
        if t.name in X_TYPE_SCALARS:
            schema["x-type"] = t.name
        return schema
    if isinstance(t, OptionalType):
        inner = json_schema(t.inner)
        # ``type`` is widened only where no ``anyOf`` sits beside it: a
        # reference's alternatives would admit null only vacuously, which a
        # decoder need not read as a validator does, so it is an alternative.
        if isinstance(inner.get("type"), str) and "anyOf" not in inner:
            widened: dict[str, Any] = {**inner, "type": [inner["type"], "null"]}
            if "enum" in inner:
                widened["enum"] = [*inner["enum"], None]
            return widened
        if "anyOf" in inner and "type" not in inner:
            # A bare alternative (a Decimal): null is one more, and the
            # annotations stay beside them.
            return {**inner, "anyOf": [*inner["anyOf"], {"type": "null"}]}
        return {"anyOf": [inner, {"type": "null"}]}
    if isinstance(t, ListType):
        return {"type": "array", "items": json_schema(t.item)}
    if isinstance(t, RefType):
        return _ref_schema(t)
    if isinstance(t, EnumType):
        return {"type": "string", "enum": list(t.values)}
    return {
        "type": "object",
        "properties": {f.name: json_schema(f.type) for f in t.fields},
        "required": [f.name for f in t.fields],
        "additionalProperties": False,
    }


def digits_pattern(precision: int, scale: int) -> str:
    """The pattern of ``Decimal(precision, scale)`` (record 0030): an
    optional ``-``, at most ``precision - scale`` digits before the point and
    at most ``scale`` after it; ``0`` before the point when the two are equal,
    and no point at all when the scale is 0."""
    if scale == 0:
        return f"^-?[0-9]{{1,{precision}}}$"
    whole = "0" if scale == precision else f"[0-9]{{1,{precision - scale}}}"
    return rf"^-?{whole}(\.[0-9]{{1,{scale}}})?$"


def _digits_schema(precision: int, scale: int) -> dict[str, Any]:
    """``Decimal(p, s)``: a string only, its pattern the validity; the three
    ``x-`` members are annotations (``x-type`` is added by
    :func:`json_schema`, before the digits)."""
    return {
        "type": "string", "pattern": digits_pattern(precision, scale),
        "x-type": "Decimal", "x-precision": precision, "x-scale": scale,
    }


def _ref_schema(t: RefType) -> dict[str, Any]:
    """``Ref<K>`` lowered (spec 6.10, docs/refs.md section 10): an object of
    ``uri`` and ``hash`` only, in one of two positive shapes.

    * a ``tag:`` URI whose path begins with ``K``'s segment
      (:attr:`RefType.uri_kind`: ``blob/`` for ``Blob``, ``entity/`` for
      ``Entity`` and every declared kind), with ``hash`` required;
    * an ``https:`` or ``http:`` URI, which carries no kind, with ``hash``
      optional.

    The outer ``properties`` name both members so that
    ``additionalProperties`` (which reads only its sibling ``properties``)
    closes the object; each branch restates them with its own ``uri``
    pattern so a decoder can take a branch on its own.  ``x-ref`` names
    ``K`` for forms; a declared kind also carries ``x-entity``.
    """
    hash_schema = {"type": "string", "pattern": HASH_PATTERN}
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {"uri": {"type": "string"}, "hash": dict(hash_schema)},
        "additionalProperties": False,
        "anyOf": [
            {
                "properties": {
                    "uri": {"type": "string", "pattern": tag_uri_pattern(t.uri_kind)},
                    "hash": dict(hash_schema),
                },
                "required": ["uri", "hash"],
            },
            {
                "properties": {
                    "uri": {"type": "string", "pattern": HTTP_URI_PATTERN},
                    "hash": dict(hash_schema),
                },
                "required": ["uri"],
            },
        ],
        "x-ref": t.of,
    }
    if not t.is_builtin:
        schema["x-entity"] = t.of
    return schema


# -- The validator -------------------------------------------------------------


@lru_cache(maxsize=None)
def _ecma_regex(pattern: str) -> re.Pattern[str]:
    """*pattern* compiled to match as ECMA-262 does, the dialect JSON Schema
    names: a final ``$`` matches only at the end of the input, where Python's
    also matches before a final newline.  The message schemas use no other
    construct whose meaning differs between the two."""
    if pattern.endswith("$") and not pattern.endswith("\\$"):
        pattern = pattern[:-1] + r"\Z"
    return re.compile(pattern)


def _pattern(validator: Validator, pattern: str, instance: Any, schema: dict[str, Any]) -> Iterator[ValidationError]:
    if validator.is_type(instance, "string") and _ecma_regex(pattern).search(instance) is None:
        yield ValidationError(f"{instance!r} does not match {pattern!r}")


SchemaValidator: type[Validator] = validators.extend(Draft202012Validator, {"pattern": _pattern})
"""Draft 2020-12 with ``pattern`` read as ECMA-262 anchors it.  The message
schemas carry no ``format`` (record 0034), and none is asserted."""


@lru_cache(maxsize=1024)
def _validator_for(schema_text: str) -> Validator:
    return SchemaValidator(json.loads(schema_text))


def schema_validator(schema: dict[str, Any]) -> Validator:
    """The validator for *schema*, built once per distinct document.

    A message schema is a deterministic function of the protocol version
    and the message, so keying on the document is keying on both.
    """
    return _validator_for(json.dumps(schema, sort_keys=True))


def type_validator(t: ParamType) -> Validator:
    """The validator for one declared type's schema (:func:`json_schema`)."""
    return schema_validator(json_schema(t))


# -- Normalisation -------------------------------------------------------------


def normalize_value(value: Any, t: ParamType) -> Any:
    """*value*, which the validator accepted for *t*, in the form it is
    stored and hashed in: every ``Decimal`` position as its normalised string
    (spec 6.1), every ``DateTime`` as its timestamp in UTC and every ``UUID``
    in lower case (record 0029), every ``Float`` position marked
    :class:`CanonicalFloat` so canonical JSON may write it, an integral
    float in an ``Integer`` position as the integer it is.  Anything else is
    returned as it is.

    A non-finite number (which is not JSON) is left for canonical JSON to
    refuse.  Every value the validator accepts has a normalised form
    (record 0031), so normalising one never fails.
    """
    if value is None:
        return None
    if isinstance(t, OptionalType):
        return normalize_value(value, t.inner)
    if isinstance(t, ScalarType):
        if t.name == "Decimal":
            if isinstance(value, (float, Decimal)) and not math.isfinite(value):
                return value
            return normalize_decimal(value)
        if t.name == "DateTime":
            return normalize_datetime(value)
        if t.name == "UUID":
            return value.lower()
        if t.name == "Float":
            return value if isinstance(value, CanonicalFloat) else CanonicalFloat(value)
        if t.name == "Integer" and isinstance(value, float):
            return int(value)
        return value
    if isinstance(t, ListType):
        return [normalize_value(v, t.item) for v in value]
    if isinstance(t, RecordType):
        types = {f.name: f.type for f in t.fields}
        return {k: normalize_value(v, types[k]) for k, v in value.items()}
    return value


def normalize_values(protocol: Protocol, values: dict[str, Any]) -> dict[str, Any]:
    """*values*, keyed by parameter name, with each value of a parameter of
    *protocol* that its type's schema accepts normalised
    (:func:`normalize_value`).

    This is the pre-pass a producer applies before hashing a record that
    carries bindings, whether they arrive from a client, from storage or
    from a peer: a value read back from JSON has lost its ``Float`` mark and
    may carry a ``Decimal`` as a number.  A name the protocol does not
    declare, or a value its type's schema refuses, is left as it is for the
    caller's validation (or canonical JSON) to refuse.
    """
    defs = protocol.param_defs
    result: dict[str, Any] = {}
    for name, value in values.items():
        defn = defs.get(name)
        if defn is not None and type_validator(defn.datatype).is_valid(value):
            result[name] = normalize_value(value, defn.datatype)
        else:
            result[name] = value
    return result


def message_schema(message: MessageDefinition, protocol: Protocol) -> dict[str, Any]:
    """The JSON Schema of the out-params a sender must provide: the
    acceptance rule for the message (:func:`validate_out_values`).

    Out-params that are keys are included (sender generates the key value).
    The document is a deterministic function of the protocol version and
    the message; ``tests/wire/vectors/message_schemas.json`` holds it for
    every implementation.
    """
    param_defs = protocol.param_defs
    properties: dict[str, Any] = {}
    required: list[str] = []

    for mp in message.parameters:
        if mp.is_ != Designation.OUT:
            continue
        properties[mp.name] = json_schema(param_defs[mp.name].datatype)
        required.append(mp.name)

    return {
        "$schema": JSON_SCHEMA_DIALECT,
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def validate_out_values(
    message: MessageDefinition,
    protocol: Protocol,
    values: dict[str, Any],
) -> dict[str, Any]:
    """Accept *values* for *message*'s out-params, or refuse them.

    The message schema (:func:`message_schema`) through a compliant
    validator is the whole rule: a missing, extra or ill-typed value is
    refused with :class:`~spall.errors.InvalidValues` naming the validator's path and
    reason.  Returns the accepted values normalised (:func:`normalize_value`):
    a ``Decimal`` as its normalised string, a ``DateTime`` in UTC, a
    ``UUID`` in lower case, a ``Float`` marked for canonical JSON.
    """
    errors = list(schema_validator(message_schema(message, protocol)).iter_errors(values))
    if errors:
        # The most relevant error, not descended into: a failed ``anyOf``
        # is reported with the reason of each alternative.
        raise InvalidValues(_refusal(message, protocol, max(errors, key=relevance)))
    return {name: normalize_value(value, protocol.param_defs[name].datatype) for name, value in values.items()}


def _refusal(message: MessageDefinition, protocol: Protocol, error: ValidationError) -> str:
    """The text of a refusal: the parameter and its charter type when the
    error lies inside one, the validator's JSON path and message, and for a
    failed ``anyOf`` the reason each alternative gave."""
    reason = f"{error.json_path}: {error.message}"
    if error.validator == "anyOf" and error.context:
        alternatives = sorted({f"{e.json_path}: {e.message}" for e in error.context})
        reason += " (" + "; ".join(alternatives) + ")"
    path = list(error.absolute_path)
    if path and isinstance(path[0], str) and path[0] in protocol.param_defs:
        declared = describe_type(protocol.param_defs[path[0]].datatype)
        return f"Parameter '{path[0]}': expected type '{declared}'; {reason}"
    return f"Message '{message.name}': {reason}"


def describe_type(t: ParamType) -> str:
    """The charter spelling of a declared type, for messages."""
    if isinstance(t, ScalarType):
        return t.name if t.precision is None else f"{t.name}({t.precision}, {t.scale})"
    if isinstance(t, OptionalType):
        return f"{_grouped(t.inner)}?"
    if isinstance(t, ListType):
        return f"{_grouped(t.item)}[]"
    if isinstance(t, RefType):
        return f"Ref<{t.of}>"
    if isinstance(t, EnumType):
        return " | ".join(json.dumps(v) for v in t.values)
    inner = " ".join(f"{f.name}: {describe_type(f.type)};" for f in t.fields)
    return f"{{ {inner} }}"


def _grouped(t: ParamType) -> str:
    """A type spelled so a suffix applies to all of it: an enumeration is
    parenthesised, ``("a" | "b")?``; anything else binds tighter already."""
    text = describe_type(t)
    return f"({text})" if isinstance(t, EnumType) else text
