"""A protocol as a document: a head and a body.

A protocol travels as data, a JSON document of two members::

    {"head": {"hash": "sha256:...", "roleTypes": {...}, "instructions": {...}, "annotations": {...},
              "verdicts": [...]},
     "body": {"form": "flint.protocol/1", "name": ..., "roles": [...], ...}}

* The **body** is the canonical form of :func:`flint.model.protocol.canonical_form`:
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

* :func:`protocol_document` writes the document of a protocol and of the
  content of its head.  :func:`with_verdict` adds a verdict to a document.
* :func:`read_document` reads one, and gives the protocol and, beside it,
  the head.  A protocol is the body and nothing else.  A head whose hash is
  not the hash of the body is refused, and so is a head that names a role
  type, a message or a parameter the body does not have, or holds a verdict
  about another protocol.  :func:`protocol_from_document` gives the
  protocol alone.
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

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from flint.model.identity import FORM
from flint.model.protocol import Protocol, canonical_form
from flint.model.names import sorted_names
from flint.model.values import double_of, is_number, kind_of, parse_json_text, same_value
from flint.document.verdict import shows_safe, verdict_problem
from flint.model.models import (
    BUILTIN_ANNOTATIONS,
    FORM_RULE,
    PART_FORM,
    Designation,
    EnumType,
    ListType,
    MessageDefinition,
    MessageParameter,
    OptionalType,
    ParameterDefinition,
    ParamType,
    StructField,
    StructType,
    RefType,
    RoleDefinition,
    RoleTypeDefinition,
    RuleBroken,
    ScalarType,
    is_json_value,
    is_part,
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


# The reader checks the JSON kind of every member itself, here, before it
# makes a value of the model: a string, true or false, a whole number, a
# list, an object.  So the model is handed only members of the right kind,
# and a refusal names the kind in the words of JSON (``kind_of``).


def _string(value: Any, what: str) -> str:
    """*value*, which is a string, or a refusal naming *what*."""
    if not isinstance(value, str):
        raise RuleBroken(FORM_RULE, f"{what}: a string is expected, not {kind_of(value)}")
    return value


def _boolean(value: Any, what: str) -> bool:
    """*value*, which is ``true`` or ``false``, or a refusal naming *what*."""
    if not isinstance(value, bool):
        raise RuleBroken(FORM_RULE, f"{what}: true or false is expected, not {kind_of(value)}")
    return value


def _whole_number(value: Any, what: str) -> int:
    """*value*, a JSON number with no fraction, as an integer, or a refusal
    naming *what*.  Every JSON number is a double
    (:mod:`flint.model.values`), so ``12.0`` is the whole number 12."""
    if not is_number(value):
        raise RuleBroken(FORM_RULE, f"{what}: a whole number is expected, not {kind_of(value)}")
    double = double_of(value)
    if double is None or not double.is_integer():
        raise RuleBroken(FORM_RULE, f"{what}: a whole number is expected, and this number is not one")
    return int(double)


def _type(value: Any) -> ParamType:
    """The parameter type that *value* describes, as the canonical form
    writes one.  Every member has the JSON type the form gives it; nothing is
    converted."""
    value = _object(value, "a type")
    if "type" not in value:
        raise RuleBroken(FORM_RULE, "a type: the member 'type' is missing")
    which = value["type"]
    which = _string(which, "a type, 'type'")
    if which not in _TYPES:
        raise RuleBroken(FORM_RULE, f"a type: the 'type' '{which}' is not one a type has")
    t = _members(value, f"a type '{which}'", _TYPES[which])
    if which == "scalar":
        scalar_name = _string(t["name"], "a scalar type, name")
        precision = None
        if "precision" in t:
            precision = _whole_number(t["precision"], f"{scalar_name}, precision")
        scale = None
        if "scale" in t:
            scale = _whole_number(t["scale"], f"{scalar_name}, scale")
        return ScalarType(name=scalar_name, precision=precision, scale=scale)
    if which == "optional":
        return OptionalType(inner=_type(t["inner"]))
    if which == "list":
        return ListType(item=_type(t["item"]))
    if which == "ref":
        return RefType(of=_string(t["of"], "a reference type, of"))
    if which == "enum":
        values: list[str] = []
        for entry in _list(t["values"], "an enumeration's values"):
            values.append(_string(entry, "a value of an enumeration"))
        return EnumType(values=values)
    # What is left is a struct type.
    fields: list[StructField] = []
    for entry in _list(t["fields"], "a struct's fields"):
        f = _members(entry, "a field of a struct", _FIELD)
        fields.append(StructField(name=_string(f["name"], "a field of a struct, name"), type=_type(f["type"])))
    return StructType(fields=fields)


def _adornment(value: Any, where: str) -> Designation:
    value = _string(value, f"{where}, 'is'")
    if value not in ("in", "out", "nil"):
        raise RuleBroken(FORM_RULE, f"{where}: 'is' is '{value}', not in, out or nil")
    return Designation(value)


def protocol_from_body(body: Any) -> Protocol:
    """The protocol that the canonical form *body* describes.

    Refused (:class:`~flint.model.models.RuleBroken`) when the shape is not the canonical form's, when
    a member has not the JSON kind the form gives it (nothing is converted:
    ``1`` is not ``true``), or when the protocol it describes breaks a rule
    of the model.  This reader checks the kind of every member itself,
    before it makes a value of the model, so the model is handed only
    members of the right kind.  A protocol is the body and nothing else: the
    instructions, the entries of role types and the passed-through
    annotations are in the head, and :func:`read_document` gives the head
    beside the protocol.
    """
    doc = _members(body, "the body", _BODY)
    form = _string(doc["form"], "the body, form")
    if form != FORM:
        raise RuleBroken(FORM_RULE, f"the body: the form '{form}' is not '{FORM}', the one this reads")
    protocol_name = _string(doc["name"], "the body, name")

    roles: list[RoleDefinition] = []
    for entry in _list(doc["roles"], "roles"):
        r = _members(entry, "a role", _ROLE)
        role_name = _string(r["name"], "a role, name")
        roles.append(RoleDefinition(name=role_name, type=_string(r["type"], f"role '{role_name}', type")))

    parameters: list[ParameterDefinition] = []
    for entry in _list(doc["parameters"], "parameters"):
        p = _members(entry, "a parameter", _PARAMETER)
        name = _string(p["name"], "a parameter, name")
        try:
            datatype = _type(p["type"])
        except RuleBroken as broken:
            raise RuleBroken(broken.rules[0], f"parameter '{name}': invalid datatype: {broken}") from broken
        role = None
        if "role" in p:
            role = _string(p["role"], f"parameter '{name}', role")
        # A mark that is left out is false.
        marks = {"private": False, "nilable": False, "personal": False}
        for mark in ("private", "nilable", "personal"):
            if mark in p:
                marks[mark] = _boolean(p[mark], f"parameter '{name}', {mark}")
        parameters.append(ParameterDefinition(
            name=name,
            is_=_adornment(p["is"], f"parameter '{name}'"),
            key=_boolean(p["key"], f"parameter '{name}', key"),
            datatype=datatype,
            role=role,
            private=marks["private"],
            nilable=marks["nilable"],
            personal=marks["personal"],
        ))

    messages: list[MessageDefinition] = []
    for entry in _list(doc["messages"], "messages"):
        m = _members(entry, "a message", _MESSAGE)
        message_name = _string(m["name"], "a message, name")
        carried: list[MessageParameter] = []
        for adornment in ("in", "out", "nil"):
            for n in _list(m[adornment], f"message '{message_name}', '{adornment}'"):
                carried.append(MessageParameter(
                    name=_string(n, f"message '{message_name}', a parameter under '{adornment}'"), is_=Designation(adornment),
                ))
        messages.append(MessageDefinition(
            name=message_name,
            sender=_string(m["sender"], f"message '{message_name}', sender"),
            receiver=_string(m["receiver"], f"message '{message_name}', receiver"),
            parameters=carried,
        ))

    role_types: list[RoleTypeDefinition] = []
    for entry in _list(doc.get("roleTypes", []), "roleTypes"):
        t = _members(entry, "a role type", _ROLE_TYPE)
        type_name = _string(t["name"], "a role type, name")
        role_types.append(RoleTypeDefinition(name=type_name, extends=_string(t["extends"], f"role type '{type_name}', extends")))

    kinds: list[str] = []
    for entry in _list(doc.get("kinds", []), "kinds"):
        kinds.append(_string(entry, "a kind"))

    protocol = Protocol(
        name=protocol_name,
        roles=roles,
        parameters=parameters,
        messages=messages,
        kinds=kinds,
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


_HEAD_CONTENT = (set(), {"roleTypes", "instructions", "annotations", "verdicts"})
"""The members of a head beside its hash: each may be left out."""


def annotation_refusal(name: Any, argument: Any) -> str | None:
    """Why a passed-through annotation is refused, if it is: its name is of
    one part (:func:`flint.model.models.is_part`) and none of the built-in
    marks of a parameter, and its argument, when it has one, is a JSON
    value.  ``None`` stands for no argument."""
    if not is_part(name):
        return f"an annotation's name is {PART_FORM}, not {name!r}"
    if name in BUILTIN_ANNOTATIONS:
        return f"'@{name}' is a built-in annotation, not one to pass through"
    if argument is not None and not is_json_value(argument):
        return f"the argument of '@{name}' is a JSON value"
    return None


def _head_content(content: Any, protocol: Protocol) -> dict[str, Any]:
    """*content*, the members of a head beside its hash, checked against
    *protocol*, the protocol of the body, and copied.

    The entries of a role type are an object by entry name; a name is of one
    part, and a value is true, false, a finite number or a string.  An
    instruction is a string.  The annotations of a parameter are an object
    by annotation name (:func:`annotation_refusal`), and a parameter that is
    listed carries at least one.  A role type, a message or a parameter that
    is named is one the body has.  Each verdict has the form of
    :mod:`flint.document.verdict` and is about this protocol.
    """
    given = _members(content, "the head", _HEAD_CONTENT)
    bodies = _object(given.get("roleTypes", {}), "the head, 'roleTypes'")
    instructions = _object(given.get("instructions", {}), "the head, 'instructions'")
    for name, text in instructions.items():
        if not isinstance(text, str):
            raise RuleBroken(FORM_RULE, f"the head: the instruction of '{name}' is not a string")
    for name, entries in bodies.items():
        _object(entries, f"the head, the role type '{name}'")
    annotations = _object(given.get("annotations", {}), "the head, 'annotations'")
    for name, carried in annotations.items():
        _object(carried, f"the head, the annotations of '{name}'")

    # What the head says of a thing the body has.
    for t in protocol.role_types:
        for key, value in bodies.get(t.name, {}).items():
            if not is_part(key):
                raise RuleBroken(FORM_RULE, f"Role type '{t.name}': the entry name {key!r} is not {PART_FORM}")
            if not isinstance(value, (bool, int, float, str)):
                raise RuleBroken(
                    FORM_RULE, f"Role type '{t.name}': the entry '{key}' is {value!r}, not true, false, a number or a string"
                )
            if is_number(value) and double_of(value) is None:
                raise RuleBroken(FORM_RULE, f"Role type '{t.name}': the entry '{key}' is not a finite number")
    for parameter in protocol.parameters:
        for annotation, argument in annotations.get(parameter.name, {}).items():
            reason = annotation_refusal(annotation, argument)
            if reason is not None:
                raise RuleBroken(FORM_RULE, f"parameter '{parameter.name}': {reason}")

    # What the head names is in the body.
    role_types = {t.name for t in protocol.role_types}
    unknown = _first(name for name in bodies if name not in role_types)
    if unknown is not None:
        raise RuleBroken(FORM_RULE, f"the head: the role type '{unknown}' is not one the body declares")
    messages = {m.name for m in protocol.messages}
    unknown = _first(name for name in instructions if name not in messages)
    if unknown is not None:
        raise RuleBroken(FORM_RULE, f"the head: the message '{unknown}' is not one the body has")
    parameters = {q.name for q in protocol.parameters}
    unknown = _first(name for name in annotations if name not in parameters)
    if unknown is not None:
        raise RuleBroken(FORM_RULE, f"the head: the parameter '{unknown}' is not one the body has")
    empty = _first(name for name in annotations if len(annotations[name]) == 0)
    if empty is not None:
        raise RuleBroken(FORM_RULE, f"the head: '{empty}' is listed under 'annotations' and carries none")

    protocol_hash = protocol.content_hash
    checked: dict[str, Any] = {}
    if "roleTypes" in given:
        checked["roleTypes"] = {name: dict(entries) for name, entries in bodies.items()}
    if "instructions" in given:
        checked["instructions"] = dict(instructions)
    if "annotations" in given:
        checked["annotations"] = {name: dict(carried) for name, carried in annotations.items()}
    if "verdicts" in given:
        checked["verdicts"] = _verdicts(given["verdicts"], protocol_hash)
    return checked


def protocol_document(protocol: Protocol, head: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The document of *protocol*: its canonical form as the body, and a
    head with the hash of that body and *head*, the head's content.

    *head* holds any of ``roleTypes`` (the entries of role types, by the
    type's name), ``instructions`` (by the message's name), ``annotations``
    (by the parameter's name, then the annotation's) and ``verdicts``.  It
    is checked against the protocol (:func:`_head_content`).  A member that
    is empty is left out, and so is a role type with no entry, an
    instruction that is the empty string and a parameter with no
    annotation.
    """
    content = _head_content({} if head is None else head, protocol)
    written: dict[str, Any] = {"hash": protocol.content_hash}
    bodies = {name: entries for name, entries in content.get("roleTypes", {}).items() if len(entries) > 0}
    if len(bodies) > 0:
        written["roleTypes"] = bodies
    instructions = {name: text for name, text in content.get("instructions", {}).items() if text != ""}
    if len(instructions) > 0:
        written["instructions"] = instructions
    annotations = content.get("annotations", {})
    if len(annotations) > 0:
        written["annotations"] = annotations
    verdicts = content.get("verdicts", [])
    if len(verdicts) > 0:
        written["verdicts"] = verdicts
    return {"head": written, "body": canonical_form(protocol)}


