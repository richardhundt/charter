"""What the engine raises.

An error is not an outcome.  An outcome is the engine's answer to a
transaction (``malformed``, ``refused`` and the others are outcomes, and
they are data).  An error says that a method was handed something that is
not what it takes: a record that is not a record of this protocol, a role
that the protocol does not have.  The caller handed it in, and the caller
has to correct it.

Every error here is a ``ValueError``, so a caller that does not tell them
apart can catch that.
"""

from __future__ import annotations

from flint.engine.types import Problem, RecordRefused, RoleRefused


class EngineError(ValueError):
    """The base of every error that the engine raises."""


class UnusableProtocol(EngineError):
    """A protocol that an engine cannot be made from: it breaks key
    integrity.  A protocol that a verifier has shown safe does not."""


class InvalidRecord(EngineError):
    """A record whose form is wrong, or that is of another protocol: it
    breaks one of the rules ``REC-1`` to ``REC-8`` of the specification.

    ``rules`` names the rule that is broken, by its identifier, as a list
    of one.  The text is a sentence for a person and is not part of any
    answer that is compared.  :meth:`answer` is the engine's answer for
    such a record, as data: every engine refuses it, and none gives an
    outcome for it.

    The values inside a record are not looked at (``REC-9``): they are the
    caller's to keep as the engine made them."""

    rules: list[str]

    def __init__(self, rule: str, sentence: str) -> None:
        super().__init__(sentence)
        self.rules = [rule]

    def answer(self) -> RecordRefused:
        """``{"record": "refused", "rules": [...]}``."""
        return {"record": "refused", "rules": list(self.rules)}


class InvalidSeed(EngineError):
    """A seed that ``initial_record`` refuses.  ``problems`` lists everything
    wrong with it, each in the form of a problem of a ``malformed`` outcome,
    with its place counted from the top of the seed.  The message is for a
    person and is not part of any answer that is compared."""

    problems: list[Problem]

    def __init__(self, problems: list[Problem]) -> None:
        said = []
        for found in problems:
            place = ".".join(str(step) for step in found["at"])
            said.append(found["problem"] if place == "" else f"{found['problem']} at {place}")
        super().__init__("the seed: " + "; ".join(said))
        self.problems = problems


class UnknownRole(EngineError):
    """A role that the protocol does not have, handed to ``enabled``: it
    breaks the rule ``TPL-1`` of the specification.  :meth:`answer` is the
    engine's answer for it, as data."""

    rules: list[str]

    def __init__(self, sentence: str) -> None:
        super().__init__(sentence)
        self.rules = ["TPL-1"]

    def answer(self) -> RoleRefused:
        """``{"role": "refused", "rules": ["TPL-1"]}``."""
        return {"role": "refused", "rules": list(self.rules)}


class InvalidOutcome(EngineError):
    """An outcome whose form is wrong, handed to ``apply``."""


class InvalidTemplate(EngineError):
    """A message template whose form is wrong, handed to ``fill``."""


class InvalidValues(EngineError):
    """Values to supply that are not an object, handed to ``fill``."""


__all__ = [
    "EngineError", "InvalidOutcome", "InvalidRecord", "InvalidSeed", "InvalidTemplate", "InvalidValues", "UnknownRole",
    "UnusableProtocol",
]
