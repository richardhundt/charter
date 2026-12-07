"""Source spans and exception types for AIL parsing, compilation, and printing.

Compilation failures report a specification rule ID (paralleling
:class:`charter.model.models.RuleBroken`) and, when available, a character
:class:`Span` into the charter source for diagnostic pinpointing.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    """Half-open character range ``[start, end)`` into a source text."""

    start: int
    end: int

    def line_col(self, source: str) -> tuple[int, int]:
        """1-based (line, column) of ``start`` within *source*."""
        line = source.count("\n", 0, self.start) + 1
        col = self.start - (source.rfind("\n", 0, self.start) + 1) + 1
        return line, col


SYNTAX_RULE = "CHA-1"
"""Rule ID reported when charter source text fails to parse against the
grammar in specification Appendix B."""


class CannotPrint(ValueError):
    """Raised by :class:`~charter.ail.printer.Printer` when a protocol cannot be
    represented in charter surface syntax (not a charter rule violation)."""


class CharterError(Exception):
    """Exception raised when a charter fails parsing or compilation.

    Attributes:
        rules: Single-element list containing the violated specification rule
            ID — a section 5 protocol rule (matching loader output), a section
            14 charter rule (``CHA-*``), or :data:`SYNTAX_RULE` (``CHA-1``).
        message: Human-readable diagnostic prose (excluded from conformance
            comparisons).
        span: Optional half-open character span in ``source`` (excluded from
            conformance comparisons).
        source: Source text that ``span`` indexes into, if attached.
    """

    rules: list[str]
    message: str
    span: Span | None
    source: str | None
    """Charter source text referenced by ``span``."""

    def __init__(
        self,
        rule: str,
        message: str,
        span: Span | None = None,
        source: str | None = None,
    ) -> None:
        self.rules = [rule]
        self.message = message
        self.span = span
        self.source = source
        super().__init__(self._format())

    def _format(self) -> str:
        if self.span is not None and self.source is not None:
            line, col = self.span.line_col(self.source)
            return f"{self.rules[0]} at line {line}, column {col}: {self.message}"
        return f"{self.rules[0]}: {self.message}"

    def with_source(self, source: str) -> CharterError:
        """Return a copy of this error with ``source`` attached for line/column formatting."""
        return CharterError(self.rules[0], self.message, self.span, source)