def with_verdict(document: Any, verdict: Mapping[str, Any]) -> dict[str, Any]:
    """*document* with *verdict* added to the verdicts of its head.  The
    document is read first, so one that would be refused is refused here,
    and so is a verdict whose form is wrong or that is about another
    protocol."""
    read = read_document(document)
    content = {name: value for name, value in read.head.items() if name != "hash"}
    content["verdicts"] = [*content.get("verdicts", []), verdict]
    return protocol_document(read.protocol, content)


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
    """What :func:`read_document` gives: the protocol of a document, which
    is its body and nothing else, and its head beside it, checked and
    copied."""

    protocol: Protocol
    head: dict[str, Any]


def protocol_from_document(document: Any) -> Protocol:
    """The protocol that the document *document* describes: its body.  The
    head is checked and not returned (:func:`read_document` returns it)."""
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
    verdicts = read.head.get("verdicts", [])
    shown_safe = False
    for verdict in verdicts:
        if shows_safe(verdict, protocol_hash):
            shown_safe = True
    if not shown_safe:
        if len(verdicts) == 0:
            said = "no verdict"
        else:
            said = f"{len(verdicts)} verdict(s), none showing it safe"
        raise RuleBroken("CONF-4", f"protocol '{protocol.name}' ({protocol_hash}) is not shown safe: its document holds {said}")
    return protocol


def read_document(document: Any) -> DocumentRead:
    """The protocol that the document *document* describes, and its head.

    Refused (:class:`~flint.model.models.RuleBroken`) when the document is not a head and a body, when
    the body is refused (:func:`protocol_from_body`), when the head's hash is
    not the hash of the body, when the head names a role type the body does
    not declare, or a message or a parameter it does not have, when an
    entry of a role type or an annotation in the head is not one, and when
    a verdict's form is wrong or it is about another protocol.
    """
    doc = _members(document, "the document", _DOCUMENT)
    head = _members(doc["head"], "the head", _HEAD)
    protocol = protocol_from_body(doc["body"])
    content = _head_content({name: value for name, value in head.items() if name != "hash"}, protocol)
    protocol_hash = protocol.content_hash
    if head["hash"] != protocol_hash:
        raise RuleBroken(FORM_RULE, f"the head: the hash {head['hash']!r} is not the hash of the body, {protocol_hash!r}")
    return DocumentRead(protocol, {"hash": protocol_hash, **content})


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

