"""Charters as text: :class:`Charters` parses a charter and compiles it.
"""

from __future__ import annotations

from pathlib import Path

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
    """What compiles a charter.

    A charter is one text and uses only what it declares (the
    specification's section 14.1).  Until 2026-11-30 this class was made
    from the texts of a library, whose declarations a charter could use;
    Richard decided that day that a charter is one text.

        charters = Charters()
        protocols = charters.compile(source)
    """

    compiler: Compiler

    def __init__(self) -> None:
        self.compiler = Compiler()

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
        one."""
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
