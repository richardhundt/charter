"""What the rules read of one protocol.

An engine works this out once, when it is made (:class:`Rules`).  Every
table here is a function of the protocol alone: nothing of a record is in
it.
"""

from __future__ import annotations

from collections.abc import Iterable

from flint.model.models import Adornment, MessageDefinition, MessageParameter, ParamType
from flint.model.names import sorted_names
from flint.model.protocol import Protocol


def has_all(given: Iterable[str], names: Iterable[str]) -> bool:
    """Whether every one of *names* is among *given*."""
    for name in names:
        if name not in given:
            return False
    return True


def has_any(given: Iterable[str], names: Iterable[str]) -> bool:
    """Whether one or more of *names* is among *given*."""
    for name in names:
        if name in given:
            return True
    return False


class MessageRules:
    """What the rules read of one message: who sends and receives it, and
    its parameters by what the message does with each.

    Every list is by name.  A key is read or minted, never nil (the model
    refuses that)."""

    name: str
    sender: str
    receiver: str
    parameters: list[MessageParameter]
    """The parameters of the message, each with its adornment."""
    taken: list[str]
    """The keys the message reads."""
    minted: list[str]
    """The keys the message makes."""
    carried_keys: list[str]
    """Every key the message carries, read or minted."""
    read: list[str]
    """The non-keys the message reads."""
    produced: list[str]
    """The non-keys the message produces."""
    supplied: list[str]
    """What a sender must supply: the keys it mints and the non-keys it
    produces."""
    cell_keys: list[str]
    """The cell keys of the message: the keys it carries that are not entry
    keys.  A record has the message in the cell of their values."""
    placed: list[str]
    """The non-keys that the message reads or produces and that are not
    external: those whose value a record has in a cell."""

    def __init__(self, message: MessageDefinition, keys: set[str], entry: set[str], external: set[str]) -> None:
        by_name = {carried.name: carried for carried in message.parameters}
        self.name = message.name
        self.sender = message.sender
        self.receiver = message.receiver
        self.parameters = [by_name[name] for name in sorted_names(by_name)]
        self.taken = self._names(Adornment.IN, keys, are_keys=True)
        self.minted = self._names(Adornment.OUT, keys, are_keys=True)
        self.read = self._names(Adornment.IN, keys, are_keys=False)
        self.produced = self._names(Adornment.OUT, keys, are_keys=False)
        self.carried_keys = [carried.name for carried in self.parameters if carried.name in keys]
        self.supplied = [carried.name for carried in self.parameters if carried.adornment is Adornment.OUT]
        self.cell_keys = [key for key in self.carried_keys if key not in entry]
        self.placed = [name for name in sorted_names(self.read + self.produced) if name not in external]

    def _names(self, adornment: Adornment, keys: set[str], *, are_keys: bool) -> list[str]:
        """The names of the parameters that have *adornment* and that are
        keys, or are not."""
        return [carried.name for carried in self.parameters if carried.adornment is adornment and (carried.name in keys) == are_keys]


class Rules:
    """The tables that the rules read, made from one protocol.

    A list here is by name: that is the order of every list in an answer of
    the engine.  The order in which the protocol holds its parts is not
    read.  Every protocol has key integrity: the model refuses one that
    has not (``MSG-8``).  The model works out the home
    (:class:`~flint.model.integrity.KeyIntegrity`); the engine reads it.
    """

    protocol: Protocol
    hash: str
    """The protocol's content hash, a member of every protocol."""
    messages: dict[str, MessageRules]
    """What the rules read of each message, by its name."""
    message_names: list[str]
    types: dict[str, ParamType]
    """The declared type of each parameter."""
    keys: set[str]
    external: set[str]

    home: dict[str, list[str]]
    """The home of a non-key that a message produces: the keys of the
    messages that produce it."""
    required: list[str]
    """The parameters that a done enactment has a value for: every one that
    is not a key, private or nilable."""
    entry: set[str]
    """The entry keys, as the model works them out
    (:meth:`~flint.model.protocol.Protocol.entry_keys`).  A record holds one
    value of each."""
    minted_entry: list[str]
    """The entry keys that are not external, by name: those whose value a
    record has under ``entry``."""
    cell_keys: dict[str, list[str]]
    """The cell keys of each non-key that is not external: the keys of its
    home that are not entry keys, by name.  A record has the value of the
    parameter in the cell of their values."""

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.hash = protocol.content_hash
        self.types = {parameter.name: parameter.type for parameter in protocol.parameters}
        self.keys = {parameter.name for parameter in protocol.parameters if parameter.key}
        self.external = {parameter.name for parameter in protocol.parameters if parameter.external}
        self.entry = set(protocol.entry_keys())
        self.minted_entry = [key for key in sorted_names(self.entry) if key not in self.external]
        self.messages = {message.name: MessageRules(message, self.keys, self.entry, self.external) for message in protocol.messages}
        self.message_names = sorted_names(self.messages)
        integrity = protocol.key_integrity()
        self.home = integrity.homes
        self.cell_keys = {name: [key for key in sorted_names(home) if key not in self.entry] for name, home in self.home.items()}
        self.required = [p.name for p in protocol.parameters if not (p.key or p.private or p.nilable)]


__all__ = ["MessageRules", "Rules", "has_all", "has_any"]
