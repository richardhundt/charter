"""A protocol as a document: a head and a body.

A protocol travels as data, a JSON document of two members::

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
  passed-through annotations a parameter carries, by the parameter's name
  and then the annotation's, each with its JSON argument or ``null`` for
  none; ``verdicts``, what verifiers have said of the protocol, each in
  the form of :mod:`flint.document.verdict`.  Changing the head does not
  change the hash.

The functions:

* :func:`protocol_document` writes the document of a protocol.
* :func:`read_document` reads one, and gives the protocol and the verdicts
  of the head.  A head whose hash is not the hash of the body is refused,
  and so is a head that names a role type, a message or a parameter the
  body does not have, or holds a verdict about another protocol.
  :func:`protocol_from_document` gives the protocol alone.
* :func:`load` is the reference loader: it reads a document and refuses it
  unless a verdict in its head shows the protocol safe.  :func:`load_text`
  is the loader from the JSON text of a document.
* :func:`check` is the loader's answer as data: accepted, or refused with
  the rules of the specification that the document breaks.  A vector for
  a loader holds this answer.  :func:`check_text` is the same from JSON
  text.
* :func:`protocol_from_body` reads a body alone: what a verifier or an
  engine needs.  Every rule about a protocol is the model's, so a body that
  breaks one is refused by the model, which names the rule.  The shape is checked
  here: an unknown member, a missing one and an unknown form are each
  refused, naming it.
* :func:`read_text` reads the document from JSON text, and refuses a
  member written twice in one object, naming it.  It asks for no verdict.

A function named ``load`` asks for a safe verdict; a function named
``read`` does not.

This module reads documents only.  It imports nothing of the language and
nothing of the verifier: a loader can be read, and ported, without either.

**One protocol has one body.**  A body is accepted only when it is exactly
the canonical form of the protocol it describes, as a JSON value: each list
in the order of names (the values of an enumeration in their own order), and
a member that is false or empty left out.  A body that describes a protocol
in any other way is refused, with the first place where it differs.  So two
documents of one protocol have equal bodies, and the hash in the head is the
hash of the body as it is written.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from flint.model.identity import FORM, canonical_form, sorted_names
from flint.model.values import kind_of, parse_json_text, same_value
from flint.document.verdict import shows_safe, verdict_problem
from flint.model.models import (
    FORM_RULE,
    Designation,
    EnumType,
    ListType,
    MessageDefinition,
    MessageParameter,
    OptionalType,
    ParameterDefinition,
    ParamType,
    Protocol,
    StructField,
    StructType,
    RefType,
    RoleDefinition,
    RoleTypeDefinition,
    RuleBroken,
    ScalarType,
)

_TYPES: dict[str, tuple[set[str], set[str]]] = {
    "scalar": ({"type", "name"}, {"precision", "scale"}),
    "optional": ({"type", "inner"}, set()),
    "list": ({"type", "item"}, set()),
    "struct": ({"type", "fields"}, set()),
    "ref": ({"type", "of"}, set()),
    "enum": ({"type", "values"}, set()),
}
"""The members of a type in the body, by its ``type``: required, optional."""
_FIELD = ({"name", "type"}, set())

_DOCUMENT = ({"head", "body"}, set())
_HEAD = ({"hash"}, {"roleTypes", "instructions", "annotations", "verdicts"})
_BODY = ({"form", "name", "roles", "parameters", "messages"}, {"kinds", "roleTypes"})
_ROLE = ({"name", "type"}, set())
_ROLE_TYPE = ({"name", "extends"}, set())
_PARAMETER = ({"name", "is", "key", "type"}, {"role", "private", "nilable", "personal"})
_MESSAGE = ({"name", "sender", "receiver", "in", "out", "nil"}, set())


def _first(names: Iterable[str]) -> str | None:
    """The first of *names* in sorted order, or ``None`` when there is
    none.  Where several names are at fault, a refusal reports this one."""
    ordered = sorted_names(names)
    return ordered[0] if len(ordered) > 0 else None


def _object(value: Any, what: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise RuleBroken(FORM_RULE, f"{what}: an object is expected, not {kind_of(value)}")
    return value


def _list(value: Any, what: str) -> list[Any]:
    if not isinstance(value, list):
        raise RuleBroken(FORM_RULE, f"{what}: a list is expected, not {kind_of(value)}")
    return value


def _members(value: Any, what: str, shape: tuple[set[str], set[str]]) -> Mapping[str, Any]:
    """*value* as an object with exactly the members of *shape* (required,
    optional), or a refusal naming *what* and the member."""
    required, optional = shape
    value = _object(value, what)
    missing = _first(name for name in required if name not in value)
    if missing is not None:
        raise RuleBroken(FORM_RULE, f"{what}: the member '{missing}' is missing")
    unknown = _first(name for name in value if name not in required and name not in optional)
    if unknown is not None:
        raise RuleBroken(FORM_RULE, f"{what}: the member '{unknown}' is not one a protocol document has")
    # A member that may be left out is left out, never written as null: one
    # protocol has one body, so that it has one hash.
    absent = _first(name for name in optional if name in value and value[name] is None)
    if absent is not None:
        raise RuleBroken(FORM_RULE, f"{what}: the member '{absent}' is null; a member with no value is left out")
    return value


def _name(value: Any, what: str) -> str:
    """*value* as a name, which is a string, or a refusal naming *what*."""
    if not isinstance(value, str):
        raise RuleBroken(FORM_RULE, f"{what}: a name is expected, not {value!r}")
    return value


def _type(value: Any) -> ParamType:
    """The parameter type that *value* describes, as the canonical form
    writes one.  Every member has the JSON type the form gives it; nothing is
    converted."""
    value = _object(value, "a type")
    if "type" not in value:
        raise RuleBroken(FORM_RULE, "a type: the member 'type' is missing")
    which = value["type"]
    if not isinstance(which, str) or which not in _TYPES:
        raise RuleBroken(FORM_RULE, f"a type: the 'type' {which!r} is not one a type has")
    t = _members(value, f"a type '{which}'", _TYPES[which])
    if which == "scalar":
        return ScalarType(name=t["name"], precision=t.get("precision"), scale=t.get("scale"))
    if which == "optional":
        return OptionalType(inner=_type(t["inner"]))
    if which == "list":
        return ListType(item=_type(t["item"]))
    if which == "ref":
        return RefType(of=t["of"])
    if which == "enum":
        return EnumType(values=_list(t["values"], "an enumeration's values"))
    # What is left is a struct type.
    fields: list[StructField] = []
    for entry in _list(t["fields"], "a struct's fields"):
        f = _members(entry, "a field of a struct", _FIELD)
        fields.append(StructField(name=f["name"], type=_type(f["type"])))
    return StructType(fields=fields)


def _adornment(value: Any, where: str) -> Designation:
    if not isinstance(value, str) or value not in ("in", "out", "nil"):
        raise RuleBroken(FORM_RULE, f"{where}: 'is' is {value!r}, not in, out or nil")
    return Designation(value)


def protocol_from_body(body: Any) -> Protocol:
    """The protocol that the canonical form *body* describes.

    Refused (:class:`~flint.model.models.RuleBroken`) when the shape is not the canonical form's, when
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
        raise RuleBroken(FORM_RULE, f"the body: the form {doc['form']!r} is not {FORM!r}, the one this reads")

    roles: list[RoleDefinition] = []
    for entry in _list(doc["roles"], "roles"):
        r = _members(entry, "a role", _ROLE)
        roles.append(RoleDefinition(name=r["name"], type=r["type"]))

    parameters: list[ParameterDefinition] = []
    for entry in _list(doc["parameters"], "parameters"):
        p = _members(entry, "a parameter", _PARAMETER)
        name = _name(p["name"], "a parameter")
        try:
            datatype = _type(p["type"])
        except RuleBroken as broken:
            raise RuleBroken(broken.rules[0], f"parameter '{name}': invalid datatype: {broken}") from broken
        role = None
        if "role" in p:
            role = p["role"]
            if not isinstance(role, str):
                raise RuleBroken(FORM_RULE, f"parameter '{name}', role: the name of a role is expected, not {role!r}")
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

    protocol = Protocol(
        name=doc["name"],
        roles=roles,
        parameters=parameters,
        messages=messages,
        kinds=list(_list(doc.get("kinds", []), "kinds")),
        role_types=role_types,
    )
    # One protocol has one body (the module's doc).
    difference = _difference(canonical_form(protocol), doc, "")
    if difference is not None:
        raise RuleBroken(
            FORM_RULE,
            f"the body is not the canonical form of protocol '{protocol.name}': {difference}.  In the canonical form "
            f"each list is in the order of names, and a member that is false or empty is left out",
        )
    return protocol


