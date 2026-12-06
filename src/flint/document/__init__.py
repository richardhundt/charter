"""Protocol document representation, validation, and reference loader.

A protocol travels as a two-key JSON document::

    {"head": {"hash": "sha256:...", "roleTypes": {...}, "instructions": {...}, "annotations": {...},
              "verdicts": [...]},
     "body": {"form": "flint.protocol/1", "name": ..., "roles": [...], ...}}

- **body**: Canonical semantic representation of the protocol
  (:meth:`flint.model.protocol.Protocol.to_body`), stripped of surface syntax.
  The protocol content hash is computed strictly over ``body``; semantic rules,
  verifiers, and the engine read ``body`` only.
- **head**: Non-identity metadata accompanying the protocol: ``hash`` (hash of
  ``body``), ``roleTypes`` (role-type declaration entries keyed by type name),
  ``instructions`` (message instructions keyed by message name),
  ``annotations`` (pass-through parameter annotations keyed by parameter then
  annotation name, mapped to a JSON argument or ``null``), and ``verdicts``
  (verifier verdicts conforming to :mod:`flint.document.verdict`). Editing
  ``head`` leaves the content hash unchanged.

Package contents:
    - :class:`ProtocolDocument` (:mod:`flint.document.document`): Pairs a
      :class:`~flint.model.protocol.Protocol` with its head, parses and
      validates documents from JSON values or text, serializes documents, and
      appends verdicts without requiring any verdict to be present.
    - :func:`load`, :func:`load_text`, :func:`check`, :func:`check_text`
      (:mod:`flint.document.loader`): Reference loader enforcing ``CONF-4``
      (requiring a safety verdict) and structured conformance reporting
      (``CONF-7``).
    - :mod:`flint.document.verdict`: Verdict schema validation (``VER-1`` to
      ``VER-5``).
    - :mod:`flint.document.types`: ``TypedDict`` definitions for document,
      head, verdict, and loader answer shapes.

Callers needing only the canonical body (such as verifiers or engines) can use
:meth:`flint.model.protocol.Protocol.from_body` directly. This package imports
neither the AIL front end nor the verifier so loaders remain self-contained and
portable.

Canonical body invariant:
    Each protocol has a unique canonical body JSON value: lists are sorted by
    name (except enum values, which preserve declaration order), and false or
    empty optional fields are omitted. Non-canonical bodies are rejected at the
    first mismatch, guaranteeing that ``head.hash`` hashes the exact serialized
    body.
"""

from flint.document.document import ProtocolDocument, annotation_refusal
from flint.document.loader import ACCEPTED, REFUSED, check, check_text, load, load_text
from flint.document.types import Answer, Document, Head, HeadContent, Verdict

__all__ = [
    "ACCEPTED",
    "REFUSED",
    "Answer",
    "Document",
    "Head",
    "HeadContent",
    "ProtocolDocument",
    "Verdict",
    "annotation_refusal",
    "check",
    "check_text",
    "load",
    "load_text",
]
