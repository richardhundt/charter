"""A protocol as a document: a head and a body.

A protocol is written in the charter syntax and compiled.  What travels is
the compiled protocol as data, a JSON document of two members::

    {"head": {"hash": "sha256:...", "roleTypes": {...}, "instructions": {...}, "annotations": {...},
              "verdicts": [...]},
     "body": {"form": "flint.protocol/1", "name": ..., "roles": [...], ...}}

* The **body** is the canonical form of :func:`flint.model.identity.canonical_form`:
  the protocol's meaning and nothing of its text.  The protocol's hash is the
  hash of the body alone, and the rules, the verifier and the engine read
  only the body.
* The **head** holds what travels with the protocol and is not part of its
  identity: ``hash``, the hash of the body; ``roleTypes``, the body of each
  role type's declaration, by the type's name; ``instructions``, each
  message's instruction, by the message's name; ``annotations``, the
  annotations a charter declares and a parameter carries, by the parameter's
  name and then the annotation's, each with its JSON argument or ``null`` for
  none; ``verdicts``, what verifiers have said of the protocol
  (:mod:`flint.verifier.verdict`).  Changing the head does not change the hash.

The functions:

* :func:`protocol_document` writes the document of a protocol.
* :func:`protocol_from_document` reads one.  A head whose hash is not the
  hash of the body is refused, and so is a head that names a role type, a
  message or a parameter the body does not have, or holds a verdict about
  another protocol.
  :func:`read_document` gives the verdicts as well.
* :func:`load` is the reference loader: it reads a document and refuses it
  unless a verdict in its head shows the protocol safe.
* :func:`protocol_from_body` reads a body alone: what a verifier or an
  engine needs.  Every rule about a protocol is the model's, so a body that
  breaks one is refused by the model, with its words.  The shape is checked
  here: an unknown member, a missing one and an unknown form are each
  refused, naming it.
* :func:`load_protocol_document` reads the document from JSON text, and
  refuses a member written twice in one object, naming it.

This module reads documents only.  It imports nothing of the language: a
function that reads either a charter or a document is the language's
(:func:`flint.ail.load_protocol_file`).

The entries of the body need not be sorted: the hash is taken of the
canonical form of the protocol that was read, which sorts them.  A message's
parameters are read in the order ``in``, ``out``, ``nil``, each as listed.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from flint.model.identity import FORM, canonical_form, content_hash
from flint.model.values import parse_json_text
from flint.verifier.verdict import shows_safe, verdict_problem
from flint.model.models import (
    Designation,
    EnumType,
    ListType,
    MessageDefinition,
    MessageParameter,
    OptionalType,
    ParameterDefinition,
    ParamType,
    Protocol,
    RecordField,
    RecordType,
    RefType,
    RoleDefinition,
    RoleTypeDefinition,
    ScalarType,
)

_TYPES: dict[str, tuple[set[str], set[str]]] = {
    "scalar": ({"kind", "name"}, {"precision", "scale"}),
    "optional": ({"kind", "inner"}, set()),
    "list": ({"kind", "item"}, set()),
    "record": ({"kind", "fields"}, set()),
    "ref": ({"kind", "of"}, set()),
    "enum": ({"kind", "values"}, set()),
}
"""The members of a type in the body, by its kind: required, optional."""
_FIELD = ({"name", "type"}, set())

_DOCUMENT = ({"head", "body"}, set())
_HEAD = ({"hash"}, {"roleTypes", "instructions", "annotations", "verdicts"})
_BODY = ({"form", "name", "roles", "parameters", "messages"}, {"kinds", "roleTypes"})
_ROLE = ({"name", "type"}, set())
_ROLE_TYPE = ({"name", "extends"}, set())
_PARAMETER = ({"name", "is", "key", "type"}, {"role", "private", "nilable", "personal"})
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
    # A member that may be left out is left out, never written as null: one
    # protocol has one body, so that it has one hash.
    absent = sorted(name for name in optional if name in value and value[name] is None)
    if absent:
        raise ValueError(f"{what}: the member '{absent[0]}' is null; a member with no value is left out")
    return value


def _name(value: Any, what: str) -> str:
    """*value* as a name, which is a string, or a refusal naming *what*."""
    if not isinstance(value, str):
        raise ValueError(f"{what}: a name is expected, not {value!r}")
    return value


def _list(value: Any, what: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"{what}: a list is expected, not {type(value).__name__}")
    return value


def _type(value: Any) -> ParamType:
    """The parameter type that *value* describes, as the canonical form
    writes one.  Every member has the JSON type the form gives it; nothing is
    converted."""
    if not isinstance(value, Mapping):
        raise ValueError(f"a type: an object is expected, not {type(value).__name__}")
    kind = value.get("kind")
    if not isinstance(kind, str) or kind not in _TYPES:
        raise ValueError(f"a type: the kind {kind!r} is not one a type has")
    t = _members(value, f"a type of kind '{kind}'", _TYPES[kind])
    if kind == "scalar":
        return ScalarType(name=t["name"], precision=t.get("precision"), scale=t.get("scale"))
    if kind == "optional":
        return OptionalType(inner=_type(t["inner"]))
    if kind == "list":
        return ListType(item=_type(t["item"]))
    if kind == "ref":
        return RefType(of=t["of"])
    if kind == "enum":
        return EnumType(values=_list(t["values"], "an enumeration's values"))
    return RecordType(fields=[
        RecordField(name=f["name"], type=_type(f["type"]))
        for f in (_members(f, "a record field", _FIELD) for f in _list(t["fields"], "a record's fields"))
    ])


def _adornment(value: Any, where: str) -> Designation:
    if not isinstance(value, str) or value not in ("in", "out", "nil"):
        raise ValueError(f"{where}: 'is' is {value!r}, not in, out or nil")
    return Designation(value)


def protocol_from_body(body: Any) -> Protocol:
    """The protocol that the canonical form *body* describes.

    Refused (``ValueError``) when the shape is not the canonical form's, when
    a member has not the JSON type the form gives it (nothing is converted:
    ``1`` is not ``true``), or when the protocol it describes breaks a rule
    of the model.  The protocol read has no instructions, no role type has a
    body and no parameter a passed-through annotation: those travel in the
    head.
    """
    return _read(body, {}, {}, {})


def _read(
    body: Any, bodies: Mapping[str, Any], instructions: Mapping[str, str], annotations: Mapping[str, Mapping[str, Any]],
) -> Protocol:
    """The protocol of *body*, each role type with its entry of *bodies*,
    each message with its entry of *instructions* and each parameter with
    its entry of *annotations*."""
    doc = _members(body, "the body", _BODY)
    if doc["form"] != FORM:
        raise ValueError(f"the body: the form {doc['form']!r} is not {FORM!r}, the one this reads")

    roles = [
        RoleDefinition(name=r["name"], type=r["type"])
        for r in (_members(r, "a role", _ROLE) for r in _list(doc["roles"], "roles"))
    ]

    parameters: list[ParameterDefinition] = []
    for entry in _list(doc["parameters"], "parameters"):
        p = _members(entry, "a parameter", _PARAMETER)
        name = _name(p["name"], "a parameter")
        try:
            datatype = _type(p["type"])
        except ValueError as err:
            raise ValueError(f"parameter '{name}': invalid datatype: {err}") from err
        role = None
        if "role" in p:
            role = p["role"]
            if not isinstance(role, str):
                raise ValueError(f"parameter '{name}', role: the name of a role is expected, not {role!r}")
        parameters.append(ParameterDefinition(
            name=name,
            is_=_adornment(p["is"], f"parameter '{name}'"),
            key=p["key"],
            datatype=datatype,
            role=role,
            private=p.get("private", False),
            nilable=p.get("nilable", False),
            personal=p.get("personal", False),
            annotations=dict(annotations.get(name, {})),
        ))

    messages: list[MessageDefinition] = []
    for entry in _list(doc["messages"], "messages"):
        m = _members(entry, "a message", _MESSAGE)
        message_name = _name(m["name"], "a message")
        carried: list[MessageParameter] = []
        for adornment in ("in", "out", "nil"):
            for n in _list(m[adornment], f"message '{message_name}', '{adornment}'"):
                carried.append(MessageParameter(name=n, is_=Designation(adornment)))
        messages.append(MessageDefinition(
            name=message_name,
            sender=m["sender"],
            receiver=m["receiver"],
            instruction=instructions.get(message_name, ""),
            parameters=carried,
        ))

    role_types: list[RoleTypeDefinition] = []
    for entry in _list(doc.get("roleTypes", []), "roleTypes"):
        t = _members(entry, "a role type", _ROLE_TYPE)
        type_name = _name(t["name"], "a role type")
        role_types.append(RoleTypeDefinition(name=type_name, extends=t["extends"], metadata=bodies.get(type_name, {})))

    return Protocol(
        name=doc["name"],
        roles=roles,
        parameters=parameters,
        messages=messages,
        kinds=list(_list(doc.get("kinds", []), "kinds")),
        role_types=role_types,
    )


def protocol_document(protocol: Protocol, verdicts: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """The document of *protocol*: its canonical form as the body, and a head
    with the hash of that body, the body of each role type that has one, the
    instruction of each message that has one, the passed-through annotations
    of each parameter that carries any, and *verdicts* when there are any.
    A verdict that is not about this protocol, or whose form is wrong, is
    refused."""
    head: dict[str, Any] = {"hash": content_hash(protocol)}
    bodies = {t.name: dict(t.metadata) for t in protocol.role_types if t.metadata}
    if bodies:
        head["roleTypes"] = bodies
    instructions = {m.name: m.instruction for m in protocol.messages if m.instruction}
    if instructions:
        head["instructions"] = instructions
    annotations = {p.name: dict(p.annotations) for p in protocol.parameters if p.annotations}
    if annotations:
        head["annotations"] = annotations
    if verdicts:
        head["verdicts"] = _verdicts(list(verdicts), head["hash"])
    return {"head": head, "body": canonical_form(protocol)}


def _verdicts(records: Any, protocol_hash: str) -> list[dict[str, Any]]:
    """*records*, the verdicts of a head whose protocol's hash is
    *protocol_hash*, each checked for its form and for being about that
    protocol."""
    found = []
    for record in _list(records, "the head, 'verdicts'"):
        problem = verdict_problem(record)
        if problem is not None:
            raise ValueError(f"the head: {problem}")
        if record["protocol"] != protocol_hash:
            raise ValueError(f"the head: a verdict is about {record['protocol']!r}, not this protocol, {protocol_hash!r}")
        found.append(dict(record))
    return found


def _object(value: Any, what: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{what}: an object is expected, not {type(value).__name__}")
    return value


def protocol_from_document(document: Any) -> Protocol:
    """The protocol that the document *document* describes, with what its
    head carries (:func:`read_document`, without the verdicts)."""
    return read_document(document)[0]


def load(document: Any) -> Protocol:
    """The reference loader: the protocol of *document*, refused
    (``ValueError``) unless a verdict in its head shows it safe.  Whether the
    protocol completes is not looked at.  A verdict is unsigned: that it is
    genuine is the caller's claim, and the engine does not ask."""
    protocol, verdicts = read_document(document)
    protocol_hash = content_hash(protocol)
    if not any(shows_safe(record, protocol_hash) for record in verdicts):
        said = f"{len(verdicts)} verdict(s), none showing it safe" if verdicts else "no verdict"
        raise ValueError(f"protocol '{protocol.name}' ({protocol_hash}) is not shown safe: its document holds {said}")
    return protocol


