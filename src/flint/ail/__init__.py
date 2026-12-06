"""Agent Interaction Language (AIL) front end for protocol charters (spec Part II).

Entry points and components:
    - :class:`Charters` (:mod:`flint.ail.charters`): High-level facade for
      compiling self-contained charter texts::

          charters = Charters()
          protocols = charters.compile(source)

      - ``documents(source)``: Compiles every protocol in ``source`` into a
        protocol document (canonical body plus unverified head containing body
        hash, message instructions, role-type entries, and pass-through
        annotations).
      - ``compile(source)``: Returns compiled :class:`~flint.model.protocol.Protocol`
        instances (body semantics only) for direct use by the engine or verifier.
      - ``check(source)``: Returns structured compiler conformance output
        (accepted, or refused with violated specification rule IDs).
      - ``compile_file(path)`` / ``read_file(path)``: File helpers for
        ``.charter`` sources and serialized protocol documents.
    - :class:`Compiler` (:mod:`flint.ail.compiler`): Lowers a parsed charter
      AST into protocols and protocol documents.
    - :func:`parse_charter` (:mod:`flint.ail.grammar`): Parses charter source
      text into a :class:`Module` AST.
    - :class:`Printer` (:mod:`flint.ail.printer`): Formats a protocol and its
      document head back into charter source text.

This package depends on :mod:`flint.model` and :mod:`flint.document`, never the
reverse.
"""

from flint.ail.ast import Module, ProtocolDecl
from flint.ail.charters import ACCEPTED, REFUSED, Charters
from flint.ail.compiler import Compiler
from flint.ail.errors import SYNTAX_RULE, CannotPrint, CharterError, Span
from flint.ail.grammar import parse_charter
from flint.ail.printer import Printer
from flint.ail.types import Answer

__all__ = [
    "ACCEPTED",
    "REFUSED",
    "SYNTAX_RULE",
    "Answer",
    "CannotPrint",
    "CharterError",
    "Charters",
    "Compiler",
    "Module",
    "Printer",
    "ProtocolDecl",
    "Span",
    "parse_charter",
]
