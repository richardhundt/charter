"""Key integrity: messages that share a non-key parameter share its key
(the specification's section 5.5; LoST III-C).  The verifier reports it
(:mod:`flint.verifier.verify`), and the safety verdicts under LoST
(:func:`flint.verifier.search.verdicts`) check it first, since the number of
rounds assumes it.  It reads the model only.  The engine has its own check
and does not use this one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from flint.model.names import sorted_names
from flint.model.models import Adornment
from flint.model.protocol import Protocol


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Violation:
    """A protocol verification violation."""

    check: str
    severity: Severity
    message: str
    context: dict[str, Any] = field(default_factory=dict)


def check_key_integrity(protocol: Protocol) -> list[Violation]:
    """Messages that share a non-key parameter share its key.

    LoST, section III-C: "if two constituent message schemas (or protocols)
    of a protocol share a nonkey parameter, the constituent schemas also
    share the key of the nonkey parameter".  A message's keys are the keys
    it carries, taken (``in``) or minted (``out``).

    - **One home.** Every message that binds a non-key parameter ``out``
      has the same keys; they are the parameter's home.  Two producers
      under different keys are reported once per parameter.
    - **Home carried.** Every message that mentions the parameter (``in``,
      ``out`` or ``nil``) carries its home among its keys.

    This is the permissive reading: a message with more keys may mention a
    parameter whose home has fewer, so a message of one round can read a
    value that belongs to the whole task.  A parameter no message binds ``out``
    has no home, and nothing is checked for it.
    """
    carried = _carried_keys(protocol)
    violations: list[Violation] = []
    for parameter in protocol.parameters:
        if parameter.key:
            continue
        mentions = _mentions(protocol, parameter.name)
        homes = _homes(mentions, carried)
        if len(homes) > 1:
            violations.append(_more_than_one_home(parameter.name, homes))
        elif len(homes) == 1:
            violations.extend(_home_not_carried(parameter.name, homes[0], mentions, carried))
    return violations


Mention = tuple[str, Adornment]
"""A message that mentions a parameter, by its name, and the adornment."""

Home = tuple[list[str], list[str]]
"""A set of keys under which a parameter is produced, and the messages that
produce it under them."""


def _carried_keys(protocol: Protocol) -> dict[str, list[str]]:
    """The keys that each message carries, taken or minted, by name."""
    key_names = {parameter.name for parameter in protocol.key_parameters()}
    carried: dict[str, list[str]] = {}
    for message in protocol.messages:
        carried[message.name] = sorted_names(
            adorned.name for adorned in message.parameters if adorned.name in key_names and adorned.adornment != Adornment.NIL
        )
    return carried


def _mentions(protocol: Protocol, parameter: str) -> list[Mention]:
    """Every message that mentions *parameter*, with the adornment, in the
    order of the protocol's messages."""
    mentions: list[Mention] = []
    for message in protocol.messages:
        for adorned in message.parameters:
            if adorned.name == parameter:
                mentions.append((message.name, adorned.adornment))
    return mentions


def _homes(mentions: list[Mention], carried: dict[str, list[str]]) -> list[Home]:
    """Each set of keys that a producer carries, with the producers that
    carry it, in the order of the protocol's messages."""
    homes: list[Home] = []
    for name, adornment in mentions:
        if adornment != Adornment.OUT:
            continue
        placed = False
        for keys, messages in homes:
            if keys == carried[name]:
                messages.append(name)
                placed = True
        if not placed:
            homes.append((carried[name], [name]))
    return homes


def _more_than_one_home(parameter: str, homes: list[Home]) -> Violation:
    """One home: two producers under different keys, reported once."""
    listed = " and ".join(
        f"by {', '.join(repr(m) for m in messages)} under {list(keys)}" for keys, messages in homes
    )
    return Violation(
        check="safety:key_integrity",
        severity=Severity.ERROR,
        message=f"Parameter '{parameter}' is bound out under more than one key: {listed}",
        context={
            "parameter": parameter,
            "homes": [{"keys": list(keys), "messages": messages} for keys, messages in homes],
        },
    )


def _home_not_carried(parameter: str, home: Home, mentions: list[Mention], carried: dict[str, list[str]]) -> list[Violation]:
    """Home carried: a violation for each message that mentions *parameter*
    and does not carry every key of its home."""
    keys, home_messages = home
    violations: list[Violation] = []
    for name, adornment in mentions:
        carries_home = True
        for key in keys:
            if key not in carried[name]:
                carries_home = False
        if carries_home:
            continue
        violations.append(Violation(
            check="safety:key_integrity",
            severity=Severity.ERROR,
            message=(
                f"Message '{name}' mentions '{parameter}' ({adornment.value}) carrying the keys "
                f"{carried[name]}, not its home {list(keys)}, the keys "
                f"{', '.join(repr(m) for m in home_messages)} binds it under"
            ),
            context={
                "parameter": parameter,
                "home": list(keys),
                "home_messages": home_messages,
                "message": name,
                "adornment": adornment.value,
                "keys": carried[name],
            },
        ))
    return violations
