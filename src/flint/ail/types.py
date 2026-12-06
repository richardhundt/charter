"""``TypedDict`` definitions for AIL compiler responses."""

from __future__ import annotations

from typing import NotRequired, TypedDict


class Answer(TypedDict):
    """Structured compiler conformance response: ``{"charter": "accepted"}``
    or ``{"charter": "refused", "rules": [...]}``."""

    charter: str
    rules: NotRequired[list[str]]


__all__ = ["Answer"]
