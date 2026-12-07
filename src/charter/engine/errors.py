"""Engine exception hierarchy.

Exceptions signal invalid caller arguments (for example, a malformed record or
an undeclared role) rather than protocol outcomes. Protocol outcomes such as
``malformed`` and ``refused`` are returned as structured data, never raised.

All exceptions inherit from :class:`ValueError` so callers that do not need
fine-grained handling can catch a single base type.
"""

from __future__ import annotations

from charter.engine.types import Problem, RecordRefused, RoleRefused


class EngineError(ValueError):
    """Base class for all exceptions raised by the engine."""


class InvalidRecord(EngineError):
    """Raised when a record violates the record schema or targets another protocol.

    Covers specification rules ``REC-1``–``REC-4`` and ``REC-15``–``REC-22``.
    Value types inside a record are not checked (``REC-9``): callers store
    values as produced by prior accepted outcomes.

    Attributes:
        rules: Single-element list containing the violated specification rule ID.
    """

    rules: list[str]

    def __init__(self, rule: str, sentence: str) -> None:
        super().__init__(sentence)
        self.rules = [rule]

    def answer(self) -> RecordRefused:
        """Return the structured refusal ``{"record": "refused", "rules": [...]}``."""
        return {"record": "refused", "rules": list(self.rules)}


class InvalidSeed(EngineError):
    """Raised when ``initial_record`` rejects a seed.

    Attributes:
        problems: Structural and type problems found in the seed, using the
            same ``Problem`` shape as a ``malformed`` outcome with paths rooted
            at the seed object.
    """

    problems: list[Problem]

    def __init__(self, problems: list[Problem]) -> None:
        said = []
        for found in problems:
            place = ".".join(str(step) for step in found["at"])
            said.append(found["problem"] if place == "" else f"{found['problem']} at {place}")
        super().__init__("the seed: " + "; ".join(said))
        self.problems = problems


class UnknownRole(EngineError):
    """Raised when ``enabled`` is called with a role not declared by the protocol.

    Violates specification rule ``TPL-1``.

    Attributes:
        rules: Single-element list ``["TPL-1"]``.
    """

    rules: list[str]

    def __init__(self, sentence: str) -> None:
        super().__init__(sentence)
        self.rules = ["TPL-1"]

    def answer(self) -> RoleRefused:
        """Return the structured refusal ``{"role": "refused", "rules": ["TPL-1"]}``."""
        return {"role": "refused", "rules": list(self.rules)}


class InvalidOutcome(EngineError):
    """Raised when ``apply`` or ``sent_message`` receives a malformed outcome."""


class InvalidTemplate(EngineError):
    """Raised when ``fill`` receives a malformed message template."""


class InvalidValues(EngineError):
    """Raised when ``fill`` receives a non-mapping ``values`` argument."""


__all__ = [
    "EngineError", "InvalidOutcome", "InvalidRecord", "InvalidSeed", "InvalidTemplate", "InvalidValues", "UnknownRole",
]
