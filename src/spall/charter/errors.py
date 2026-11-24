"""Charter compiler errors.

Every error carries a spec section 27 code and, where the source position is
known, a :class:`Span` into the charter text so tools can point at the line.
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


class CharterError(Exception):
    """A charter source could not be parsed or compiled.

    ``code`` is one of the error names in spec section 27 (``ParseError``,
    ``UnknownRole`` and so on) or ``UnsupportedExtension`` for an extension
    block a core compiler does not implement.
    """

    def __init__(
        self,
        code: str,
        message: str,
        span: Span | None = None,
        source: str | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.span = span
        self.source = source
        super().__init__(self._format())

    def _format(self) -> str:
        if self.span is not None and self.source is not None:
            line, col = self.span.line_col(self.source)
            return f"{self.code} at line {line}, column {col}: {self.message}"
        return f"{self.code}: {self.message}"

    def with_source(self, source: str) -> CharterError:
        """Return the same error with *source* attached for positions."""
        return CharterError(self.code, self.message, self.span, source)