def read_document(document: Any) -> tuple[Protocol, list[dict[str, Any]]]:
    """The protocol that the document *document* describes, with what its
    head carries, and the verdicts in its head.

    Refused (``ValueError``) when the document is not a head and a body, when
    the body is refused (:func:`protocol_from_body`), when the head's hash is
    not the hash of the body, when the head names a role type the body does
    not declare, or a message or a parameter it does not have, when an
    annotation in the head is not one (a built-in name, or an argument that
    is not JSON), and when a verdict's form is wrong or it is about another
    protocol.
    """
    doc = _members(document, "the document", _DOCUMENT)
    head = _members(doc["head"], "the head", _HEAD)
    bodies = _object(head.get("roleTypes", {}), "the head, 'roleTypes'")
    instructions = _object(head.get("instructions", {}), "the head, 'instructions'")
    for name, text in instructions.items():
        if not isinstance(text, str):
            raise ValueError(f"the head: the instruction of '{name}' is not a string")
    for name, entries in bodies.items():
        _object(entries, f"the head, the role type '{name}'")
    annotations = _object(head.get("annotations", {}), "the head, 'annotations'")
    for name, carried in annotations.items():
        _object(carried, f"the head, the annotations of '{name}'")

    protocol = _read(doc["body"], bodies, instructions, annotations)

    declared = {t.name for t in protocol.role_types}
    unknown = sorted(bodies.keys() - declared)
    if unknown:
        raise ValueError(f"the head: the role type '{unknown[0]}' is not one the body declares")
    unknown = sorted(instructions.keys() - {m.name for m in protocol.messages})
    if unknown:
        raise ValueError(f"the head: the message '{unknown[0]}' is not one the body has")
    unknown = sorted(annotations.keys() - {p.name for p in protocol.parameters})
    if unknown:
        raise ValueError(f"the head: the parameter '{unknown[0]}' is not one the body has")
    empty = sorted(name for name, carried in annotations.items() if not carried)
    if empty:
        raise ValueError(f"the head: '{empty[0]}' is listed under 'annotations' and carries none")
    if head["hash"] != content_hash(protocol):
        raise ValueError(
            f"the head: the hash {head['hash']!r} is not the hash of the body, {content_hash(protocol)!r}"
        )
    return protocol, _verdicts(head.get("verdicts", []), head["hash"])


def load_protocol_document(text: str) -> Protocol:
    """The protocol of a document, a head and a body, given as JSON *text*.
    A member written twice in one object is refused, naming it.  No verdict
    is asked for: :func:`load_text` is the loader."""
    return protocol_from_document(parse_json_text(text))


def load_text(text: str) -> Protocol:
    """The reference loader, from the JSON *text* of a protocol document:
    what :func:`load` does, after refusing what
    :func:`flint.model.values.parse_json_text` refuses.  This is the one function that does everything the
    specification asks of a loader (``CONF-4``)."""
    return load(parse_json_text(text))

