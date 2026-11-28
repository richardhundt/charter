"""Agent Interaction Language: the language in which an author writes a
protocol, in a charter.  Part II of the specification.

* :class:`Charters` (:mod:`flint.ail.charters`) is where a caller starts.
  It is made from the texts of a library's charters, or from none, and
  holds one compiler for them::

      charters = Charters()
      protocols = charters.compile(source)

  * ``documents(source)`` makes the protocol document of every protocol in
    a charter, without a verdict.  This is the compiler's product: a body,
    and a head with the hash and with what the charter says that is not
    part of the protocol (instructions, the entries of role types,
    passed-through annotations).
  * ``compile(source)`` gives only the protocols,
    :class:`flint.model.protocol.Protocol`, for a caller that hands them to
    the engine or the verifier.  A protocol is the body and nothing else.
  * ``check(source)`` is the compiler's answer as data: accepted, or refused
    with the rules of the specification that are broken.
  * ``compile_file(path)`` gives one protocol from a ``.charter`` file, and
    ``read_file(path)`` reads a ``.charter`` file through the compiler and
    any other file as a protocol document.
* :class:`Compiler` (:mod:`flint.ail.compiler`) is made from the parsed
  charters of a library and compiles a parsed charter against them.
* :func:`parse_charter` turns source text into a syntax tree.
* :class:`Printer` (:mod:`flint.ail.printer`) prints a protocol, with the
  head of its document, back as charter source.

This package depends on the model and on the protocol document.  Neither of
them depends on it.
"""

from flint.ail.ast import Module, ProtocolDecl
from flint.ail.charters import ACCEPTED, REFUSED, Charters
from flint.ail.compiler import Compiler
from flint.ail.errors import CHARTER_RULE, CannotPrint, CharterError, Span
from flint.ail.grammar import parse_charter
from flint.ail.printer import Printer
from flint.ail.types import Answer

__all__ = [
    "ACCEPTED",
    "CHARTER_RULE",
    "REFUSED",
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
