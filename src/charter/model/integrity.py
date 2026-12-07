"""Key integrity analysis (specification section 5.5; LoST section III-C).

Computes parameter homes, places, and key-integrity violations from raw
parameter and message definitions. :class:`~charter.model.protocol.Protocol`
validates key integrity during construction and rejects violations under
``MSG-8``; downstream consumers (engine, verifier) query the result via
:meth:`~charter.model.protocol.Protocol.key_integrity` without re-validating.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from charter.model.names import sorted_names
from charter.model.models import Adornment, MessageDefinition, ParameterDefinition, Subject, SubjectKind


@dataclass(frozen=True)
class KeyIntegrityViolation:
    """A single key-integrity violation found in a protocol.

    Attributes:
        sentence: Human-readable diagnostic description.
        subject: Offending protocol element (parameter with multiple homes, or
            message omitting a parameter's home keys).
    """

    sentence: str
    subject: Subject


Mention = tuple[str, Adornment]
"""Pair of ``(message_name, adornment)`` for one message referencing a parameter."""

Home = tuple[list[str], list[str]]
"""Pair of ``(home_keys, producer_message_names)`` for a non-key parameter."""


class KeyIntegrity:
    """Key-integrity analysis for a protocol's parameters and messages.

    Enforces LoST section III-C ("if two constituent message schemas of a
    protocol share a nonkey parameter, the constituent schemas also share the
    key of the nonkey parameter"), where a message's carried keys are its
    ``in`` and ``out`` key parameters:

    * **Single home:** Every message producing a non-key parameter (``out``)
      must carry the exact same set of keys (the parameter's *home*). Multiple
      distinct producer key sets produce one violation for the parameter.
    * **Home carried:** Every message mentioning the parameter (``in``, ``out``,
      or ``nil``) must carry all keys of its home (a superset is permitted, so
      inner-round messages may read task-level values). Each omitting message
      produces one violation.

    All key lists are canonically sorted.

    Attributes:
        violations: Key-integrity violations ordered by parameter, then message
            (always empty on a constructed :class:`~charter.model.protocol.Protocol`
            per ``MSG-8``).
        homes: Mapping from each single-home produced non-key to its home keys.
        places: Mapping from each non-key (excluding multi-home violations) to
            its query key set: equal to ``homes[p]`` for produced parameters,
            or the intersection of carried keys across mentioning messages for
            external non-keys. ("Place" is an internal concept; the
            specification defines only "home".)
    """

    violations: list[KeyIntegrityViolation]
    homes: dict[str, list[str]]
    places: dict[str, list[str]]

    def __init__(self, parameters: Sequence[ParameterDefinition], messages: Sequence[MessageDefinition]) -> None:
        self.violations = []
        self.homes = {}
        self.places = {}
        self._messages = messages
        self._carried = self._carried_keys(parameters)
        for parameter in parameters:
            if not parameter.key:
                self._add_parameter(parameter.name)

    def _carried_keys(self, parameters: Sequence[ParameterDefinition]) -> dict[str, list[str]]:
        """Return canonically sorted non-``nil`` keys carried by each message."""
        key_names = {parameter.name for parameter in parameters if parameter.key}
        carried: dict[str, list[str]] = {}
        for message in self._messages:
            carried[message.name] = sorted_names(
                adorned.name for adorned in message.parameters if adorned.name in key_names and adorned.adornment != Adornment.NIL
            )
        return carried

    def _add_parameter(self, parameter: str) -> None:
        """Compute home, place, and any key-integrity violations for non-key ``parameter``."""
        mentions = self._mentions(parameter)
        homes = self._homes_of(mentions)
        if len(homes) > 1:
            self.violations.append(self._more_than_one_home(parameter, homes))
        elif len(homes) == 1:
            keys = homes[0][0]
            self.homes[parameter] = keys
            self.places[parameter] = keys
            self.violations.extend(self._home_not_carried(parameter, homes[0], mentions))
        else:
            self.places[parameter] = self._keys_that_every_mention_carries(mentions)

    def _mentions(self, parameter: str) -> list[Mention]:
        """Return all ``(message_name, adornment)`` mentions of ``parameter`` in message order."""
        mentions: list[Mention] = []
        for message in self._messages:
            for adorned in message.parameters:
                if adorned.name == parameter:
                    mentions.append((message.name, adorned.adornment))
        return mentions

    def _homes_of(self, mentions: list[Mention]) -> list[Home]:
        """Group ``out`` producer messages by their carried key sets in message order."""
        homes: list[Home] = []
        for name, adornment in mentions:
            if adornment != Adornment.OUT:
                continue
            placed = False
            for keys, messages in homes:
                if keys == self._carried[name]:
                    messages.append(name)
                    placed = True
            if not placed:
                homes.append((self._carried[name], [name]))
        return homes

    def _keys_that_every_mention_carries(self, mentions: list[Mention]) -> list[str]:
        """Return keys carried by every message in ``mentions`` (empty if ``mentions`` is empty)."""
        if not mentions:
            return []
        first_message = mentions[0][0]
        common = list(self._carried[first_message])
        for name, _ in mentions:
            common = [key for key in common if key in self._carried[name]]
        return common

    def _more_than_one_home(self, parameter: str, homes: list[Home]) -> KeyIntegrityViolation:
        """Build the single-home violation when ``parameter`` is produced under multiple key sets."""
        listed = " and ".join(
            f"by {', '.join(repr(m) for m in messages)} under {list(keys)}" for keys, messages in homes
        )
        return KeyIntegrityViolation(
            sentence=f"Parameter '{parameter}' is bound out under more than one key: {listed}",
            subject=Subject(SubjectKind.PARAMETER, parameter),
        )

    def _home_not_carried(self, parameter: str, home: Home, mentions: list[Mention]) -> list[KeyIntegrityViolation]:
        """Build violations for every mention of ``parameter`` that omits any key of ``home``."""
        keys, home_messages = home
        violations: list[KeyIntegrityViolation] = []
        for name, adornment in mentions:
            carried = self._carried[name]
            if all(key in carried for key in keys):
                continue
            violations.append(KeyIntegrityViolation(
                sentence=(
                    f"Message '{name}' mentions '{parameter}' ({adornment.value}) carrying the keys "
                    f"{carried}, not its home {list(keys)}, the keys "
                    f"{', '.join(repr(m) for m in home_messages)} binds it under"
                ),
                subject=Subject(SubjectKind.MESSAGE, name),
            ))
        return violations
