"""The forms of the language package, as typed dictionaries."""

from __future__ import annotations

from typing import NotRequired, TypedDict


class Answer(TypedDict):
    """The answer of a compiler to a charter: ``{"charter": "accepted"}``,
    or ``{"charter": "refused", "rules": [...]}``."""

    charter: str
    rules: NotRequired[list[str]]


__all__ = ["Answer"]
