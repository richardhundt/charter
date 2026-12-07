"""Agent Interaction Language (AIL) front end for protocol charters (spec Part II).

Entry points and components:
    - :class:`Charters` (:mod:`charter.ail.charters`): High-level facade for
      compiling self-contained charter texts::

          charters = Charters()
          protocols = charters.compile(source)

      - ``documents(source)``: Compiles every protocol in ``source`` into a
        protocol document (canonical body plus unverified head containing body
        hash, message instructions, role-type entries, and pass-through
        annotations).
      - ``compile(source)``: Returns compiled :class:`~charter.model.protocol.Protocol`
        instances (body semantics only) for direct use by the engine or verifier.
      - ``check(source)``: Returns structured compiler conformance output
        (accepted, or refused with violated specification rule IDs).
      - ``compile_file(path)`` / ``read_file(path)``: File helpers for
        ``.charter`` sources and serialized protocol documents.
    - :class:`Compiler` (:mod:`charter.ail.compiler`): Lowers a parsed charter
      AST into protocols and protocol documents.
    - :func:`parse_charter` (:mod:`charter.ail.grammar`): Parses charter source
      text into a :class:`Module` AST.
    - :class:`Printer` (:mod:`charter.ail.printer`): Formats a protocol and its
      document head back into charter source text.

This package depends on :mod:`charter.model` and :mod:`charter.protocol`, never the
reverse.
"""

from charter.ail.ast import Module, ProtocolDecl
from charter.ail.charters import ACCEPTED, REFUSED, Charters
from charter.ail.compiler import Compiler
from charter.ail.errors import SYNTAX_RULE, CannotPrint, CharterError, Span
from charter.ail.grammar import parse_charter
from charter.ail.printer import Printer
from charter.ail.types import Answer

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
