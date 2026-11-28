"""A protocol, the one step that builds it, and its canonical form.

A protocol is built from its parts (:mod:`flint.model.models`): a name, and
lists of roles, parameters, messages, kinds and role types.  Building one is
one step, the constructor of :class:`Protocol`, and it does three things in
this order:

1. it puts each list in the order of names;
2. it checks the rules of section 5 of the specification, and refuses with
   :class:`~flint.model.models.RuleBroken` what breaks one;
3. it works out the content hash and holds it as the member
   ``content_hash``.

So every protocol has its hash from the moment it is built.  Nothing works
the hash out later, and nothing hands one in: a protocol with a hash that is
not its own cannot be written.  The hash is ``sha256:`` and the SHA-256, in
64 lower-case hexadecimal digits, of the canonical JSON
(:func:`flint.model.identity.canonical_json`) of the canonical form
(:func:`canonical_form`).  :mod:`flint.model.identity` says what the form
keeps and what it drops.

This module sits above the parts and above the canonical JSON, and neither
of those reads it.  An implementation in another language has the same
shape: one function that takes the parts and gives a protocol or a refusal.
A loader that has checked the hash in the head of a document against the
body can fill the member from the head.

Decided on 2026-11-28 (Richard: "Yes, at build").  Before it, a protocol
worked its hash out the first time it was asked and kept it inside a value
that was otherwise fixed, and two modules of the model read each other for
it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from flint.model.identity import FORM, canonical_json, canonical_type, hash_of
from flint.model.models import (
    AGENT,
    FORM_RULE,
    Designation,
    MessageDefinition,
    ParameterDefinition,
    RoleDefinition,
    RoleTypeDefinition,
    RuleBroken,
    check_name,
    list_of,
    ref_types,
)
from flint.model.names import sorted_by_name, sorted_names


@dataclass(init=False)
class Protocol:
    """A protocol.  The rules of section 5 of the specification are checked
    when one is built, whatever form the protocol was written in.  PRO-4,
    what a name is, is checked by each class for its own name.  The rules
    about one parameter are checked by :class:`ParameterDefinition` and the
    first half of MSG-1 by :class:`MessageDefinition`; the others are in
    ``_check_rules``, each marked with its identifier.

    Each list is held in the order of names, whatever order it is handed
    in (:mod:`flint.model.models`).  The hash is a member, filled when the
    protocol is built (the module's doc)."""

    name: str
    roles: list[RoleDefinition]
    parameters: list[ParameterDefinition]
    messages: list[MessageDefinition]
    kinds: list[str]
    """The declared kinds the protocol's references name: each a name,
    without structure, and part of the protocol's identity.  None is built
    in."""
    role_types: list[RoleTypeDefinition]
    """The role types the protocol declares, each with the type it extends.
    They are part of the protocol's identity.  ``Agent`` is built in and is
    not listed."""

    content_hash: str = field(init=False)
    """The protocol's content hash: ``sha256:`` and 64 hexadecimal digits,
    the hash of the canonical JSON of the protocol's canonical form
    (:func:`canonical_form`).  It is the name by which a record, a message
    template and a transaction say which protocol they are of, and it is the
    hash in the head of the protocol's document.  It is worked out when the
    protocol is built and is not handed in."""

    def __init__(
        self,
        name: str,
        roles: Sequence[RoleDefinition],
        parameters: Sequence[ParameterDefinition],
        messages: Sequence[MessageDefinition],
        kinds: Sequence[str] = (),
        role_types: Sequence[RoleTypeDefinition] = (),
    ) -> None:
        check_name(name, "a protocol")
        where = f"Protocol '{name}'"
        # 1. Each list, in the order of names.
        self.name = name
        self.roles = sorted_by_name(list_of(roles, RoleDefinition, f"{where}, roles", "a role"))
        self.parameters = sorted_by_name(list_of(parameters, ParameterDefinition, f"{where}, parameters", "a parameter"))
        self.messages = sorted_by_name(list_of(messages, MessageDefinition, f"{where}, messages", "a message"))
        self.kinds = sorted_names(list_of(kinds, str, f"{where}, kinds", "the name of a kind"))
        self.role_types = sorted_by_name(list_of(role_types, RoleTypeDefinition, f"{where}, role_types", "a role type"))
        # 2. The rules of section 5.  They read the lists set above.  When
        # one is broken the constructor refuses and no protocol is made.
        self._check_rules()
        # 3. The hash.  It reads the lists above, which are in order and
        # checked, and nothing else.
        try:
            written = canonical_json(canonical_form(self))
        except ValueError as err:
            # A string that holds half of a surrogate pair has no canonical
            # JSON.  What holds one has no hash, so it is not a protocol.
            raise RuleBroken(FORM_RULE, f"{where}: {err}") from err
        self.content_hash = hash_of(written)

    def _check_rules(self) -> None:
        # ROL-2: Agent is built in, and a role type is declared once.
        # ROL-3: a declared type extends Agent or a declared type, and none
        # extends itself.  ROL-1: the type of a role is Agent or declared.
        extends: dict[str, str] = {}
        for t in self.role_types:
            if t.name == AGENT:
                raise RuleBroken("ROL-2", f"Role type '{AGENT}' is built in and cannot be declared")
            if t.name in extends:
                raise RuleBroken("ROL-2", f"Role type '{t.name}' is declared twice")
            extends[t.name] = t.extends
        for name, base in extends.items():
            seen = {name}
            while base != AGENT:
                if base not in extends:
                    raise RuleBroken("ROL-3", f"Role type '{name}' extends '{base}', which is neither '{AGENT}' nor declared")
                if base in seen:
                    raise RuleBroken("ROL-3", f"Role type '{name}' extends itself")
                seen.add(base)
                base = extends[base]
        for r in self.roles:
            if r.type != AGENT and r.type not in extends:
                raise RuleBroken("ROL-1", f"Role '{r.name}': the role type '{r.type}' is neither '{AGENT}' nor declared")

        # A kind is listed once, and a reference names a declared kind (the
        # types are the specification's section 6, which is not written, so
        # these two name FORM_RULE).
        # PRO-4: the name of a kind is a name.
        declared: set[str] = set()
        for k in self.kinds:
            check_name(k, "a kind")
            if k in declared:
                raise RuleBroken(FORM_RULE, f"Kind '{k}' is listed twice")
            declared.add(k)
        for p in self.parameters:
            for r in ref_types(p.datatype):
                if r.of not in declared:
                    raise RuleBroken(FORM_RULE, f"Parameter '{p.name}': Ref<{r.of}> names a kind the protocol does not declare")

        # PRO-3: no two roles, parameters or messages have one name.
        for what, names in (
            ("Role", [r.name for r in self.roles]),
            ("Parameter", [p.name for p in self.parameters]),
            ("Message", [m.name for m in self.messages]),
        ):
            seen: set[str] = set()
            for n in names:
                if n in seen:
                    raise RuleBroken("PRO-3", f"{what} '{n}' is declared twice")
                seen.add(n)

        # PRO-2: two or more roles and one or more messages [BSPL L1].
        if len(self.roles) < 2:
            raise RuleBroken("PRO-2", f"Protocol '{self.name}' must have two or more roles")
        if len(self.messages) == 0:
            raise RuleBroken("PRO-2", f"Protocol '{self.name}' must have one or more messages")

        role_names = {r.name for r in self.roles}
        param_names = {p.name for p in self.parameters}
        key_params = {p.name for p in self.parameters if p.key}
        external = {p.name for p in self.parameters if p.is_ is Designation.IN}

        # PAR-1: at least one key [BSPL section 2, "Uniqueness"; BSPL L3].
        if len(key_params) == 0:
            raise RuleBroken("PAR-1", "Protocol must have at least one key parameter")

        # PAR-7: an external parameter brings an external key [LoST III-C, a
        # nonkey parameter shared with another protocol brings its key; BSPL
        # 3.3, an external value is supplied by an outer protocol].
        has_external_key = False
        for name in key_params:
            if name in external:
                has_external_key = True
        if not has_external_key:
            for p in self.parameters:
                if p.is_ is Designation.IN:
                    raise RuleBroken(
                        "PAR-7", f"Parameter '{p.name}' is external and no key is: an external value needs an external key"
                    )

        for msg in self.messages:
            # MSG-1: the sender and the receiver are roles of the protocol.
            if msg.sender not in role_names:
                raise RuleBroken("MSG-1", f"Message '{msg.name}': sender '{msg.sender}' not in roles")
            if msg.receiver not in role_names:
                raise RuleBroken("MSG-1", f"Message '{msg.name}': receiver '{msg.receiver}' not in roles")
            carried: dict[str, Designation] = {}
            for mp in msg.parameters:
                # MSG-2: a parameter of a message is one of the protocol's,
                # and is in the message once.  MSG-3: it has one adornment.
                if mp.name not in param_names:
                    raise RuleBroken("MSG-2", f"Message '{msg.name}': parameter '{mp.name}' not defined in protocol")
                if mp.name in carried:
                    if carried[mp.name] is not mp.is_:
                        raise RuleBroken(
                            "MSG-3", f"Message '{msg.name}': parameter '{mp.name}' is adorned {carried[mp.name]} and {mp.is_}"
                        )
                    raise RuleBroken("MSG-2", f"Message '{msg.name}': parameter '{mp.name}' appears twice")
                carried[mp.name] = mp.is_
                # MSG-5: no key is adorned nil [LoST III-C].
                if mp.is_ is Designation.NIL and mp.name in key_params:
                    raise RuleBroken("MSG-5", f"Message '{msg.name}': key '{mp.name}' must not be adorned nil")
                # MSG-6: an external parameter is in wherever a message
                # carries it [BSPL section 3.3: such parameters "can take no
                # adornment other than in"].
                if mp.is_ is not Designation.IN and mp.name in external:
                    raise RuleBroken(
                        "MSG-6", f"Message '{msg.name}': external parameter '{mp.name}' must not be adorned {mp.is_}"
                    )
            # MSG-4: every message carries a key [BSPL L3].
            carries_a_key = False
            for mp in msg.parameters:
                if mp.name in key_params:
                    carries_a_key = True
            if not carries_a_key:
                raise RuleBroken("MSG-4", f"Message '{msg.name}' carries no key parameter")

        # MSG-7: a parameter that is not external is adorned out by at least
        # one message [BSPL section 3.3: "a parameter that is adorned out in
        # the declaration must be out in at least one reference"].  Without
        # one it never has a value.
        produced: set[str] = set()
        for msg in self.messages:
            for mp in msg.parameters:
                if mp.is_ is Designation.OUT:
                    produced.add(mp.name)
        for p in self.parameters:
            if p.is_ is not Designation.IN and p.name not in produced:
                raise RuleBroken(
                    "MSG-7", f"Parameter '{p.name}' is not external and no message adorns it out, so it can never have a value"
                )

        # PAR-8: the role that a parameter is marked with is a role of the
        # protocol.
        for p in self.parameters:
            if p.role is not None and p.role not in role_names:
                raise RuleBroken("PAR-8", f"Parameter '{p.name}': role '{p.role}' not in roles")

    def role_type_chain(self, name: str) -> list[str]:
        """``[name, the type it extends, ..., "Agent"]`` for a role type of
        this protocol."""
        extends = {t.name: t.extends for t in self.role_types}
        chain = [name]
        while chain[-1] != AGENT:
            chain.append(extends[chain[-1]])
        return chain

    def parameter(self, name: str) -> ParameterDefinition:
        """The parameter named *name*.  A ``KeyError`` when the protocol has
        no such parameter."""
        for p in self.parameters:
            if p.name == name:
                return p
        raise KeyError(name)

    def key_parameters(self) -> list[ParameterDefinition]:
        """The key parameters, in the order of names."""
        return [p for p in self.parameters if p.key]


def canonical_form(protocol: Protocol) -> dict[str, Any]:
    """The canonical form of *protocol*, as a JSON document: its semantic
    core (:mod:`flint.model.identity`), and the body of its protocol
    document.  Each list is written as the protocol holds it, which is in
    the order of names.  It reads the name and the lists of *protocol* and
    not its hash, so the step that builds a protocol can call it."""
    parameters: list[dict[str, Any]] = []
    for p in protocol.parameters:
        entry: dict[str, Any] = {
            "name": p.name,
            "is": p.is_.value,
            "key": p.key,
            "type": canonical_type(p.datatype),
        }
        if p.role is not None:
            entry["role"] = p.role
        if p.private:
            entry["private"] = True
        if p.nilable:
            entry["nilable"] = True
        if p.personal:
            entry["personal"] = True
        parameters.append(entry)

    messages: list[dict[str, Any]] = []
    for m in protocol.messages:
        by_adornment: dict[str, list[str]] = {"in": [], "out": [], "nil": []}
        for mp in m.parameters:
            by_adornment[mp.is_.value].append(mp.name)
        messages.append({
            "name": m.name,
            "sender": m.sender,
            "receiver": m.receiver,
            "in": by_adornment["in"],
            "out": by_adornment["out"],
            "nil": by_adornment["nil"],
        })

    document: dict[str, Any] = {
        "form": FORM,
        "name": protocol.name,
        "roles": [
            {"name": r.name, "type": r.type}
            for r in protocol.roles
        ],
        "parameters": parameters,
        "messages": messages,
    }
    # Absent, not empty, when the protocol declares no role type.
    if len(protocol.role_types) > 0:
        document["roleTypes"] = [
            {"name": t.name, "extends": t.extends}
            for t in protocol.role_types
        ]
    # Absent, not empty, when the protocol declares no kind.
    if len(protocol.kinds) > 0:
        document["kinds"] = list(protocol.kinds)
    return document


def canonical_bytes(protocol: Protocol) -> bytes:
    """The bytes that the content hash is taken of: the canonical JSON of
    the canonical form."""
    return canonical_json(canonical_form(protocol))
