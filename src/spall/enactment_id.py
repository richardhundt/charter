"""What names an enactment: its id, written over the protocol's entry keys
(R-4.7-3, records 0033 and 0041), and read back.  Rust:
``flint_wire::enactment_id``."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .errors import MissingKey
from .history import entry_keys
from .identity import canonical_json, marked
from .models import EnumType, ParamType, Protocol, ScalarType


def entry_key_types(protocol: Protocol) -> dict[str, ParamType]:
    """The entry keys (:func:`spall.history.entry_keys`: the
    ``@external`` keys and the keys minted by a message that takes no key,
    R-4.7-3), each with its declared type: what :func:`enactment_id_for`
    writes an id over."""
    return {k: protocol.param_defs[k].datatype for k in entry_keys(protocol)}


_ESCAPES = {"%": "%25", ":": "%3A", "=": "%3D"}
_UNESCAPE = re.compile("%(25|3A|3D)")


def _escape(text: str) -> str:
    """*text* with exactly ``%``, ``:`` and ``=`` percent-escaped (``%25``,
    ``%3A``, ``%3D``), so a key or value cannot spell a separator."""
    return "".join(_ESCAPES.get(c, c) for c in text)


def _unescape(text: str) -> str:
    return _UNESCAPE.sub(lambda m: chr(int(m.group(1), 16)), text)


def enactment_id_for(protocol_name: str, entry: Mapping[str, ParamType], key_values: Mapping[str, Any]) -> str:
    """Deterministic enactment ID from protocol name + entry key values.

    The id is ``<Protocol>:<k>=<v>[:<k>=<v>…]`` over the *entry* keys
    (each with its declared type, :func:`entry_key_types`), ordered by key
    name (by code point), each key and value with exactly ``%``, ``:`` and
    ``=`` percent-escaped, so distinct key frames never share an id
    (:func:`parse_enactment_id` inverts it).  A value is written by its
    key's declared type (:func:`_key_text`, record 0033) and given
    normalised (:func:`spall.schema.normalize_values`).  Every entry
    key must be in *key_values*; one that is absent is refused with
    :class:`~spall.errors.MissingKey`, never skipped.

    >>> text = ScalarType(name="String")
    >>> enactment_id_for("Purchase", {"ID": text}, {"ID": "order-123"})
    'Purchase:ID=order-123'
    >>> enactment_id_for("P", {"A": text, "B": text}, {"A": "1:B=2", "B": "3"})
    'P:A=1%3AB%3D2:B=3'
    >>> enactment_id_for("Flag", {"on": ScalarType(name="Boolean")}, {"on": True})
    'Flag:on=true'
    """
    missing = sorted(k for k in entry if k not in key_values)
    if missing:
        raise MissingKey(protocol_name, missing, sorted(key_values))
    parts = [f"{_escape(k)}={_escape(_key_text(key_values[k], entry[k]))}" for k in sorted(entry)]
    return f"{protocol_name}:{':'.join(parts)}"


_WRITTEN_AS_TEXT = frozenset({"String", "Text", "Date", "DateTime", "Duration", "URI", "UUID", "Bytes", "Decimal"})
"""The scalars every value of which is a string once normalised; with an
enumeration, the types whose key value an id writes as its text."""


def _key_text(value: Any, t: ParamType) -> str:
    """A key value as an id writes it, by its declared type *t* (appendix
    C.9, record 0033): a type whose every value is a string (a scalar of
    :data:`_WRITTEN_AS_TEXT` or an enumeration) as the value's text, every
    other type as the value's canonical JSON (C.4).  So a
    ``Boolean`` is ``true``, a ``Float`` ``2.0`` is ``2``, a record is
    ``{"room":"A","seat":4}`` and a ``JSON`` string ``"2"`` keeps its
    quotes.  A value that is no string under a string type is refused with
    ``TypeError``.  Rust: ``key_text``."""
    if isinstance(t, EnumType) or (isinstance(t, ScalarType) and t.name in _WRITTEN_AS_TEXT):
        if not isinstance(value, str):
            raise TypeError(f"a key value of a string type is a string; {value!r} is not")
        return value
    return canonical_json(marked(value)).decode()


def parse_enactment_id(enactment_id: str) -> tuple[str, dict[str, str]]:
    """The protocol name and the key frame an id from
    :func:`enactment_id_for` was made from, each value as its text: a
    ``Float`` key ``2.5`` reads back as ``"2.5"``, a ``Boolean`` as
    ``"true"``.  The types are the protocol's, not the id's.

    >>> parse_enactment_id("P:A=1%3AB%3D2:B=3")
    ('P', {'A': '1:B=2', 'B': '3'})
    """
    protocol_name, sep, rest = enactment_id.partition(":")
    if not sep:
        raise ValueError(f"{enactment_id!r} is not an enactment id: no ':' after the protocol name")
    keys: dict[str, str] = {}
    for part in rest.split(":") if rest else []:
        key, eq, value = part.partition("=")
        if not eq or "=" in value:
            raise ValueError(f"{enactment_id!r} is not an enactment id: {part!r} is not one k=v")
        keys[_unescape(key)] = _unescape(value)
    return protocol_name, keys
