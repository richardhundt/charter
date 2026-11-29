"""Key integrity: messages that share a non-key parameter share its key
(the specification's section 5.5; LoST III-C).

This is the one place that works it out (:class:`KeyIntegrity`).  The
model reads it when it makes a protocol and refuses one that has a
violation (the rule ``MSG-8``).  So every protocol that exists has key
integrity, and nothing checks it a second time: the engine and the verifier
read the home and the place of a parameter from the protocol
(:meth:`flint.model.protocol.Protocol.key_integrity`).  This module reads
the parameters and the messages of a protocol, and not the protocol: it
sits below it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from flint.model.names import sorted_names
from flint.model.models import Adornment, MessageDefinition, ParameterDefinition, Subject, SubjectKind


@dataclass(frozen=True)
class KeyIntegrityViolation:
    """One way in which a protocol breaks key integrity."""

    sentence: str
    """What is broken, for a person."""
    subject: Subject
    """The part of the protocol that breaks it: the parameter that has two
    homes, or the message that mentions a parameter without its home."""


Mention = tuple[str, Adornment]
"""A message that mentions a parameter, by its name, and the adornment."""

Home = tuple[list[str], list[str]]
"""A set of keys under which a parameter is produced, and the messages that
produce it under them."""


class KeyIntegrity:
    """The key integrity of one protocol, from its parameters and its
    messages: messages that share a non-key parameter share its key.

    LoST, section III-C: "if two constituent message schemas (or protocols)
    of a protocol share a nonkey parameter, the constituent schemas also
    share the key of the nonkey parameter".  The keys of a message are the
    keys that it carries, taken (``in``) or minted (``out``).

    - **One home.** Every message that produces a non-key parameter
      (``out``) has the same keys; they are the home of the parameter.  Two
      producers under different keys are one violation for the parameter.
    - **Home carried.** Every message that mentions the parameter (``in``,
      ``out`` or ``nil``) carries its home among its keys.  Each message
      that does not is one violation.

    This is the permissive reading: a message with more keys may mention a
    parameter whose home has fewer, so a message of one round can read a
    value that belongs to the whole task.

    Every list of keys here is by name.
    """

    violations: list[KeyIntegrityViolation]
    """Each way in which the protocol breaks key integrity, in the order of
    the protocol's parameters and then of its messages.  Empty when the
    protocol has key integrity, as every protocol that the model has made
    does (``MSG-8``)."""
    homes: dict[str, list[str]]
    """The home of each non-key that a message produces and that has one
    home."""
    places: dict[str, list[str]]
    """The place of each non-key: the keys under which a question about
    its value is asked.  For a non-key that has a home, the place is the
    home.  An external non-key has no home, since no message produces it;
    its place is the keys that every message that mentions it carries.  A
    non-key with two homes has no place.  "Place" is this code's word: the
    specification defines the home only."""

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
        """The keys that each message carries, taken or minted, by name."""
        key_names = {parameter.name for parameter in parameters if parameter.key}
        carried: dict[str, list[str]] = {}
        for message in self._messages:
            carried[message.name] = sorted_names(
                adorned.name for adorned in message.parameters if adorned.name in key_names and adorned.adornment != Adornment.NIL
            )
        return carried

    def _add_parameter(self, parameter: str) -> None:
        """The home, the place and the violations of one non-key."""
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
        """Every message that mentions *parameter*, with the adornment, in
        the order of the protocol's messages."""
        mentions: list[Mention] = []
        for message in self._messages:
            for adorned in message.parameters:
                if adorned.name == parameter:
                    mentions.append((message.name, adorned.adornment))
        return mentions

    def _homes_of(self, mentions: list[Mention]) -> list[Home]:
        """Each set of keys that a producer carries, with the producers that
        carry it, in the order of the protocol's messages."""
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
        """The keys that each of the messages in *mentions* carries: none
        when no message mentions the parameter."""
        if not mentions:
            return []
        first_message = mentions[0][0]
        common = list(self._carried[first_message])
        for name, _ in mentions:
            common = [key for key in common if key in self._carried[name]]
        return common

    def _more_than_one_home(self, parameter: str, homes: list[Home]) -> KeyIntegrityViolation:
        """One home: two producers under different keys, reported once."""
        listed = " and ".join(
            f"by {', '.join(repr(m) for m in messages)} under {list(keys)}" for keys, messages in homes
        )
        return KeyIntegrityViolation(
            sentence=f"Parameter '{parameter}' is bound out under more than one key: {listed}",
            subject=Subject(SubjectKind.PARAMETER, parameter),
        )

    def _home_not_carried(self, parameter: str, home: Home, mentions: list[Mention]) -> list[KeyIntegrityViolation]:
        """Home carried: a violation for each message that mentions
        *parameter* and does not carry every key of its home."""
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
