"""The reference loader: it reads a protocol document and refuses it unless
a verdict in its head shows the protocol safe (``CONF-4``).

:func:`load` and :func:`load_text` give the protocol, or refuse with a
sentence for a person.  :func:`check` and :func:`check_text` give the
loader's answer as data (``CONF-7``), which is what a vector for a loader
holds.
"""

from __future__ import annotations

from flint.document.document import ProtocolDocument, parse_document_text
from flint.document.types import Answer
from flint.model.models import RuleBroken
from flint.model.names import sorted_names
from flint.model.protocol import Protocol

ACCEPTED = "accepted"
REFUSED = "refused"


def load(document: object) -> Protocol:
    """The protocol of the JSON value *document*, refused
    (:class:`~flint.model.models.RuleBroken`, naming ``CONF-4``) unless a
    verdict in its head shows it safe.  Whether the protocol completes is
    not looked at.  A verdict is unsigned: that it is genuine is the
    caller's claim, and the engine does not ask."""
    read = ProtocolDocument.from_json(document)
    if not read.is_shown_safe():
        if len(read.verdicts) == 0:
            said = "no verdict"
        else:
            said = f"{len(read.verdicts)} verdict(s), none showing it safe"
        protocol = read.protocol
        raise RuleBroken(
            "CONF-4", f"protocol '{protocol.name}' ({protocol.content_hash}) is not shown safe: its document holds {said}"
        )
    return read.protocol


def load_text(text: str) -> Protocol:
    """The loader, from the JSON *text* of a protocol document: what
    :func:`load` does, after refusing what
    :func:`flint.model.values.parse_json_text` refuses.  This is the one
    function that does everything the specification asks of a loader
    (``CONF-4``)."""
    return load(parse_document_text(text))


def check(document: object) -> Answer:
    """The answer of the loader to *document*, as data.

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


def check_text(text: str) -> Answer:
    """:func:`check` for the JSON *text* of a protocol document."""
    try:
        document = parse_document_text(text)
    except RuleBroken as broken:
        return {"document": REFUSED, "rules": sorted_names(broken.rules)}
    return check(document)


__all__ = ["ACCEPTED", "REFUSED", "check", "check_text", "load", "load_text"]
