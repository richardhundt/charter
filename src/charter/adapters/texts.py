"""Human-readable diagnostic formatting for ``malformed`` engine outcomes.

The engine reports transaction errors as structured problem records pairing a
problem code with a path (:mod:`charter.engine`, ``malformed``).
:class:`Diagnostics` renders each problem as a prose sentence for display to
end users. Wording is purely presentational and excluded from cross-engine
wire equivalence, so implementations are free to phrase diagnostics differently.

Because type formatting uses charter surface syntax via
:func:`charter.ail.printer.describe_type`, this logic lives in an adapter so the
core engine has no dependency on the language printer.
"""

from __future__ import annotations

import json
from typing import Any

from charter.ail.printer import describe_type
from charter import engine
from charter.engine.types import Malformed, Problem
from charter.model.models import ListType, OptionalType, ParamType, StructType
from charter.model.protocol import Protocol

Place = list[Any]
"""Path from the transaction root to a problem site: string keys for object
members and integer indices for list elements."""


def place_text(at: Place) -> str:
    """Format a problem path for human display.

    For example, ``["out", "tags", 1]`` formats as ``out.tags[1]``, and ``[]``
    formats as ``the transaction``. Intended for display only; field names
    containing dots are not escaped.

    Args:
        at: Path segments from the transaction root.

    Returns:
        Formatted path string.
    """
    if len(at) == 0:
        return "the transaction"
    text = ""
    for step in at:
        if isinstance(step, int) and not isinstance(step, bool):
            text += f"[{step}]"
        elif text == "":
            text = str(step)
        else:
            text += "." + str(step)
    return text


def _shown(value: Any) -> str:
    """Serialize ``value`` as JSON text, falling back to ``repr`` for non-JSON values."""
    return json.dumps(value, ensure_ascii=False, default=repr)


class Diagnostics:
    """Formatter turning a ``malformed`` engine outcome into diagnostic sentences.

    Attributes:
        protocol: Protocol against which the transaction was validated.
        transaction: Raw transaction input as submitted (may be any JSON value
            because validation failed).
        outcome: ``malformed`` decision returned by the engine.
    """

    protocol: Protocol
    transaction: Any
    """Raw submitted transaction (may be any JSON value since it is malformed)."""
    outcome: Malformed

    def __init__(self, protocol: Protocol, transaction: Any, outcome: Malformed) -> None:
        self.protocol = protocol
        self.transaction = transaction
        self.outcome = outcome

    def sentences(self) -> list[str]:
        """Format every problem in ``self.outcome["problems"]``, preserving order."""
        return [self.sentence(problem) for problem in self.outcome["problems"]]

    def sentence(self, problem: Problem) -> str:
        """Render a single structured engine ``problem`` as a diagnostic sentence.

        Args:
            problem: Problem entry from a ``malformed`` outcome.

        Returns:
            Human-readable description of the problem.

        Raises:
            ValueError: If the problem code is unrecognized or its path is
                invalid for that code.
        """
        at = list(problem["at"])
        match problem["problem"]:
            case engine.ANOTHER_PROTOCOL:
                return (
                    f"the transaction is for protocol {_shown(self.transaction['protocol'])}, "
                    f"and this is protocol '{self.protocol.name}' ({self.protocol.content_hash})"
                )
            case engine.UNKNOWN_MESSAGE:
                return f"{_shown(self.transaction['message'])} is not a message of protocol '{self.protocol.name}'"
            case engine.MISSING:
                return self._missing(at)
            case engine.NOT_EXPECTED:
                return self._not_expected(at)
            case engine.WRONG_TYPE:
                return self._wrong_type(at)
            case unknown:
                raise ValueError(f"{unknown!r} is not a problem the engine reports")

    def _missing(self, at: Place) -> str:
        match at:
            case [member]:
                return f"the transaction has no '{member}'"
            case [member, name]:
                return f"{member}: a value for '{name}' is required"
            case [*struct, field]:
                return f"{place_text(struct)}: the field '{field}' is missing"
        raise ValueError(f"something is missing at no place: {at!r}")

    def _not_expected(self, at: Place) -> str:
        match at:
            case [member]:
                return f"'{member}' is not a member of a transaction"
            case ["keys", name]:
                return f"keys: '{name}' is not a key that '{self.transaction['message']}' reads"
            case [_, name]:
                return f"out: '{name}' is not something that '{self.transaction['message']}' produces"
            case [*struct, field]:
                return f"{place_text(struct)}: '{field}' is not a field of the struct"
        raise ValueError(f"something is not expected at no place: {at!r}")

    def _wrong_type(self, at: Place) -> str:
        match at:
            case []:
                return f"a transaction is an object, not {_shown(self.transaction)}"
            case [member]:
                return f"'{member}' is an object, not {_shown(self._value_at(at))}"
            case _:
                declared = describe_type(self._type_at(at))
                return f"{place_text(at)}: {_shown(self._value_at(at))} is not of type '{declared}'"

    def _value_at(self, at: Place) -> Any:
        """Traverse ``self.transaction`` along ``at`` and return the target value.

        Because the engine reported a problem at ``at``, every prefix step is
        guaranteed to index into a mapping or sequence.
        """
        value = self.transaction
        for step in at:
            value = value[step]
        return value

    def _type_at(self, at: Place) -> ParamType:
        """Resolve the declared :class:`ParamType` expected at path ``at``.

        Assumes ``at`` is rooted under ``keys`` or ``out``: ``at[1]`` names the
        protocol parameter, and subsequent steps descend through list items and
        struct fields (unwrapping optional wrappers along the way).
        """
        declared = self.protocol.parameter(at[1]).type
        for step in at[2:]:
            while isinstance(declared, OptionalType):
                declared = declared.inner
            match declared:
                case ListType(item=item):
                    declared = item
                case StructType(fields=fields):
                    for struct_field in fields:
                        if struct_field.name == step:
                            declared = struct_field.type
                            break
                case _:
                    pass    # Scalars, refs, and enums have no child structure.
        return declared


__all__ = ["Diagnostics", "place_text"]
