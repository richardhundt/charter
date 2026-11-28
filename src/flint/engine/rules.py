"""What the rules read of one protocol.

An engine works this out once, when it is made (:class:`Rules`).  Every
table here is a function of the protocol alone: nothing of a record is in
it.
"""

from __future__ import annotations

from collections.abc import Iterable

from flint.engine.errors import UnusableProtocol
from flint.model.integrity import KeyIntegrity
from flint.model.models import Adornment, MessageDefinition, MessageParameter, ParamType
from flint.model.names import sorted_names
from flint.model.protocol import Protocol


def has_all(given: Iterable[str], names: Iterable[str]) -> bool:
    """Whether every one of *names* is among *given*."""
    for name in names:
        if name not in given:
            return False
    return True


class Rules:
    """The tables that the rules read, made from one protocol.

    A list here is by name: that is the order of every list in an answer of
    the engine.  The order in which the protocol holds its parts is not
    read.  A protocol that breaks key integrity has no rules:
    :class:`~flint.engine.errors.UnusableProtocol`.  The model works out
    key integrity, the home and the place
    (:class:`~flint.model.integrity.KeyIntegrity`); the engine reads them.
    """

    protocol: Protocol
    hash: str
    """The protocol's content hash, a member of every protocol."""
    messages: dict[str, MessageDefinition]
    """Each message, by its name."""
    message_names: list[str]
    parameters: dict[str, list[MessageParameter]]
    """The parameters of each message, by name."""
    types: dict[str, ParamType]
    """The declared type of each parameter."""
    keys: set[str]
    external: set[str]

    # For each message, by its name, lists of parameter names.  A key is read
    # or minted, never nil (the model refuses that).
    taken: dict[str, list[str]]
    """The keys the message reads."""
    minted: dict[str, list[str]]
    """The keys the message makes."""
    carried_keys: dict[str, list[str]]
    """Every key the message carries, read or minted."""
    read: dict[str, list[str]]
    """The non-keys the message reads."""
    produced: dict[str, list[str]]
    """The non-keys the message produces."""
    supplied: dict[str, list[str]]
    """What a sender must supply: the keys it mints and the non-keys it
    produces."""

    home: dict[str, list[str]]
    """The home of a non-key that a message produces: the keys of the
    messages that produce it."""
    place: dict[str, list[str]]
    """The place of a non-key: the keys under which ``done`` asks whether
    it is bound.  It is the home, or for an external non-key the keys that
    every message that mentions it carries."""
    required: list[str]
    """The parameters that a done enactment has a value for: every one that
    is not a key, private or nilable."""
    entry: set[str]
    """The entry keys: the external keys, and the keys minted by a message
    that takes no key.  A record holds one value of each."""

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.hash = protocol.content_hash
        self.messages = {message.name: message for message in protocol.messages}
        self.message_names = sorted_names(self.messages)
        self.parameters = {message.name: self._by_name(message) for message in protocol.messages}
        self.types = {parameter.name: parameter.type for parameter in protocol.parameters}
        self.keys = {parameter.name for parameter in protocol.parameters if parameter.key}
        self.external = {parameter.name for parameter in protocol.parameters if parameter.external}
        self.taken = self._names_of_each_message(Adornment.IN, keys=True)
        self.minted = self._names_of_each_message(Adornment.OUT, keys=True)
        self.read = self._names_of_each_message(Adornment.IN, keys=False)
        self.produced = self._names_of_each_message(Adornment.OUT, keys=False)
        self.carried_keys = {
            name: [carried.name for carried in adorned if carried.name in self.keys] for name, adorned in self.parameters.items()
        }
        self.supplied = {
            name: [carried.name for carried in adorned if carried.adornment is Adornment.OUT] for name, adorned in self.parameters.items()
        }
        integrity = self._key_integrity()
        self.home = integrity.homes
        self.place = integrity.places
        self.required = [p.name for p in protocol.parameters if not (p.key or p.private or p.nilable)]
        self.entry = self._entry_keys()

    @staticmethod
    def _by_name(message: MessageDefinition) -> list[MessageParameter]:
        by_name = {carried.name: carried for carried in message.parameters}
        return [by_name[name] for name in sorted_names(by_name)]

    def _names_of_each_message(self, adornment: Adornment, *, keys: bool) -> dict[str, list[str]]:
        """For each message, the names of its parameters that have
        *adornment* and that are keys, or are not."""
        found: dict[str, list[str]] = {}
        for name, adorned in self.parameters.items():
            found[name] = [carried.name for carried in adorned if carried.adornment is adornment and (carried.name in self.keys) == keys]
        return found

    def _key_integrity(self) -> KeyIntegrity:
        """The key integrity of the protocol, which has no violation.  A
        protocol that has one is refused, with the sentence of the first."""
        integrity = KeyIntegrity(self.protocol)
        if not integrity.holds():
            first = integrity.violations[0]
            raise UnusableProtocol(f"protocol '{self.protocol.name}' breaks key integrity: {first.sentence}")
        return integrity

    def _entry_keys(self) -> set[str]:
        entry = {key for key in self.keys if key in self.external}
        for message in self.protocol.messages:
            takes_no_key = len(self.taken[message.name]) == 0
            if takes_no_key:
                entry |= set(self.minted[message.name])
        return entry


__all__ = ["Rules", "has_all"]
