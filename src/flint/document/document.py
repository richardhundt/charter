"""A protocol document: a protocol and the head that travels with it.

:class:`ProtocolDocument` holds the two together.  It reads a document
(:meth:`~ProtocolDocument.from_json`, :meth:`~ProtocolDocument.from_text`),
checks the head against the protocol when it is made, and writes the
document (:meth:`~ProtocolDocument.to_json`).  The typed dictionaries of
:mod:`flint.document.types` describe the JSON value that is read and
written.
"""

from __future__ import annotations

from typing import Any

from flint.document.types import Document, Entry, Head, HeadContent, Verdict
from flint.document.verdict import check_verdict, shows_safe
from flint.model.models import (
    BUILTIN_ANNOTATIONS,
    DOC_1,
    DOC_2,
    DOC_3,
    DOC_4,
    DOC_5,
    DOC_6,
    DOC_13,
    DOC_14,
    DOC_15,
    DOC_16,
    DOC_17,
    PART_FORM,
    RuleBroken,
    is_json_value,
    is_part,
    read_list,
    read_members,
    read_object,
)
from flint.model.names import first_name
from flint.model.protocol import Protocol
from flint.model.values import (
    HALF_OF_A_PAIR,
    TextFault,
    TextRefused,
    double_of,
    holds_half_of_a_pair,
    is_number,
    kind_of,
    nests_deeper_than,
    number_form,
    parse_json_text,
)

HEAD_CONTENT = ("roleTypes", "instructions", "annotations", "verdicts")
"""The members of a head beside its hash."""


def annotation_refusal(name: object, argument: object) -> str | None:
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


MAX_DEPTH = 64
"""The depth of nesting of a protocol document is this or less (the
specification's ``DOC-5``).  The document's own
object is at depth 1."""

TOO_DEEP_FOR_A_DOCUMENT = f"the document: it is nested deeper than {MAX_DEPTH}"


def _rule_of_the_text(fault: TextFault) -> str:
    """The rule of the specification's section 7.1 that a text with *fault*
    breaks."""
    match fault:
        case TextFault.NOT_JSON:
            return DOC_1
        case TextFault.MEMBER_TWICE:
            return DOC_2
        case TextFault.NO_NUMBER:
            return DOC_3
        case TextFault.HALF_OF_A_PAIR:
            return DOC_4
        case TextFault.TOO_DEEP:
            return DOC_5


def parse_document_text(text: str) -> object:
    """The JSON value that *text* holds, or a refusal that names the rule
    the text breaks: text that is not JSON (``DOC-1``), a member written
    twice in one object (``DOC-2``), a number that is not a finite double
    (``DOC-3``), a string with half of a surrogate pair (``DOC-4``), or a
    text that is nested deeper than the host's parser reads (``DOC-5``)."""
    try:
        return parse_json_text(text)
    except TextRefused as refused:
        raise RuleBroken(_rule_of_the_text(refused.fault), f"the document: {refused}") from refused


