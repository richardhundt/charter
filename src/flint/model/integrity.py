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
from flint.model.models import Designation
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
    key_names = {p.name for p in protocol.key_parameters()}
    carried = {
        msg.name: sorted_names(mp.name for mp in msg.parameters if mp.name in key_names and mp.is_ != Designation.NIL)
        for msg in protocol.messages
    }
    violations: list[Violation] = []
    for param in protocol.parameters:
        if param.key:
            continue
        mentions = [
            (msg.name, mp.is_) for msg in protocol.messages for mp in msg.parameters if mp.name == param.name
        ]
        producers = [name for name, adornment in mentions if adornment == Designation.OUT]
        # Each set of keys that a producer carries, with the producers that
        # carry it: in the order of the protocol's messages.
        homes: list[tuple[list[str], list[str]]] = []
        for name in producers:
            placed = False
            for keys, messages in homes:
                if keys == carried[name]:
                    messages.append(name)
                    placed = True
            if not placed:
                homes.append((carried[name], [name]))
        if len(homes) > 1:
            listed = " and ".join(
                f"by {', '.join(repr(m) for m in messages)} under {list(keys)}" for keys, messages in homes
            )
            violations.append(Violation(
                check="safety:key_integrity",
                severity=Severity.ERROR,
                message=f"Parameter '{param.name}' is bound out under more than one key: {listed}",
                context={
                    "parameter": param.name,
                    "homes": [{"keys": list(keys), "messages": messages} for keys, messages in homes],
                },
            ))
            continue
        if len(homes) == 0:
            continue
        # Exactly one home is left.
        home, home_messages = homes[0]
        for name, adornment in mentions:
            carries_home = True
            for key in home:
                if key not in carried[name]:
                    carries_home = False
            if carries_home:
                continue
            violations.append(Violation(
                check="safety:key_integrity",
                severity=Severity.ERROR,
                message=(
                    f"Message '{name}' mentions '{param.name}' ({adornment.value}) carrying the keys "
                    f"{carried[name]}, not its home {list(home)}, the keys "
                    f"{', '.join(repr(m) for m in home_messages)} binds it under"
                ),
                context={
                    "parameter": param.name,
                    "home": list(home),
                    "home_messages": home_messages,
                    "message": name,
                    "adornment": adornment.value,
                    "keys": carried[name],
                },
            ))
    return violations
