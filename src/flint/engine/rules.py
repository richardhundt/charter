"""What the rules read of one protocol.

An engine works this out once, when it is made (:class:`Rules`).  Every
table here is a function of the protocol alone: nothing of a record is in
it.
"""

from __future__ import annotations

from collections.abc import Iterable

from flint.engine.errors import UnusableProtocol
from flint.model.models import Designation, MessageDefinition, MessageParameter, ParamType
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
    :class:`~flint.engine.errors.UnusableProtocol`.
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
    place: dict[str, set[str]]
    """The place of a non-key: the keys under which ``done`` asks whether
    it is bound.  "Place" is the engine's word: the specification defines
    the home only."""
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
        self.types = {parameter.name: parameter.datatype for parameter in protocol.parameters}
        self.keys = {parameter.name for parameter in protocol.parameters if parameter.key}
        self.external = {parameter.name for parameter in protocol.parameters if parameter.is_ is Designation.IN}
        self.taken = self._names_of_each_message(Designation.IN, keys=True)
        self.minted = self._names_of_each_message(Designation.OUT, keys=True)
        self.read = self._names_of_each_message(Designation.IN, keys=False)
        self.produced = self._names_of_each_message(Designation.OUT, keys=False)
        self.carried_keys = {
            name: [carried.name for carried in adorned if carried.name in self.keys] for name, adorned in self.parameters.items()
        }
        self.supplied = {
            name: [carried.name for carried in adorned if carried.is_ is Designation.OUT] for name, adorned in self.parameters.items()
        }
        self.home = self._homes()
        self._check_every_mention_carries_the_home()
        self.place = self._places()
        self.required = [p.name for p in protocol.parameters if not (p.key or p.private or p.nilable)]
        self.entry = self._entry_keys()

    @staticmethod
    def _by_name(message: MessageDefinition) -> list[MessageParameter]:
        by_name = {carried.name: carried for carried in message.parameters}
        return [by_name[name] for name in sorted_names(by_name)]

    def _names_of_each_message(self, adornment: Designation, *, keys: bool) -> dict[str, list[str]]:
        """For each message, the names of its parameters that have
        *adornment* and that are keys, or are not."""
        found: dict[str, list[str]] = {}
        for name, adorned in self.parameters.items():
            found[name] = [carried.name for carried in adorned if carried.is_ is adornment and (carried.name in self.keys) == keys]
        return found

    def _homes(self) -> dict[str, list[str]]:
        """The home of each produced non-key.  Key integrity, its first
        half: the messages that produce it all carry the same keys."""
        home: dict[str, list[str]] = {}
        for message in self.protocol.messages:
            keys = self.carried_keys[message.name]
            for produced in self.produced[message.name]:
                if produced not in home:
                    home[produced] = keys
                elif set(home[produced]) != set(keys):
                    raise UnusableProtocol(
                        f"protocol '{self.protocol.name}' breaks key integrity: '{produced}' is produced under two sets of keys"
                    )
        return home

    def _check_every_mention_carries_the_home(self) -> None:
        """Key integrity, its second half: every message that mentions a
        produced non-key carries the keys of its home."""
        for message in self.protocol.messages:
            for carried in message.parameters:
                if carried.name in self.home and not has_all(self.carried_keys[message.name], self.home[carried.name]):
                    raise UnusableProtocol(
                        f"protocol '{self.protocol.name}' breaks key integrity: "
                        f"'{message.name}' mentions '{carried.name}' without its keys"
                    )

    def _places(self) -> dict[str, set[str]]:
        """The place of each non-key.  For a parameter that a message
        produces, the place is its home.  An external non-key has no home,
        since no message produces it; its place is the keys that every
        message that mentions it carries."""
        place: dict[str, set[str]] = {}
        for parameter in self.protocol.parameters:
            if parameter.name in self.keys:
                continue
            if parameter.name in self.home:
                place[parameter.name] = set(self.home[parameter.name])
                continue
            common: set[str] = set()
            mentioned = False
            for message in self.protocol.messages:
                if not any(carried.name == parameter.name for carried in message.parameters):
                    continue
                carried_keys = set(self.carried_keys[message.name])
                common = common & carried_keys if mentioned else carried_keys
                mentioned = True
            place[parameter.name] = common
        return place

    def _entry_keys(self) -> set[str]:
        entry = {key for key in self.keys if key in self.external}
        for message in self.protocol.messages:
            takes_no_key = len(self.taken[message.name]) == 0
            if takes_no_key:
                entry |= set(self.minted[message.name])
        return entry


__all__ = ["Rules", "has_all"]