class ProtocolDocument:
    """A protocol and the head of its document.

    The protocol is the body and nothing else.  The head holds what travels
    with it and is not part of its identity: the entries of role types, the
    instructions of messages, the passed-through annotations of parameters,
    and verdicts.  The constructor checks each of them against the protocol
    and copies it.  What breaks a rule is refused with
    :class:`~flint.model.models.RuleBroken`.
    """

    protocol: Protocol
    role_types: dict[str, dict[str, Entry]]
    """The entries of a role type's declaration, by the type's name."""
    instructions: dict[str, str]
    """The instruction of a message, by the message's name."""
    annotations: dict[str, dict[str, Any]]
    """The passed-through annotations of a parameter, by the parameter's
    name and then the annotation's, each with its JSON argument or ``None``
    for none."""
    verdicts: list[Verdict]
    """What verifiers have said of the protocol."""

    def __init__(self, protocol: Protocol, head: HeadContent | None = None) -> None:
        given = read_members({} if head is None else head, "the head", DOC_13, required=(), optional=HEAD_CONTENT)
        if nests_deeper_than({"head": given, "body": protocol.to_body()}, MAX_DEPTH):
            # What a compiler makes is a protocol document too: a type or an
            # argument of an annotation that is nested too deep is refused
            # here, and not later by a loader.
            raise RuleBroken(DOC_5, TOO_DEEP_FOR_A_DOCUMENT)
        if holds_half_of_a_pair(given):
            # The body has no hash with such a string; the head is not
            # hashed, so it is looked at here.
            raise RuleBroken(DOC_4, f"the head: {HALF_OF_A_PAIR}")
        self.protocol = protocol
        self.role_types = self._read_role_types(given.get("roleTypes", {}))
        self.instructions = self._read_instructions(given.get("instructions", {}))
        self.annotations = self._read_annotations(given.get("annotations", {}))
        self.verdicts = self._read_verdicts(given.get("verdicts", []))

    # -- reading ---------------------------------------------------------------

    @classmethod
    def from_json(cls, document: object) -> ProtocolDocument:
        """The document that the JSON value *document* is.

        Refused when the value is not a head and a body, when the body is
        refused (:meth:`flint.model.protocol.Protocol.from_body`), when the
        head is refused (the constructor), and when the head's hash is not
        the hash of the body.
        """
        if nests_deeper_than(document, MAX_DEPTH):
            # First of all: nothing below reads deeper than this.
            raise RuleBroken(DOC_5, TOO_DEEP_FOR_A_DOCUMENT)
        members = read_members(document, "the document", DOC_6, required=("head", "body"))
        head = read_members(members["head"], "the head", DOC_13, required=("hash",), optional=HEAD_CONTENT)
        protocol = Protocol.from_body(members["body"])
        content = {name: value for name, value in head.items() if name != "hash"}
        read = cls(protocol, content)    # type: ignore[arg-type]  # the constructor checks it
        if head["hash"] != protocol.content_hash:
            raise RuleBroken(
                DOC_13, f"the head: the hash {head['hash']!r} is not the hash of the body, {protocol.content_hash!r}"
            )
        return read

    @classmethod
    def from_text(cls, text: str) -> ProtocolDocument:
        """The document that the JSON *text* writes.  A member written twice
        in one object is refused, naming it."""
        return cls.from_json(parse_document_text(text))

    # -- writing ---------------------------------------------------------------

    def head(self) -> Head:
        """The head as it is written: the hash of the body, then each other
        member that holds something.  A role type with no entry, an
        instruction that is the empty string and a parameter with no
        annotation are left out."""
        head: Head = {"hash": self.protocol.content_hash}
        role_types = {name: entries for name, entries in self.role_types.items() if len(entries) > 0}
        if len(role_types) > 0:
            head["roleTypes"] = role_types
        instructions = {name: text for name, text in self.instructions.items() if text != ""}
        if len(instructions) > 0:
            head["instructions"] = instructions
        if len(self.annotations) > 0:
            head["annotations"] = self.annotations
        if len(self.verdicts) > 0:
            head["verdicts"] = self.verdicts
        return head

    def to_json(self) -> Document:
        """The document as a JSON value: the head, and the canonical form of
        the protocol as the body."""
        return {"head": self.head(), "body": self.protocol.to_body()}

    # -- verdicts --------------------------------------------------------------

    def with_verdict(self, verdict: Verdict) -> ProtocolDocument:
        """This document with *verdict* added to its verdicts.  A verdict
        whose form is wrong, or that is about another protocol, is
        refused."""
        return ProtocolDocument(self.protocol, {
            "roleTypes": self.role_types,
            "instructions": self.instructions,
            "annotations": self.annotations,
            "verdicts": [*self.verdicts, verdict],
        })

    def is_shown_safe(self) -> bool:
        """Whether one of the verdicts shows the protocol safe."""
        for verdict in self.verdicts:
            if shows_safe(verdict, self.protocol.content_hash):
                return True
        return False

    # -- the checks of the head, one for each member -----------------------------

    def _read_role_types(self, given: object) -> dict[str, dict[str, Entry]]:
        """The entries of role types.  A type that is named is one the
        protocol declares; the name of an entry is of one part, and its
        value is true, false, a finite number or a string."""
        by_type = read_object(given, "the head, 'roleTypes'", DOC_14)
        for name, entries in by_type.items():
            read_object(entries, f"the head, the role type '{name}'", DOC_14)
        declared = [t.name for t in self.protocol.role_types]
        for name in declared:
            for key, value in by_type.get(name, {}).items():
                if not is_part(key):
                    raise RuleBroken(DOC_14, f"Role type '{name}': the entry name {key!r} is not {PART_FORM}")
                if not isinstance(value, (bool, int, float, str)):
                    raise RuleBroken(
                        DOC_14,
                        f"Role type '{name}': the entry '{key}' is {kind_of(value)}, not true, false, a number or a string",
                    )
                if is_number(value) and double_of(value) is None:
                    raise RuleBroken(DOC_14, f"Role type '{name}': the entry '{key}' is not a finite number")
        unknown = first_name(name for name in by_type if name not in declared)
        if unknown is not None:
            raise RuleBroken(DOC_14, f"the head: the role type '{unknown}' is not one the body declares")
        return {name: dict(entries) for name, entries in by_type.items()}

    def _read_instructions(self, given: object) -> dict[str, str]:
        """The instructions.  Each is a string, of a message the protocol
        has."""
        by_message = read_object(given, "the head, 'instructions'", DOC_15)
        for name, text in by_message.items():
            if not isinstance(text, str):
                raise RuleBroken(DOC_15, f"the head: the instruction of '{name}' is not a string")
        messages = [m.name for m in self.protocol.messages]
        unknown = first_name(name for name in by_message if name not in messages)
        if unknown is not None:
            raise RuleBroken(DOC_15, f"the head: the message '{unknown}' is not one the body has")
        return dict(by_message)

    def _read_annotations(self, given: object) -> dict[str, dict[str, Any]]:
        """The passed-through annotations.  Each is one
        (:func:`annotation_refusal`), of a parameter the protocol has, and a
        parameter that is listed carries at least one."""
        by_parameter = read_object(given, "the head, 'annotations'", DOC_16)
        for name, carried in by_parameter.items():
            read_object(carried, f"the head, the annotations of '{name}'", DOC_16)
        parameters = [p.name for p in self.protocol.parameters]
        for name in parameters:
            for annotation, argument in by_parameter.get(name, {}).items():
                reason = annotation_refusal(annotation, argument)
                if reason is not None:
                    raise RuleBroken(DOC_16, f"parameter '{name}': {reason}")
        unknown = first_name(name for name in by_parameter if name not in parameters)
        if unknown is not None:
            raise RuleBroken(DOC_16, f"the head: the parameter '{unknown}' is not one the body has")
        empty = first_name(name for name in by_parameter if len(by_parameter[name]) == 0)
        if empty is not None:
            raise RuleBroken(DOC_16, f"the head: '{empty}' is listed under 'annotations' and carries none")
        return {name: dict(carried) for name, carried in by_parameter.items()}

    def _read_verdicts(self, given: object) -> list[Verdict]:
        """The verdicts: a list (``DOC-17``).  Each has the form of
        :mod:`flint.document.verdict` (``VER-1`` to ``VER-5``) and is about
        this protocol (``DOC-17``)."""
        protocol_hash = self.protocol.content_hash
        verdicts: list[Verdict] = []
        for verdict in read_list(given, "the head, 'verdicts'", DOC_17):
            try:
                check_verdict(verdict)
            except RuleBroken as broken:
                raise RuleBroken(broken.rules[0], f"the head: {broken}") from broken
            if verdict["protocol"] != protocol_hash:
                raise RuleBroken(
                    DOC_17, f"the head: a verdict is about {verdict['protocol']!r}, not this protocol, {protocol_hash!r}"
                )
            read = dict(verdict)
            # The budget in the one form of a whole number, however it was written.
            read["budget"] = number_form(double_of(read["budget"]))     # type: ignore[arg-type]  # the form was checked above
            verdicts.append(read)    # type: ignore[arg-type]  # its form was checked above
        return verdicts


__all__ = ["HEAD_CONTENT", "ProtocolDocument", "annotation_refusal", "parse_document_text"]