def _difference(canonical: Any, given: Any, at: str) -> str | None:
    """The first place where *given*, a part of a body, differs from
    *canonical*, the same part of the canonical form, in words; ``None``
    when the two are equal.  *at* is the place of the part, for the words:
    ``parameters[0].name``.  The members of an object are looked at in the
    order of names, the entries of a list in their order."""
    if isinstance(canonical, Mapping) and isinstance(given, Mapping):
        names = set(canonical)
        for name in given:
            names.add(name)
        for name in sorted_names(names):
            place = name if at == "" else f"{at}.{name}"
            if name not in given:
                return f"'{place}' is not written"
            if name not in canonical:
                return f"'{place}' is written, and the canonical form leaves it out"
            found = _difference(canonical[name], given[name], place)
            if found is not None:
                return found
        return None
    if isinstance(canonical, list) and isinstance(given, list):
        if len(canonical) != len(given):
            return f"'{at}' has {len(given)} entries, and the canonical form has {len(canonical)}"
        for i in range(len(canonical)):
            found = _difference(canonical[i], given[i], f"{at}[{i}]")
            if found is not None:
                return found
        return None
    if same_value(canonical, given):
        return None
    return f"it differs at '{at}'"


def protocol_document(protocol: Protocol, verdicts: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """The document of *protocol*: its canonical form as the body, and a head
    with the hash of that body, the body of each role type that has one, the
    instruction of each message that has one, the passed-through annotations
    of each parameter that carries any, and *verdicts* when there are any.
    A verdict that is not about this protocol, or whose form is wrong, is
    refused."""
    protocol_hash = protocol.content_hash
    head: dict[str, Any] = {"hash": protocol_hash}
    # Each of the three members that follow is left out when it would be
    # empty.
    bodies: dict[str, Any] = {}
    for t in protocol.role_types:
        if len(t.metadata) > 0:
            bodies[t.name] = dict(t.metadata)
    if len(bodies) > 0:
        head["roleTypes"] = bodies
    instructions: dict[str, str] = {}
    for m in protocol.messages:
        if m.instruction != "":
            instructions[m.name] = m.instruction
    if len(instructions) > 0:
        head["instructions"] = instructions
    annotations: dict[str, Any] = {}
    for p in protocol.parameters:
        if len(p.annotations) > 0:
            annotations[p.name] = dict(p.annotations)
    if len(annotations) > 0:
        head["annotations"] = annotations
    if len(verdicts) > 0:
        head["verdicts"] = _verdicts(list(verdicts), protocol_hash)
    return {"head": head, "body": canonical_form(protocol)}


def _verdicts(verdicts: Any, protocol_hash: str) -> list[dict[str, Any]]:
    """*verdicts*, the verdicts of a head whose protocol's hash is
    *protocol_hash*, each checked for its form and for being about that
    protocol."""
    found = []
    for verdict in _list(verdicts, "the head, 'verdicts'"):
        problem = verdict_problem(verdict)
        if problem is not None:
            raise RuleBroken(FORM_RULE, f"the head: {problem}")
        if verdict["protocol"] != protocol_hash:
            raise RuleBroken(FORM_RULE, f"the head: a verdict is about {verdict['protocol']!r}, not this protocol, {protocol_hash!r}")
        found.append(dict(verdict))
    return found


@dataclass(frozen=True)
class DocumentRead:
    """What :func:`read_document` gives: the protocol of a document, and the
    verdicts in its head."""

    protocol: Protocol
    verdicts: list[dict[str, Any]]


def protocol_from_document(document: Any) -> Protocol:
    """The protocol that the document *document* describes, with what its
    head carries (:func:`read_document`, without the verdicts)."""
    return read_document(document).protocol


def load(document: Any) -> Protocol:
    """The reference loader: the protocol of *document*, refused
    (:class:`~flint.model.models.RuleBroken`, naming ``CONF-4``) unless a
    verdict in its head shows it safe.  Whether the
    protocol completes is not looked at.  A verdict is unsigned: that it is
    genuine is the caller's claim, and the engine does not ask."""
    read = read_document(document)
    protocol = read.protocol
    protocol_hash = protocol.content_hash
    shown_safe = False
    for verdict in read.verdicts:
        if shows_safe(verdict, protocol_hash):
            shown_safe = True
    if not shown_safe:
        if len(read.verdicts) == 0:
            said = "no verdict"
        else:
            said = f"{len(read.verdicts)} verdict(s), none showing it safe"
        raise RuleBroken("CONF-4", f"protocol '{protocol.name}' ({protocol_hash}) is not shown safe: its document holds {said}")
    return protocol


def read_document(document: Any) -> DocumentRead:
    """The protocol that the document *document* describes, with what its
    head carries, and the verdicts in its head.

    Refused (:class:`~flint.model.models.RuleBroken`) when the document is not a head and a body, when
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
            raise RuleBroken(FORM_RULE, f"the head: the instruction of '{name}' is not a string")
    for name, entries in bodies.items():
        _object(entries, f"the head, the role type '{name}'")
    annotations = _object(head.get("annotations", {}), "the head, 'annotations'")
    for name, carried in annotations.items():
        _object(carried, f"the head, the annotations of '{name}'")

    protocol = _read(doc["body"], bodies, instructions, annotations)

    role_types = {t.name for t in protocol.role_types}
    unknown = _first(name for name in bodies if name not in role_types)
    if unknown is not None:
        raise RuleBroken(FORM_RULE, f"the head: the role type '{unknown}' is not one the body declares")
    messages = {m.name for m in protocol.messages}
    unknown = _first(name for name in instructions if name not in messages)
    if unknown is not None:
        raise RuleBroken(FORM_RULE, f"the head: the message '{unknown}' is not one the body has")
    parameters = {p.name for p in protocol.parameters}
    unknown = _first(name for name in annotations if name not in parameters)
    if unknown is not None:
        raise RuleBroken(FORM_RULE, f"the head: the parameter '{unknown}' is not one the body has")
    empty = _first(name for name in annotations if len(annotations[name]) == 0)
    if empty is not None:
        raise RuleBroken(FORM_RULE, f"the head: '{empty}' is listed under 'annotations' and carries none")
    try:
        protocol_hash = protocol.content_hash
    except ValueError as err:
        # A string that holds half of a surrogate pair has no canonical JSON,
        # so a body that holds one has no hash.
        raise RuleBroken(FORM_RULE, f"the body: {err}") from err
    if head["hash"] != protocol_hash:
        raise RuleBroken(FORM_RULE, f"the head: the hash {head['hash']!r} is not the hash of the body, {protocol_hash!r}")
    return DocumentRead(protocol, _verdicts(head.get("verdicts", []), protocol_hash))


def _parsed(text: str) -> Any:
    """The JSON value that *text* holds, or a refusal: text that is not
    JSON, a member written twice in one object, or a number that JSON does
    not have."""
    try:
        return parse_json_text(text)
    except ValueError as err:
        raise RuleBroken(FORM_RULE, f"the document: {err}") from err


def read_text(text: str) -> Protocol:
    """The protocol of a document, a head and a body, given as JSON *text*.
    A member written twice in one object is refused, naming it.  No verdict
    is asked for: :func:`load_text` is the loader."""
    return protocol_from_document(_parsed(text))


def load_text(text: str) -> Protocol:
    """The reference loader, from the JSON *text* of a protocol document:
    what :func:`load` does, after refusing what
    :func:`flint.model.values.parse_json_text` refuses.  This is the one
    function that does everything the specification asks of a loader
    (``CONF-4``)."""
    return load(_parsed(text))


ACCEPTED = "accepted"
REFUSED = "refused"


def check(document: Any) -> dict[str, Any]:
    """The answer of the reference loader to *document*, as data:
    ``{"document": "accepted"}``, or ``{"document": "refused", "rules":
    [...]}``.

    ``rules`` names one or more rules of the specification that the document
    breaks, each by its identifier, in the order of names.  Each rule that
    is named is one that the document really breaks.  Not every broken rule
    is named: the loader stops at the first one it finds.  The answer holds
    no sentence; :func:`load` raises one, for a person."""
    try:
        load(document)
    except RuleBroken as broken:
        return {"document": REFUSED, "rules": sorted_names(broken.rules)}
    return {"document": ACCEPTED}


def check_text(text: str) -> dict[str, Any]:
    """:func:`check` for the JSON *text* of a protocol document."""
    try:
        document = _parsed(text)
    except RuleBroken as broken:
        return {"document": REFUSED, "rules": sorted_names(broken.rules)}
    return check(document)

