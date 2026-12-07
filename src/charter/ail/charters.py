"""High-level charter compilation facade (:class:`Charters`)."""

from __future__ import annotations

from pathlib import Path

from charter.ail.compiler import Compiler
from charter.ail.errors import CharterError
from charter.ail.grammar import parse_charter
from charter.ail.types import Answer
from charter.protocol import Document, ProtocolDocument
from charter.model.names import sorted_names
from charter.model.protocol import Protocol

ACCEPTED = "accepted"
REFUSED = "refused"


class Charters:
    """Facade for parsing, compiling, and validating AIL charters.

    Each charter is a self-contained single source text and may reference only
    its own declarations (spec section 14.1)::

        charters = Charters()
        protocols = charters.compile(source)

    Attributes:
        compiler: Underlying :class:`Compiler` instance.
    """

    compiler: Compiler

    def __init__(self) -> None:
        self.compiler = Compiler()

    def compile(self, source: str) -> dict[str, Protocol]:
        """Parse and compile every protocol declared in ``source``.

        Returns canonical :class:`Protocol` models (body semantics only); use
        :meth:`documents` to retain head metadata.

        Args:
            source: Charter source text.

        Returns:
            Mapping from protocol name to compiled :class:`Protocol`.

        Raises:
            CharterError: On syntax or semantic violations.
        """
        return self.compiler.compile(parse_charter(source), source)

    def documents(self, source: str) -> dict[str, Document]:
        """Parse and compile every protocol in ``source`` into a protocol document.

        Produced documents carry no verdicts; attach verdicts via
        :meth:`charter.protocol.ProtocolDocument.with_verdict`.

        Args:
            source: Charter source text.

        Returns:
            Mapping from protocol name to serialized :class:`Document`.

        Raises:
            CharterError: On syntax or semantic violations.
        """
        return self.compiler.compile_documents(parse_charter(source), source)

    def check(self, source: str) -> Answer:
        """Validate ``source`` and return a structured conformance :class:`Answer`.

        On refusal, ``rules`` lists one or more specification rule IDs actually
        violated by the charter, sorted by name (stopping at the first error).
        Section 5 protocol errors use the same rule IDs reported by a loader.
        Unlike :meth:`compile`, prose diagnostics and spans are omitted.

        Args:
            source: Charter source text.

        Returns:
            ``{"charter": "accepted"}`` or
            ``{"charter": "refused", "rules": [...]}``.
        """
        try:
            self.compile(source)
        except CharterError as refused:
            return {"charter": REFUSED, "rules": sorted_names(refused.rules)}
        return {"charter": ACCEPTED}

    def compile_file(self, path: str | Path, name: str | None = None) -> Protocol:
        """Compile a single protocol from a ``.charter`` file.

        Args:
            path: Filesystem path to the ``.charter`` source file.
            name: Protocol name to compile. Optional if the file declares
                exactly one protocol; required otherwise.

        Returns:
            Compiled :class:`Protocol`.

        Raises:
            ValueError: If ``name`` is omitted and the file declares zero or
                multiple protocols.
            CharterError: On syntax or semantic violations.
        """
        source = Path(path).read_text(encoding="utf-8")
        module = parse_charter(source)
        if name is None:
            if len(module.protocols) != 1:
                names = ", ".join(p.name for p in module.protocols) or "none"
                # Caller invocation error rather than a charter rule violation.
                raise ValueError(f"{path} declares {len(module.protocols)} protocols ({names}); pass name=")
            name = module.protocols[0].name
        return self.compiler.compile_one(module, name, source)

    def read_file(self, path: str | Path) -> Protocol:
        """Load a :class:`Protocol` from either a ``.charter`` source file or a
        JSON protocol document file.

        Does not require a safety verdict for document files; use
        :func:`charter.protocol.load_text` when verdict verification is required.

        Args:
            path: Path to a ``.charter`` file (compiled) or JSON document file
                (parsed via :meth:`ProtocolDocument.from_text`).

        Returns:
            The extracted :class:`Protocol`.
        """
        path = Path(path)
        if path.suffix == ".charter":
            return self.compile_file(path)
        return ProtocolDocument.from_text(path.read_text(encoding="utf-8")).protocol


__all__ = ["ACCEPTED", "REFUSED", "Charters"]
