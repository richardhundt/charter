"""Reference protocol document loader enforcing ``CONF-4`` and ``CONF-7``.

:func:`load` and :func:`load_text` parse a protocol document and reject it
unless a verdict in its head attests safety (``CONF-4``), raising
:class:`~charter.model.models.RuleBroken` with a human-readable diagnostic.
:func:`check` and :func:`check_text` return the structured conformance answer
used by loader test vectors (``CONF-7``).
"""

from __future__ import annotations

from charter.document.document import ProtocolDocument, parse_document_text
from charter.document.types import Answer
from charter.model.models import RuleBroken
from charter.model.names import sorted_names
from charter.model.protocol import Protocol

ACCEPTED = "accepted"
REFUSED = "refused"


def load(document: object) -> Protocol:
    """Validate a parsed JSON protocol document and return its :class:`Protocol`.

    Enforces ``CONF-4`` by requiring at least one verdict in ``head.verdicts``
    attesting safety for the protocol hash; completion verdicts are ignored.
    Verdicts are unsigned, so authenticity is the caller's trust boundary.

    Args:
        document: Parsed JSON value representing a protocol document.

    Returns:
        Validated :class:`Protocol` extracted from ``document``.

    Raises:
        RuleBroken: If document validation fails or no verdict shows the
            protocol safe (``CONF-4``).
    """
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
    """Parse JSON ``text`` and load its protocol per ``CONF-4``.

    Combines :func:`charter.model.values.parse_json_text` (via
    :func:`parse_document_text`) with :func:`load`, implementing the full
    specification requirements for a conformant loader.

    Args:
        text: Raw JSON text of a protocol document.

    Returns:
        Validated :class:`Protocol`.

    Raises:
        RuleBroken: On JSON syntax/nesting/surrogate violations (``DOC-1`` to
            ``DOC-5``), structural/semantic document errors, or missing safety
            verdict (``CONF-4``).
    """
    return load(parse_document_text(text))


def check(document: object) -> Answer:
    """Evaluate ``document`` with the reference loader and return a structured
    conformance :class:`Answer` (``CONF-7``).

    On refusal, ``rules`` lists one or more specification rule IDs actually
    violated by ``document``, sorted by name. Reporting is fail-fast, so not
    every violation in an invalid document is guaranteed to appear. Unlike
    :func:`load`, no prose message is included.

    Args:
        document: Parsed JSON value representing a protocol document.

    Returns:
        ``{"document": "accepted"}`` or
        ``{"document": "refused", "rules": [...]}``.
    """
    try:
        load(document)
    except RuleBroken as broken:
        return {"document": REFUSED, "rules": sorted_names(broken.rules)}
    return {"document": ACCEPTED}


def check_text(text: str) -> Answer:
    """Run :func:`check` on raw JSON protocol document ``text``."""
    try:
        document = parse_document_text(text)
    except RuleBroken as broken:
        return {"document": REFUSED, "rules": sorted_names(broken.rules)}
    return check(document)


__all__ = ["ACCEPTED", "REFUSED", "check", "check_text", "load", "load_text"]
