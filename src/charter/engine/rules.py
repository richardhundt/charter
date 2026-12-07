"""Precomputed per-protocol rule tables.

An :class:`~charter.engine.Engine` builds :class:`Rules` once on construction.
Every table here depends solely on the protocol definition, with no record state.
"""

from __future__ import annotations

from collections.abc import Iterable

from charter.model.models import Adornment, MessageDefinition, MessageParameter, ParamType
from charter.model.names import sorted_names
from charter.model.protocol import Protocol


def has_all(given: Iterable[str], names: Iterable[str]) -> bool:
    """Return whether every name in ``names`` is present in ``given``."""
    for name in names:
        if name not in given:
            return False
    return True


def has_any(given: Iterable[str], names: Iterable[str]) -> bool:
    """Return whether at least one name in ``names`` is present in ``given``."""
    for name in names:
        if name in given:
            return True
    return False


class MessageRules:
    """Precomputed parameter classifications for a single protocol message.

    All name lists are canonically sorted. Keys are always ``in`` or ``out``,
    never ``nil`` (enforced by model validation).

    Attributes:
        name: Message name.
        sender: Sending role name.
        receiver: Receiving role name.
        parameters: Canonically sorted message parameters with adornments.
        taken: Keys read (``in``) by the message.
        minted: Keys produced (``out``) by the message.
        carried_keys: All keys carried by the message (read or minted).
        read: Non-key parameters read (``in``) by the message.
        produced: Non-key parameters produced (``out``) by the message.
        supplied: Parameters the sender must supply (minted keys and produced non-keys).
        cell_keys: Non-entry carried keys identifying the message's storage cell.
        placed: Non-external non-key parameters read or produced (stored in cells).
    """

    name: str
    sender: str
    receiver: str
    parameters: list[MessageParameter]
    taken: list[str]
    minted: list[str]
    carried_keys: list[str]
    read: list[str]
    produced: list[str]
    supplied: list[str]
    cell_keys: list[str]
    placed: list[str]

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
        """Return sorted parameter names matching ``adornment`` and key membership."""
        return [carried.name for carried in self.parameters if carried.adornment is adornment and (carried.name in keys) == are_keys]


class Rules:
    """Precomputed protocol tables consulted during rule evaluation.

    All parameter and message lists use canonical name order so engine outputs
    never depend on protocol declaration order. Key integrity (``MSG-8``) and
    parameter homes (:class:`~charter.model.integrity.KeyIntegrity`) are enforced
    and computed by the model.

    Attributes:
        protocol: Source protocol model.
        hash: Precomputed protocol content hash.
        messages: Per-message rule tables keyed by message name.
        message_names: Canonically sorted list of all message names.
        types: Declared parameter types keyed by parameter name.
        keys: Set of all key parameter names.
        external: Set of all external parameter names.
        home: Home key list for each produced non-key parameter.
        required: Non-key, public, non-nilable parameters required for completion.
        entry: Entry key names (:meth:`~charter.model.protocol.Protocol.entry_keys`).
        minted_entry: Canonically sorted non-external entry keys stored under ``entry``.
        cell_keys: Non-entry home keys per non-external non-key parameter, sorted by name.
    """

    protocol: Protocol
    hash: str
    messages: dict[str, MessageRules]
    message_names: list[str]
    types: dict[str, ParamType]
    keys: set[str]
    external: set[str]

    home: dict[str, list[str]]
    required: list[str]
    entry: set[str]
    minted_entry: list[str]
    cell_keys: dict[str, list[str]]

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
