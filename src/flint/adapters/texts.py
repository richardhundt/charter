"""Sentences for a person: what a problem of a ``malformed`` outcome says.

The engine reports what is wrong with a transaction as data: which problem it is and the
place (``flint.engine``, ``malformed``).  This adapter writes one sentence
for one problem.  A sentence is for a person to read.  It is not part of
any answer that is compared, so its wording can change, and another
implementation can word it in its own way.

A sentence spells a type as a charter does, so this adapter imports the
printer of the language.  The engine does not: that is why the sentences
are here.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from flint.ail.printer import describe_type
from flint.engine import ANOTHER_PROTOCOL, MISSING, NOT_EXPECTED, UNKNOWN_MESSAGE, WRONG_TYPE
from flint.model.models import ListType, OptionalType, ParamType, StructType
from flint.model.protocol import Protocol


def place_text(at: list[Any]) -> str:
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


def _value_at(transaction: Any, at: list[Any]) -> Any:
    """The value at the place *at* in *transaction*.  The engine reported a
    problem there, so every step but the last leads to an object or a list."""
    value = transaction
    for step in at:
        value = value[step]
    return value


def _type_at(protocol: Protocol, at: list[Any]) -> ParamType:
    """The declared type that belongs at the place *at*, which is under
    ``keys`` or ``out``: the type of the parameter that the second step
    names, and from there the type of a list's item for each position and
    of a struct's field for each name."""
    t = protocol.parameter(at[1]).datatype
    for step in at[2:]:
        while isinstance(t, OptionalType):
            t = t.inner
        if isinstance(t, ListType):
            t = t.item
        elif isinstance(t, StructType):
            for f in t.fields:
                if f.name == step:
                    t = f.type
                    break
    return t


def problem_text(protocol: Protocol, transaction: Any, problem: Mapping[str, Any]) -> str:
    """One sentence for *problem*, a problem that the engine reported for
    *transaction* under *protocol*."""
    name, at = problem["problem"], list(problem["at"])
    if name == ANOTHER_PROTOCOL:
        return (
            f"the transaction is for protocol {_shown(transaction['protocol'])}, "
            f"and this is protocol '{protocol.name}' ({protocol.content_hash})"
        )
    if name == UNKNOWN_MESSAGE:
        return f"{_shown(transaction['message'])} is not a message of protocol '{protocol.name}'"
    if name == MISSING:
        if len(at) == 1:
            return f"the transaction has no '{at[0]}'"
        if len(at) == 2:
            return f"{at[0]}: a value for '{at[1]}' is required"
        return f"{place_text(at[:-1])}: the field '{at[-1]}' is missing"
    if name == NOT_EXPECTED:
        if len(at) == 1:
            return f"'{at[0]}' is not a member of a transaction"
        if len(at) == 2 and at[0] == "keys":
            return f"keys: '{at[1]}' is not a key that '{transaction['message']}' reads"
        if len(at) == 2:
            return f"out: '{at[1]}' is not something that '{transaction['message']}' produces"
        return f"{place_text(at[:-1])}: '{at[-1]}' is not a field of the struct"
    if name == WRONG_TYPE:
        if len(at) == 0:
            return f"a transaction is an object, not {_shown(transaction)}"
        value = _value_at(transaction, at)
        if len(at) == 1:
            return f"'{at[0]}' is an object, not {_shown(value)}"
        return f"{place_text(at)}: {_shown(value)} is not of type '{describe_type(_type_at(protocol, at))}'"
    raise ValueError(f"{name!r} is not a problem the engine reports")


def problem_texts(protocol: Protocol, transaction: Any, outcome: Mapping[str, Any]) -> list[str]:
    """One sentence for each problem of the ``malformed`` outcome *outcome*,
    in the order of its list."""
    return [problem_text(protocol, transaction, problem) for problem in outcome["problems"]]


__all__ = ["place_text", "problem_text", "problem_texts"]
