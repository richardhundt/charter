"""The forms of the document part, as typed dictionaries.

Each form is a JSON object.  :mod:`flint.document` says what a document and
its head mean, and :mod:`flint.document.verdict` what a verdict means; this
module describes their shapes, for a reader and for a type checker.  It
checks nothing: :class:`~flint.document.document.ProtocolDocument` checks a
document that it is handed.  The shape of a body is in
:mod:`flint.model.body`.
"""

from __future__ import annotations

from typing import Any, NotRequired, TypedDict

from flint.model.body import ProtocolBody


class Safe(TypedDict):
    """The member ``safe`` of a verdict.  A verifier can add members of its
    own, which a loader does not read."""

    shown: bool
    by: NotRequired[list[str]]


class Completes(TypedDict):
    """The member ``completes`` of a verdict.  A verifier can add members
    of its own, which a loader does not read."""

    verdict: str
    by: NotRequired[list[str]]
    seed: NotRequired[dict[str, Any]]
    """The reference verifier's, with ``refuted``: the seed of the first records."""
    run: NotRequired[list[dict[str, Any]]]
    """The reference verifier's, with ``refuted``: the steps that lead from
    the first records to a state from which no done state is reached.  A
    step is a ``send`` (a transaction without its member ``protocol``) or a
    ``receive`` (the message and its keys)."""
    why: NotRequired[str]
    """The reference verifier's, with ``not established``: the reason."""


class Verdict(TypedDict):
    """A verdict (the module's doc)."""

    protocol: str
    verifier: str
    budget: int
    safe: Safe
    completes: Completes


Entry = bool | int | float | str
"""The value of one entry of a role type: true, false, a finite number or a
string."""


class HeadContent(TypedDict):
    """What a head holds beside its hash.  Each member can be left out."""

    roleTypes: NotRequired[dict[str, dict[str, Entry]]]
    instructions: NotRequired[dict[str, str]]
    annotations: NotRequired[dict[str, dict[str, Any]]]
    verdicts: NotRequired[list[Verdict]]


class Head(HeadContent):
    """The head of a document: the hash of the body, and what travels with
    the protocol and is not part of its identity."""

    hash: str


class Document(TypedDict):
    """A protocol document as a JSON value."""

    head: Head
    body: ProtocolBody


class Answer(TypedDict):
    """The answer of a loader: ``{"document": "accepted"}``, or
    ``{"document": "refused", "rules": [...]}``."""

    document: str
    rules: NotRequired[list[str]]


__all__ = ["Answer", "Completes", "Document", "Entry", "Head", "HeadContent", "Safe", "Verdict"]
