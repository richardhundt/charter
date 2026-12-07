"""``TypedDict`` definitions for protocol document, head, verdict, and loader shapes.

Provides static structural typing only; runtime validation lives in
:class:`~charter.protocol.document.ProtocolDocument` and
:mod:`charter.protocol.verdict`. See :mod:`charter.protocol` for document/head
semantics and :mod:`charter.model.body` for the canonical body schema.
"""

from __future__ import annotations

from typing import Any, NotRequired, TypedDict

from charter.model.body import ProtocolBody


class Safe(TypedDict):
    """``safe`` section of a verifier verdict.

    Verifiers may attach additional implementation-specific keys that loaders
    ignore.
    """

    shown: bool
    by: NotRequired[list[str]]


class Completes(TypedDict):
    """``completes`` section of a verifier verdict.

    Verifiers may attach additional implementation-specific keys that loaders
    ignore.
    """

    verdict: str
    by: NotRequired[list[str]]
    seed: NotRequired[dict[str, Any]]
    """Reference-verifier field for ``refuted``: initial record seed."""
    run: NotRequired[list[dict[str, Any]]]
    """Reference-verifier counterexample trace for ``refuted`` leading from the
    initial records to a state from which no terminal state is reachable. Each
    step is a ``send`` (a transaction omitting ``protocol``) or a ``receive``
    (message name and keys)."""
    why: NotRequired[str]
    """Reference-verifier explanation for ``not established``."""


class Verdict(TypedDict):
    """Verifier verdict object stored in ``head.verdicts`` (spec section 8.1)."""

    protocol: str
    verifier: str
    budget: int
    safe: Safe
    completes: Completes


Entry = bool | int | float | str
"""Allowed value for a role-type metadata entry: boolean, finite number, or string."""


class HeadContent(TypedDict):
    """Optional metadata fields of a document head (everything except ``hash``)."""

    roleTypes: NotRequired[dict[str, dict[str, Entry]]]
    instructions: NotRequired[dict[str, str]]
    annotations: NotRequired[dict[str, dict[str, Any]]]
    verdicts: NotRequired[list[Verdict]]


class Head(HeadContent):
    """Protocol document head: body ``hash`` plus optional non-identity metadata."""

    hash: str


class Document(TypedDict):
    """Serialized protocol document pairing ``head`` and canonical ``body``."""

    head: Head
    body: ProtocolBody


class Answer(TypedDict):
    """Structured loader conformance response (``CONF-7``):
    ``{"document": "accepted"}`` or ``{"document": "refused", "rules": [...]}``."""

    document: str
    rules: NotRequired[list[str]]


__all__ = ["Answer", "Completes", "Document", "Entry", "Head", "HeadContent", "Safe", "Verdict"]
