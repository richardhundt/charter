"""Charters as text: :class:`Charters` parses them and compiles them against a
library.
"""

from __future__ import annotations

from pathlib import Path

from flint.ail.ast import Module
from flint.ail.compiler import Compiler
from flint.ail.errors import CharterError
from flint.ail.grammar import parse_charter
from flint.ail.types import Answer
from flint.document import Document, ProtocolDocument
from flint.model.names import sorted_names
from flint.model.protocol import Protocol

ACCEPTED = "accepted"
REFUSED = "refused"


class Charters:
    """The charters of a library, and what compiles a charter against them.

    It is made from the texts of the library's charters, which it parses,
    and holds one compiler for them.  A fault in the library is refused when
    it is made.  With no text, the library is empty, and a charter is
    compiled by itself.

        charters = Charters(common_types, review_protocol)
        protocols = charters.compile(source)
    """

    library: list[Module]
    """The charters of the library, parsed."""
    compiler: Compiler

    def __init__(self, *library: str) -> None:
        self.library = [parse_charter(source) for source in library]
        self.compiler = Compiler(self.library)

    def compile(self, source: str) -> dict[str, Protocol]:
        """Every protocol that the charter *source* declares, by name: the
        protocols alone, each the body of its document and nothing else
        (:meth:`documents` gives the documents)."""
        return self.compiler.compile(parse_charter(source), source)

    def documents(self, source: str) -> dict[str, Document]:
        """The protocol document of every protocol that *source* declares, by
        name: the compiler's product.  A document has no verdict;
        :meth:`flint.document.ProtocolDocument.with_verdict` adds one."""
        return self.compiler.compile_documents(parse_charter(source), source)

    def check(self, source: str) -> Answer:
        """The answer of the compiler to the charter *source*, as data.

        ``rules`` names one or more rules of the specification, each by its
        identifier, in the order of names.  Each is a rule that the charter,
        or a protocol in it, really breaks.  Not every broken rule is named:
        the compiler stops at the first one it finds.  A protocol that
        breaks a rule of section 5 gets the name that a loader gives the
        same protocol.  The answer holds no sentence and no place;
        :meth:`compile` raises those, for a person."""
        try:
            self.compile(source)
        except CharterError as refused:
            return {"charter": REFUSED, "rules": sorted_names(refused.rules)}
        return {"charter": ACCEPTED}

    def compile_file(self, path: str | Path, name: str | None = None) -> Protocol:
        """One protocol from a ``.charter`` file.  A file that declares
        several protocols needs *name*; a file that declares one gives that
        one.  The protocols of the same file are available to ``include``
        without being in the library."""
        source = Path(path).read_text(encoding="utf-8")
        module = parse_charter(source)
        if name is None:
            if len(module.protocols) != 1:
                names = ", ".join(p.name for p in module.protocols) or "none"
                # The caller's mistake, not the charter's: no rule is broken.
                raise ValueError(f"{path} declares {len(module.protocols)} protocols ({names}); pass name=")
            name = module.protocols[0].name
        return self.compiler.compile_one(module, name, source)

    def read_file(self, path: str | Path) -> Protocol:
        """The protocol of a ``.charter`` file, compiled, or of a protocol
        document in any other file, read.  No verdict is asked for: the
        loader of :mod:`flint.document` asks for one."""
        path = Path(path)
        if path.suffix == ".charter":
            return self.compile_file(path)
        return ProtocolDocument.from_text(path.read_text(encoding="utf-8")).protocol


__all__ = ["ACCEPTED", "REFUSED", "Charters"]
