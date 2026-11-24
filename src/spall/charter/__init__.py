"""Charter: the typed surface language for BSPL protocols (spec v0.3).

* :func:`parse_charter` turns source text into a syntax tree.
* :func:`compile_charter` parses and lowers every protocol in a source to
  :class:`spall.models.Protocol`, the model the engine runs.
* :func:`load_charter_file` loads one protocol from a ``.charter`` file.
* :func:`to_charter` prints a protocol back as charter source.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from ..models import Protocol
from .ast import Module, ProtocolDecl
from .compiler import Compiler
from .errors import CharterError, Span
from .grammar import parse_charter
from .printer import to_charter


def compile_charter(
    source: str,
    library: Sequence[Module] | None = None,
    *,
    allow_extensions: bool = False,
) -> dict[str, Protocol]:
    """Parse and compile every protocol declared in *source*, by name."""
    module = parse_charter(source)
    compiler = Compiler(module, library, source=source, allow_extensions=allow_extensions)
    return compiler.compile_all()


def compile_module(
    module: Module,
    library: Sequence[Module] | None = None,
    *,
    source: str | None = None,
    allow_extensions: bool = False,
) -> dict[str, Protocol]:
    """Compile an already parsed module."""
    return Compiler(module, library, source=source, allow_extensions=allow_extensions).compile_all()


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
    source = Path(path).read_text()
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
    "parse_charter",
    "to_charter",
]
