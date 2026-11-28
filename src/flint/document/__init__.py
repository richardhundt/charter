"""A protocol as a document: a head and a body.

A protocol travels as data, a JSON document of two members::

    {"head": {"hash": "sha256:...", "roleTypes": {...}, "instructions": {...}, "annotations": {...},
              "verdicts": [...]},
     "body": {"form": "flint.protocol/1", "name": ..., "roles": [...], ...}}

* The **body** is the canonical form of the protocol
  (:meth:`flint.model.protocol.Protocol.to_body`): the protocol's meaning and
  nothing of its text.  The protocol's hash is the hash of the body alone,
  and the rules, the verifier and the engine read only the body.
* The **head** holds what travels with the protocol and is not part of its
  identity: ``hash``, the hash of the body; ``roleTypes``, the body of each
  role type's declaration, by the type's name; ``instructions``, each
  message's instruction, by the message's name; ``annotations``, the
  passed-through annotations a parameter carries, by the parameter's name
  and then the annotation's, each with its JSON argument or ``null`` for
  none; ``verdicts``, what verifiers have said of the protocol, each in
  the form of :mod:`flint.document.verdict`.  Changing the head does not
  change the hash.

What is here:

* :class:`ProtocolDocument` (:mod:`flint.document.document`) holds a
  protocol and its head.  It reads a document from a JSON value or from
  text, checks the head against the protocol, writes the document, and
  adds a verdict.  It asks for no verdict.
* :func:`load` and :func:`load_text` (:mod:`flint.document.loader`) are the
  reference loader: they read a document and refuse it unless a verdict in
  its head shows the protocol safe.  :func:`check` and :func:`check_text`
  give the loader's answer as data: accepted, or refused with the rules of
  the specification that the document breaks.
* :mod:`flint.document.verdict` is the form of a verdict, and
  :mod:`flint.document.types` describes the shape of each form as a typed
  dictionary.

A body alone is read by :meth:`flint.model.protocol.Protocol.from_body`:
what a verifier or an engine needs.

This package reads documents only.  It imports nothing of the language and
nothing of the verifier: a loader can be read, and ported, without either.

**One protocol has one body.**  A body is accepted only when it is exactly
the canonical form of the protocol it describes, as a JSON value: each list
in the order of names (the values of an enumeration in their own order), and
a member that is false or empty left out.  A body that describes a protocol
in any other way is refused, with the first place where it differs.  So two
documents of one protocol have equal bodies, and the hash in the head is the
hash of the body as it is written.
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
