"""Sentences for a person: what a problem of a ``malformed`` outcome says.

The engine reports what is wrong with a transaction as data: which problem it is and the
place (``flint.engine``, ``malformed``).  :class:`Diagnostics` writes one
sentence for each problem.  A sentence is for a person to read.  It is not
part of any answer that is compared, so its wording can change, and another
implementation can word it in its own way.

A sentence spells a type as a charter does, so this adapter imports the
printer of the language.  The engine does not: that is why the sentences
are here.
"""

from __future__ import annotations

import json
from typing import Any

from flint.ail.printer import describe_type
from flint import engine
from flint.engine.types import Malformed, Problem
from flint.model.models import ListType, OptionalType, ParamType, StructType
from flint.model.protocol import Protocol

Place = list[Any]
"""The place of a problem: a list of steps from the top of the transaction,
a string for a member of an object, a whole number for a position in a
list."""


def place_text(at: Place) -> str:
    """The place *at* in words: ``["out", "tags", 1]`` is ``out.tags[1]``,
    and the empty place is ``the transaction``.  For reading only: a name
    with a dot in it reads like two steps."""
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
    """*value* as JSON text; a value that is not JSON as the host shows it."""
    return json.dumps(value, ensure_ascii=False, default=repr)


class Diagnostics:
    """What is wrong with one transaction, in sentences for a person.

    It holds the three things that every sentence is written from: the
    protocol, the transaction as the sender handed it in, and the
    ``malformed`` outcome that the engine gave for it.
    """

    protocol: Protocol
    transaction: Any
    """The transaction as it was handed in.  Its form is wrong, so it can be
    any JSON value."""
    outcome: Malformed

    def __init__(self, protocol: Protocol, transaction: Any, outcome: Malformed) -> None:
        self.protocol = protocol
        self.transaction = transaction
        self.outcome = outcome

    def sentences(self) -> list[str]:
        """One sentence for each problem of the outcome, in the order of its
        list."""
        return [self.sentence(problem) for problem in self.outcome["problems"]]

    def sentence(self, problem: Problem) -> str:
        """One sentence for *problem*, a problem that the engine reported for
        the transaction."""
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
        """The value at the place *at* in the transaction.  The engine
        reported a problem there, so every step but the last leads to an
        object or a list."""
        value = self.transaction
        for step in at:
            value = value[step]
        return value

    def _type_at(self, at: Place) -> ParamType:
        """The declared type that belongs at the place *at*, which is under
        ``keys`` or ``out``: the type of the parameter that the second step
        names, and from there the type of a list's item for each position
        and of a struct's field for each name."""
        declared = self.protocol.parameter(at[1]).datatype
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
                    pass    # a scalar, a reference or an enumeration has nothing under it
        return declared


__all__ = ["Diagnostics", "place_text"]
