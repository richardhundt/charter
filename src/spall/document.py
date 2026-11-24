"""A protocol as a document: reading the canonical form back into the model.

A protocol is written in the charter syntax and compiled.  What a verifier
hashes and what an engine is handed is the compiled protocol as data: the
canonical form of :func:`spall.identity.canonical_form`, a JSON document that
holds the protocol's meaning and nothing of its text.  This module is the
inverse of that function.

* :func:`protocol_from_document` builds a :class:`~spall.models.Protocol`
  from the document as a value.  Every rule about a protocol is the model's,
  so a document that breaks one is refused by the model, with its words.
  The document's own shape is checked here: an unknown member, a missing one
  and an unknown form are each refused, naming it.
* :func:`load_protocol_document` reads the document from JSON text, and
  refuses a member written twice in one object, naming it.
* :func:`load_protocol_file` reads a ``.charter`` file through the compiler
  and any other file as a document.

The entries of the document need not be sorted: the hash is taken of the
canonical form of the protocol that was read, which sorts them.  A message's
parameters are read in the order ``in``, ``out``, ``nil``, each as listed.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError

from .charter import load_charter_file
from .identity import FORM
from .models import (
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    ParamType,
    Protocol,
    RoleDefinition,
    RoleTypeDefinition,
)

_PARAM_TYPE: TypeAdapter[ParamType] = TypeAdapter(ParamType)

_DOCUMENT = ({"form", "name", "roles", "parameters", "messages"}, {"kinds", "roleTypes"})
_ROLE = ({"name", "type"}, set())
_ROLE_TYPE = ({"name", "extends"}, set())
_PARAMETER = ({"name", "is", "key", "type"}, {"role", "private", "nilable"})
_MESSAGE = ({"name", "sender", "receiver", "in", "out", "nil"}, set())


def _members(value: Any, what: str, shape: tuple[set[str], set[str]]) -> Mapping[str, Any]:
    """*value* as an object with exactly the members of *shape* (required,
    optional), or a refusal naming *what* and the member."""
    required, optional = shape
    if not isinstance(value, Mapping):
        raise ValueError(f"{what}: an object is expected, not {type(value).__name__}")
    missing = sorted(required - value.keys())
    if missing:
        raise ValueError(f"{what}: the member '{missing[0]}' is missing")
    unknown = sorted(value.keys() - required - optional)
    if unknown:
        raise ValueError(f"{what}: the member '{unknown[0]}' is not one a protocol document has")
    return value


def _list(value: Any, what: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"{what}: a list is expected, not {type(value).__name__}")
    return value


def protocol_from_document(document: Any) -> Protocol:
    """The protocol that the canonical document *document* describes.

    Refused (``ValueError``; the model's ``ValidationError`` is one) when the
    document's shape is not the canonical form's or when the protocol it
    describes breaks a rule of the model.
    """
    doc = _members(document, "the document", _DOCUMENT)
    if doc["form"] != FORM:
        raise ValueError(f"the document: the form {doc['form']!r} is not {FORM!r}, the one this reads")

    roles = [
        RoleDefinition(name=r["name"], type=r["type"])
        for r in (_members(r, "a role", _ROLE) for r in _list(doc["roles"], "roles"))
    ]

    parameters: list[ParameterDefinition] = []
    for entry in _list(doc["parameters"], "parameters"):
        p = _members(entry, "a parameter", _PARAMETER)
        name = p["name"]
        try:
            datatype = _PARAM_TYPE.validate_python(p["type"])
        except ValidationError as err:
            raise ValueError(f"parameter '{name}': invalid datatype: {err}") from err
        parameters.append(ParameterDefinition(
            name=name,
            **{"is": p["is"]},
            key=p["key"],
            datatype=datatype,
            role=p.get("role"),
            private=p.get("private", False),
            nilable=p.get("nilable", False),
        ))

    messages: list[MessageDefinition] = []
    for entry in _list(doc["messages"], "messages"):
        m = _members(entry, "a message", _MESSAGE)
        messages.append(MessageDefinition(
            name=m["name"],
            sender=m["sender"],
            receiver=m["receiver"],
            parameters=[
                MessageParameter(name=n, **{"is": adornment})
                for adornment in ("in", "out", "nil")
                for n in _list(m[adornment], f"message '{m['name']}', '{adornment}'")
            ],
        ))

    return Protocol(
        name=doc["name"],
        roles=roles,
        parameters=parameters,
        messages=messages,
        kinds=list(_list(doc.get("kinds", []), "kinds")),
        role_types=[
            RoleTypeDefinition(name=t["name"], extends=t["extends"])
            for t in (_members(t, "a role type", _ROLE_TYPE) for t in _list(doc.get("roleTypes", []), "roleTypes"))
        ],
    )


def _no_member_twice(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for name, value in pairs:
        if name in seen:
            raise ValueError(f"the member '{name}' is written twice in one object")
        seen[name] = value
    return seen


def load_protocol_document(text: str) -> Protocol:
    """The protocol of a canonical document given as JSON *text*.  A member
    written twice in one object is refused, naming it."""
    return protocol_from_document(json.loads(text, object_pairs_hook=_no_member_twice))


def load_protocol_file(path: str | Path) -> Protocol:
    """The protocol of a ``.charter`` source file, or of a canonical document
    in any other file."""
    path = Path(path)
    if path.suffix == ".charter":
        return load_charter_file(path)
    return load_protocol_document(path.read_text())
