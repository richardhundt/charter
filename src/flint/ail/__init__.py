"""Agent Interaction Language: the language in which an author writes a
protocol, in a charter.  Part II of the specification.

* :func:`parse_charter` turns source text into a syntax tree.
* :func:`compile_documents` parses a source and makes the protocol document
  of every protocol in it, without a verdict.  This is the compiler's
  product: a body, and a head with the hash and with what the charter says
  that is not part of the protocol (instructions, the entries of role
  types, passed-through annotations).
* :func:`compile_charter` gives only the protocols,
  :class:`flint.model.protocol.Protocol`, for a caller that hands them to the
  engine or the verifier.  A protocol is the body and nothing else.
* :func:`check_charter` is the compiler's answer as data: accepted, or
  refused with the rules of the specification that are broken.
* :func:`load_charter_file` loads one protocol from a ``.charter`` file.
* :func:`to_charter` prints a protocol, with the head of its document, back
  as charter source.
* :func:`load_protocol_file` reads a ``.charter`` file through the compiler
  and any other file as a protocol document.

This package depends on the model and on the protocol document.  Neither of
them depends on it.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flint.document import ProtocolDocument
from flint.model.names import sorted_names
from flint.model.protocol import Protocol
from flint.ail.ast import Module, ProtocolDecl
from flint.ail.compiler import Compiler
from flint.ail.errors import CHARTER_RULE, CannotPrint, CharterError, Span
from flint.ail.grammar import parse_charter
from flint.ail.printer import to_charter


def compile_charter(
    source: str,
    library: Sequence[Module] | None = None,
) -> dict[str, Protocol]:
    """Parse and compile every protocol declared in *source*, by name: the
    protocols alone, each the body of its document and nothing else
    (:func:`compile_documents` gives the documents)."""
    module = parse_charter(source)
    compiler = Compiler(module, library, source=source)
    return compiler.compile_all()


def compile_documents(
    source: str,
    library: Sequence[Module] | None = None,
) -> dict[str, dict[str, object]]:
    """Parse *source* and make the protocol document of every protocol
    declared in it, by name: the compiler's product.  A document has no
    verdict; :meth:`flint.document.ProtocolDocument.with_verdict` adds one."""
    module = parse_charter(source)
    compiler = Compiler(module, library, source=source)
    return compiler.compile_all_documents()


ACCEPTED = "accepted"
REFUSED = "refused"


def check_charter(source: str, library: Sequence[Module] | None = None) -> dict[str, object]:
    """The answer of the compiler to the charter *source*, as data:
    ``{"charter": "accepted"}``, or ``{"charter": "refused", "rules":
    [...]}``.

    ``rules`` names one or more rules of the specification, each by its
    identifier, in the order of names.  Each is a rule that the charter, or
    a protocol in it, really breaks.  Not every broken rule is named: the
    compiler stops at the first one it finds.  A protocol that breaks a rule
    of section 5 gets the name that a loader gives the same protocol.  The
    answer holds no sentence and no place; :func:`compile_charter` raises
    those, for a person."""
    try:
        compile_charter(source, library)
    except CharterError as refused:
        return {"charter": REFUSED, "rules": sorted_names(refused.rules)}
    return {"charter": ACCEPTED}


def compile_module(
    module: Module,
    library: Sequence[Module] | None = None,
    *,
    source: str | None = None,
) -> dict[str, Protocol]:
    """Compile an already parsed module."""
    return Compiler(module, library, source=source).compile_all()


def library_from_sources(*sources: str) -> list[Module]:
    """Parse several charter sources into a library for ``include``."""
    return [parse_charter(source) for source in sources]


def load_charter_file(
    path: str | Path,
    name: str | None = None,
    library: Sequence[Module] | None = None,
) -> Protocol:
    """Load one protocol from a ``.charter`` file.

    A file declaring several protocols needs *name*; a file declaring one
    returns that one.  Protocols in the same file are available to
    ``include`` without being in *library*.
    """
    source = Path(path).read_text(encoding="utf-8")
    module = parse_charter(source)
    compiler = Compiler(module, library, source=source)
    if name is None:
        if len(module.protocols) != 1:
            names = ", ".join(p.name for p in module.protocols) or "none"
            # The caller's mistake, not the charter's: no rule is broken.
            raise ValueError(f"{path} declares {len(module.protocols)} protocols ({names}); pass name=")
        name = module.protocols[0].name
    return compiler.compile(name)


def load_protocol_file(path: str | Path) -> Protocol:
    """The protocol of a ``.charter`` source file, or of a protocol document
    in any other file.  It lives with the language because it is the one
    function that reads both."""
    path = Path(path)
    if path.suffix == ".charter":
        return load_charter_file(path)
    return ProtocolDocument.from_text(path.read_text(encoding="utf-8")).protocol


__all__ = [
    "CHARTER_RULE",
    "CannotPrint",
    "CharterError",
    "Compiler",
    "Module",
    "ProtocolDecl",
    "Span",
    "check_charter",
    "compile_charter",
    "compile_documents",
    "compile_module",
    "library_from_sources",
    "load_charter_file",
    "load_protocol_file",
    "parse_charter",
    "to_charter",
]
