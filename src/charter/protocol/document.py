"""Protocol document container pairing a :class:`Protocol` with its ``head``.

:class:`ProtocolDocument` parses and validates documents
(:meth:`~ProtocolDocument.from_json`, :meth:`~ProtocolDocument.from_text`),
verifies head metadata against the protocol at construction time, and
serializes back to JSON (:meth:`~ProtocolDocument.to_json`). JSON object shapes
are typed in :mod:`charter.protocol.types`.
"""

from __future__ import annotations

from typing import Any

from charter.protocol.types import Document, Entry, Head, HeadContent, Verdict
from charter.protocol.verdict import check_verdict, shows_safe
from charter.model.models import (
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
from charter.model.names import first_name
from charter.model.protocol import Protocol
from charter.model.values import (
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
"""Optional head keys besides ``hash``."""


def annotation_refusal(name: object, argument: object) -> str | None:
    """Validate a pass-through parameter annotation and return a refusal reason,
    or ``None`` if valid.

    Requires ``name`` to be a single-part identifier
    (:func:`charter.model.models.is_part`) outside
    :data:`~charter.model.models.BUILTIN_ANNOTATIONS`, and ``argument`` to be
    either ``None`` (no argument) or a valid JSON value.

    Args:
        name: Candidate annotation name (without leading ``@``).
        argument: Optional annotation argument, or ``None``.

    Returns:
        Error message string if invalid, otherwise ``None``.
    """
    if not is_part(name):
        return f"an annotation's name is {PART_FORM}, not {name!r}"
    if name in BUILTIN_ANNOTATIONS:
        return f"'@{name}' is a built-in annotation, not one to pass through"
    if argument is not None and not is_json_value(argument):
        return f"the argument of '@{name}' is a JSON value"
    return None


MAX_DEPTH = 64
"""Maximum permitted JSON nesting depth for a protocol document (``DOC-5``);
the root document object is at depth 1."""

TOO_DEEP_FOR_A_DOCUMENT = f"the document: it is nested deeper than {MAX_DEPTH}"


def _rule_of_the_text(fault: TextFault) -> str:
    """Map a JSON text parsing :class:`TextFault` to its spec section 7.1 rule ID."""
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
    """Parse JSON ``text`` into a Python value, mapping parser faults to
    ``DOC-1``..``DOC-5`` :class:`~charter.model.models.RuleBroken` exceptions.

    Enforces:
        - ``DOC-1``: valid JSON syntax.
        - ``DOC-2``: no duplicate keys within an object.
        - ``DOC-3``: all numbers representable as finite IEEE-754 doubles.
        - ``DOC-4``: no unpaired UTF-16 surrogates in strings.
        - ``DOC-5``: nesting depth within host parser limits.

    Args:
        text: Raw JSON text of a protocol document.

    Returns:
        Decoded JSON value.

    Raises:
        RuleBroken: If ``text`` violates any of ``DOC-1``..``DOC-5``.
    """
    try:
        return parse_json_text(text)
    except TextRefused as refused:
        raise RuleBroken(_rule_of_the_text(refused.fault), f"the document: {refused}") from refused


class ProtocolDocument:
    """Immutable-by-convention pairing of a :class:`Protocol` and its head metadata.

    The protocol carries only canonical body semantics; the head carries
    non-identity metadata (role-type entries, message instructions,
    pass-through parameter annotations, and verifier verdicts). The constructor
    validates and copies all head entries against ``protocol``, raising
    :class:`~charter.model.models.RuleBroken` on any violation.

    Attributes:
        protocol: Canonical protocol model.
        role_types: Role-type metadata entries keyed by role-type name.
        instructions: Message instructions keyed by message name.
        annotations: Pass-through parameter annotations keyed by parameter name
            then annotation name, mapped to their JSON argument or ``None``.
        verdicts: Validated verifier verdicts targeting ``protocol``.
    """

    protocol: Protocol
    role_types: dict[str, dict[str, Entry]]
    """Role-type metadata entries keyed by role-type name."""
    instructions: dict[str, str]
    """Message instructions keyed by message name."""
    annotations: dict[str, dict[str, Any]]
    """Pass-through parameter annotations keyed by parameter name then
    annotation name (argument value or ``None``)."""
    verdicts: list[Verdict]
    """Verifier verdicts attached to this protocol."""

    def __init__(self, protocol: Protocol, head: HeadContent | None = None) -> None:
        given = read_members({} if head is None else head, "the head", DOC_13, required=(), optional=HEAD_CONTENT)
        if nests_deeper_than({"head": given, "body": protocol.to_body()}, MAX_DEPTH):
            # Enforce DOC-5 at construction time too so compiler-built documents
            # with overly deep types or annotation arguments fail immediately
            # rather than downstream in a loader.
            raise RuleBroken(DOC_5, TOO_DEEP_FOR_A_DOCUMENT)
        if holds_half_of_a_pair(given):
            # Body strings are already checked during hashing; head is unhashed
            # and must be checked explicitly for unpaired surrogates (DOC-4).
            raise RuleBroken(DOC_4, f"the head: {HALF_OF_A_PAIR}")
        self.protocol = protocol
        self.role_types = self._read_role_types(given.get("roleTypes", {}))
        self.instructions = self._read_instructions(given.get("instructions", {}))
        self.annotations = self._read_annotations(given.get("annotations", {}))
        self.verdicts = self._read_verdicts(given.get("verdicts", []))

    # -- Parsing ---------------------------------------------------------------

    @classmethod
    def from_json(cls, document: object) -> ProtocolDocument:
        """Validate and construct a :class:`ProtocolDocument` from a parsed JSON value.

        Args:
            document: Parsed JSON value expected to be ``{"head": ..., "body": ...}``.

        Returns:
            Validated :class:`ProtocolDocument`.

        Raises:
            RuleBroken: If nesting exceeds :data:`MAX_DEPTH` (``DOC-5``), the
                top-level envelope or head structure is invalid (``DOC-6``,
                ``DOC-13``..``DOC-17``), body parsing fails, or ``head.hash``
                does not match ``protocol.content_hash`` (``DOC-13``).
        """
        if nests_deeper_than(document, MAX_DEPTH):
            # Check depth first so downstream traversal never recurses deeper than MAX_DEPTH.
            raise RuleBroken(DOC_5, TOO_DEEP_FOR_A_DOCUMENT)
        members = read_members(document, "the document", DOC_6, required=("head", "body"))
        head = read_members(members["head"], "the head", DOC_13, required=("hash",), optional=HEAD_CONTENT)
        protocol = Protocol.from_body(members["body"])
        content = {name: value for name, value in head.items() if name != "hash"}
        read = cls(protocol, content)    # type: ignore[arg-type]  # validated by __init__
        if head["hash"] != protocol.content_hash:
            raise RuleBroken(
                DOC_13, f"the head: the hash {head['hash']!r} is not the hash of the body, {protocol.content_hash!r}"
            )
        return read

    @classmethod
    def from_text(cls, text: str) -> ProtocolDocument:
        """Parse and validate a :class:`ProtocolDocument` from raw JSON ``text``.

        Rejects duplicate object keys (``DOC-2``) and all other text/document
        violations.

        Args:
            text: Raw JSON string.

        Returns:
            Validated :class:`ProtocolDocument`.

        Raises:
            RuleBroken: On any ``DOC-*`` or ``VER-*`` violation.
        """
        return cls.from_json(parse_document_text(text))

    # -- Serialization ---------------------------------------------------------

    def head(self) -> Head:
        """Build the serialized ``head`` object.

        Always includes ``hash`` and omits empty sections, role types with no
        entries, and messages with empty-string instructions.

        Returns:
            Canonical :class:`Head` mapping.
        """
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
        """Serialize the document as ``{"head": ..., "body": ...}``."""
        return {"head": self.head(), "body": self.protocol.to_body()}

    # -- Verdicts --------------------------------------------------------------

    def with_verdict(self, verdict: Verdict) -> ProtocolDocument:
        """Return a new :class:`ProtocolDocument` with ``verdict`` appended.

        Args:
            verdict: Verdict object targeting ``self.protocol``.

        Returns:
            New :class:`ProtocolDocument` containing the additional verdict.

        Raises:
            RuleBroken: If ``verdict`` violates ``VER-1``..``VER-5`` or targets
                a different protocol hash (``DOC-17``).
        """
        return ProtocolDocument(self.protocol, {
            "roleTypes": self.role_types,
            "instructions": self.instructions,
            "annotations": self.annotations,
            "verdicts": [*self.verdicts, verdict],
        })

    def is_shown_safe(self) -> bool:
        """Return ``True`` if any attached verdict attests safety for this protocol."""
        for verdict in self.verdicts:
            if shows_safe(verdict, self.protocol.content_hash):
                return True
        return False

    # -- Head section validators -----------------------------------------------

    def _read_role_types(self, given: object) -> dict[str, dict[str, Entry]]:
        """Validate ``head.roleTypes`` (``DOC-14``): declared role-type names,
        single-part entry keys, and bool/finite-number/string entry values."""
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
        """Validate ``head.instructions`` (``DOC-15``): string values keyed by
        declared message names."""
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
        """Validate ``head.annotations`` (``DOC-16``): non-empty maps of valid
        pass-through annotations (:func:`annotation_refusal`) keyed by declared
        parameter names."""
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
        """Validate ``head.verdicts`` (``DOC-17``): list of verdicts satisfying
        ``VER-1``..``VER-5`` and matching ``self.protocol.content_hash``."""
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
            # Normalize budget to canonical integer form regardless of JSON number syntax.
            read["budget"] = number_form(double_of(read["budget"]))     # type: ignore[arg-type]  # validated above
            verdicts.append(read)    # type: ignore[arg-type]  # validated above
        return verdicts


__all__ = ["HEAD_CONTENT", "ProtocolDocument", "annotation_refusal", "parse_document_text"]
