"""Agent Interaction Language: the language in which an author writes a
protocol, in a charter.  Part II of the specification.

* :func:`parse_charter` turns source text into a syntax tree.
* :func:`compile_charter` parses and lowers every protocol in a source to
  :class:`flint.model.models.Protocol`, the model the engine runs.
* :func:`load_charter_file` loads one protocol from a ``.charter`` file.
* :func:`to_charter` prints a protocol back as charter source.
* :func:`load_protocol_file` reads a ``.charter`` file through the compiler
  and any other file as a protocol document.

This package depends on the model and on the protocol document.  Neither of
them depends on it.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flint.document import load_protocol_document
from flint.model.models import Protocol
from flint.ail.ast import Module, ProtocolDecl
from flint.ail.compiler import Compiler
from flint.ail.errors import CharterError, Span
from flint.ail.grammar import parse_charter
from flint.ail.printer import to_charter


def compile_charter(
    source: str,
    library: Sequence[Module] | None = None,
) -> dict[str, Protocol]:
    """Parse and compile every protocol declared in *source*, by name."""
    module = parse_charter(source)
    compiler = Compiler(module, library, source=source)
    return compiler.compile_all()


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
            raise CharterError(
                "UnknownProtocol",
                f"{path} declares {len(module.protocols)} protocols ({names}); pass name=",
            )
        name = module.protocols[0].name
    return compiler.compile(name)


def load_protocol_file(path: str | Path) -> Protocol:
    """The protocol of a ``.charter`` source file, or of a protocol document
    in any other file.  It lives with the language because it is the one
    function that reads both."""
    path = Path(path)
    if path.suffix == ".charter":
        return load_charter_file(path)
    return load_protocol_document(path.read_text(encoding="utf-8"))


__all__ = [
    "CharterError",
    "Compiler",
    "Module",
    "ProtocolDecl",
    "Span",
    "compile_charter",
    "compile_module",
    "library_from_sources",
    "load_charter_file",
    "load_protocol_file",
    "parse_charter",
    "to_charter",
]
