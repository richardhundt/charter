"""What refuses a charter.

A refusal names the rule of the specification that is broken, as the
refusal of a protocol document does (:class:`flint.model.models.RuleBroken`).
Where the place in the text is known, it holds a :class:`Span` into the
charter, so that a tool can point at the line.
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


CHARTER_RULE = "CONF-8"
"""The rule that a refusal names when the text is not a charter: its syntax,
its types, its declarations and its composition.  The sections of the
specification that define a charter (14 and 15) are not written.  Such a
check gets a rule of its own when its section is written."""


class CannotPrint(ValueError):
    """A protocol that the language has no way to write, which the printer
    refuses.  It is not a refusal of a charter and names no rule."""


class CharterError(Exception):
    """A charter that the compiler refuses.

    ``rules`` names the rule of the specification that is broken, by its
    identifier, as a list of one.  For a protocol that breaks a rule of
    section 5 it is that rule, the one a loader names for the same protocol.
    For text that is not a charter it is :data:`CHARTER_RULE`.

    ``message`` is a sentence for a person, and ``span`` is the place in the
    text.  Neither is part of an answer that is compared.
    """

    rules: list[str]
    message: str
    span: Span | None
    source: str | None
    """The text that ``span`` is a place in."""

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
        """Return the same error with *source* attached for positions."""
        return CharterError(self.rules[0], self.message, self.span, source)
