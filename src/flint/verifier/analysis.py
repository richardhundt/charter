"""Static analysis helpers for BSPL protocol verification."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from flint.model.models import Designation
from flint.model.protocol import Protocol


@dataclass(frozen=True)
class MessageFacts:
    """Static facts derived from one message definition."""

    name: str
    sender: str
    receiver: str
    in_params: frozenset[str]
    out_params: frozenset[str]
    nil_params: frozenset[str]
    key_scope: frozenset[str]
    has_fresh_key: bool


@dataclass
class ProtocolAnalysis:
    """Monotonic closure of role-local protocol knowledge."""

    message_facts: dict[str, MessageFacts]
    role_knowledge: dict[str, set[str]]
    reachable_messages: set[str] = field(default_factory=set)
    bound_roles: set[str] = field(default_factory=set)


def analyze_protocol(protocol: Protocol) -> ProtocolAnalysis:
    """Compute monotonic closure of role knowledge and dynamic role bindings."""
    facts_by_message = message_facts(protocol)
    external = {
        param.name for param in protocol.parameters if param.is_ == Designation.IN
    }
    knowledge: dict[str, set[str]] = {
        role.name: set(external) for role in protocol.roles
    }
    bound_roles = initial_bound_roles(protocol)
    role_params = role_binding_params(protocol)
    reachable: set[str] = set()

    changed = True
    while changed:
        changed = False
        for msg in protocol.messages:
            if msg.name in reachable:
                continue

            facts = facts_by_message[msg.name]
            receiver_role_params = role_params.get(msg.receiver, frozenset())
            receiver_is_available = (
                msg.receiver in bound_roles
                or any(param in facts.out_params for param in receiver_role_params)
            )
            if msg.sender not in bound_roles or not receiver_is_available:
                continue
            if not facts.in_params.issubset(knowledge[msg.sender]):
                continue

            reachable.add(msg.name)
            changed = True

            sender_before = len(knowledge[msg.sender])
            knowledge[msg.sender].update(facts.out_params)
            changed = changed or len(knowledge[msg.sender]) != sender_before

            receiver_before = len(knowledge[msg.receiver])
            knowledge[msg.receiver].update(facts.in_params | facts.out_params)
            changed = changed or len(knowledge[msg.receiver]) != receiver_before

            roles_before = len(bound_roles)
            for param_name in facts.out_params:
                bound_role = protocol.parameter(param_name).role
                if bound_role is not None:
                    bound_roles.add(bound_role)
            changed = changed or len(bound_roles) != roles_before

    return ProtocolAnalysis(
        message_facts=facts_by_message,
        role_knowledge=knowledge,
        reachable_messages=reachable,
        bound_roles=bound_roles,
    )


def message_facts(protocol: Protocol) -> dict[str, MessageFacts]:
    """Return static facts for all messages in a protocol."""
    result: dict[str, MessageFacts] = {}

    for msg in protocol.messages:
        in_params: set[str] = set()
        out_params: set[str] = set()
        nil_params: set[str] = set()
        key_scope: set[str] = set()
        has_fresh_key = False

        for mp in msg.parameters:
            if protocol.parameter(mp.name).key:
                key_scope.add(mp.name)
                if mp.is_ == Designation.OUT:
                    has_fresh_key = True
            if mp.is_ == Designation.IN:
                in_params.add(mp.name)
            elif mp.is_ == Designation.OUT:
                out_params.add(mp.name)
            elif mp.is_ == Designation.NIL:
                nil_params.add(mp.name)

        result[msg.name] = MessageFacts(
            name=msg.name,
            sender=msg.sender,
            receiver=msg.receiver,
            in_params=frozenset(in_params),
            out_params=frozenset(out_params),
            nil_params=frozenset(nil_params),
            key_scope=frozenset(key_scope),
            has_fresh_key=has_fresh_key,
        )

    return result


def role_binding_params(protocol: Protocol) -> dict[str, frozenset[str]]:
    """Return role name to parameter names that dynamically bind that role."""
    result: dict[str, set[str]] = defaultdict(set)
    for param in protocol.parameters:
        if param.role is not None:
            result[param.role].add(param.name)
    return {role: frozenset(params) for role, params in result.items()}


def initial_bound_roles(protocol: Protocol) -> set[str]:
    """Return roles available before endogenous role bindings are produced."""
    role_params = role_binding_params(protocol)
    seeded_role_params = {
        param.role
        for param in protocol.parameters
        if param.role is not None and param.is_ == Designation.IN
    }
    return {
        role.name
        for role in protocol.roles
        if role.name not in role_params or role.name in seeded_role_params
    }
