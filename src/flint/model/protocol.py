"""A protocol, the one step that builds it, and its body.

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
(:meth:`Protocol.to_body`).  :mod:`flint.model.identity` says what the form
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

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from flint.model.body import ProtocolBody
from flint.model.identity import FORM, canonical_json, hash_of
from flint.model.integrity import KeyIntegrity
from flint.model.models import (
    AGENT,
    DOC_4,
    DOC_7,
    DOC_10,
    DOC_11,
    Adornment,
    MessageDefinition,
    ParameterDefinition,
    RoleDefinition,
    RoleTypeDefinition,
    RuleBroken,
    Subject,
    SubjectKind,
    check_name,
    list_of,
    read_list,
    read_members,
    read_string,
    ref_types,
)
from flint.model.names import sorted_by_name, sorted_names
from flint.model.values import same_value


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
    (:meth:`to_body`).  It is the name by which a record, a message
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
        self.roles = sorted_by_name(list_of(roles, RoleDefinition, f"{where}, roles", "a role", DOC_7))
        self.parameters = sorted_by_name(list_of(parameters, ParameterDefinition, f"{where}, parameters", "a parameter", DOC_7))
        self.messages = sorted_by_name(list_of(messages, MessageDefinition, f"{where}, messages", "a message", DOC_7))
        self.kinds = sorted_names(list_of(kinds, str, f"{where}, kinds", "the name of a kind", DOC_7))
        self.role_types = sorted_by_name(list_of(role_types, RoleTypeDefinition, f"{where}, role_types", "a role type", DOC_7))
        # 2. The rules of section 5.  They read the lists set above.  When
        # one is broken the constructor refuses and no protocol is made.
        self._check_rules()
        # 3. The hash.  It reads the lists above, which are in order and
        # checked, and nothing else.
        try:
            written = canonical_json(self.to_body())
        except ValueError as err:
            # A string that holds half of a surrogate pair has no canonical
            # JSON.  What holds one has no hash, so it is not a protocol.
            raise RuleBroken(DOC_4, f"{where}: {err}") from err
        self.content_hash = hash_of(written)

    # -- its body: the canonical form as a JSON value ----------------------------

    @classmethod
    def from_body(cls, body: object) -> Protocol:
        """The protocol that *body* describes: a second constructor, from
        the canonical form as a JSON value that nobody has checked.

        Refused (:class:`~flint.model.models.RuleBroken`) when the shape is
        not the canonical form's, when a member has not the JSON kind the
        form gives it (nothing is converted: ``1`` is not ``true``), when
        the protocol that it describes breaks a rule, and when *body* is not
        exactly the canonical form of that protocol: one protocol has one
        body.  The refusal names the rule of the specification's section 7
        that the body breaks: ``DOC-7`` for the members of the body,
        ``DOC-8`` for those of a role, a role type, a parameter or a
        message, ``DOC-9`` for those of a type, ``DOC-10`` for a list that
        is not in the order of names, and ``DOC-11`` for a member that the
        canonical form leaves out.
        """
        members = read_members(
            body, "the body", DOC_7, required=("form", "name", "roles", "parameters", "messages"), optional=("kinds", "roleTypes"),
        )
        form = read_string(members["form"], "the body, form", DOC_7)
        if form != FORM:
            raise RuleBroken(DOC_7, f"the body: the form '{form}' is not '{FORM}', the one this reads")
        name = read_string(members["name"], "the body, name", DOC_7)
        roles = [RoleDefinition.from_body(entry) for entry in read_list(members["roles"], "roles", DOC_7)]
        parameters = [ParameterDefinition.from_body(entry) for entry in read_list(members["parameters"], "parameters", DOC_7)]
        messages = [MessageDefinition.from_body(entry) for entry in read_list(members["messages"], "messages", DOC_7)]
        role_types = [RoleTypeDefinition.from_body(entry) for entry in read_list(members.get("roleTypes", []), "roleTypes", DOC_7)]
        kinds = [read_string(entry, "a kind", DOC_7) for entry in read_list(members.get("kinds", []), "kinds", DOC_7)]
        protocol = cls(name=name, roles=roles, parameters=parameters, messages=messages, kinds=kinds, role_types=role_types)
        # One protocol has one body.  Each part of *body* has been read by
        # now, so the two checks that follow read members that are there
        # and of the kind the form gives.
        cls._check_doc_10(members)
        protocol._check_doc_11(members)
        return protocol

    @staticmethod
    def _check_doc_10(body: Mapping[str, Any]) -> None:
        """Each list of *body* is in the order of names: the roles, the
        parameters, the messages and the role types by their names, the
        kinds, the parameters that a message lists under each adornment,
        and the fields of each struct."""
        for member in ("roles", "parameters", "messages", "roleTypes"):
            _check_order([entry["name"] for entry in body.get(member, [])], f"'{member}'")
        _check_order(body.get("kinds", []), "'kinds'")
        for message in body["messages"]:
            for adornment in Adornment:
                _check_order(message[adornment.value], f"message '{message['name']}', '{adornment.value}'")
        for parameter in body["parameters"]:
            _check_order_of_fields(parameter["type"], f"parameter '{parameter['name']}'")

    def _check_doc_11(self, body: Mapping[str, Any]) -> None:
        """*body*, whose lists are in order, is the canonical form of this
        protocol.  What is left to differ is a member that the canonical
        form leaves out: a mark that is false, or an empty list of role
        types or of kinds."""
        difference = _difference(self.to_body(), body, "")
        if difference is not None:
            raise RuleBroken(
                DOC_11,
                f"the body is not the canonical form of protocol '{self.name}': {difference}.  In the canonical form "
                f"a member that is false or empty is left out",
            )

    def to_body(self) -> ProtocolBody:
        """The canonical form of the protocol, as a JSON value: its semantic
        core (:mod:`flint.model.identity`), and the body of its document.
        Each list is written as the protocol holds it, which is in the order
        of names.  It reads the name and the lists and not the hash, so the
        constructor can call it."""
        body: ProtocolBody = {
            "form": FORM,
            "name": self.name,
            "roles": [role.to_body() for role in self.roles],
            "parameters": [parameter.to_body() for parameter in self.parameters],
            "messages": [message.to_body() for message in self.messages],
        }
        # Absent, not empty, when the protocol declares no role type.
        if len(self.role_types) > 0:
            body["roleTypes"] = [role_type.to_body() for role_type in self.role_types]
        # Absent, not empty, when the protocol declares no kind.
        if len(self.kinds) > 0:
            body["kinds"] = list(self.kinds)
        return body

    # -- the rules of section 5 about a whole protocol --------------------------

    def _check_rules(self) -> None:
        """The rules of the specification's sections 5 and 6 about a whole
        protocol: one check for each rule, named by the rule's identifier,
        in the order of the specification, the rule about kinds (TYP-5)
        after the roles.  The first rule that is broken
        is the one that the refusal names.

        Three kinds of rule are not here.  PRO-1 says that a loader refuses
        what breaks a rule of the section.  PRO-4, the form of a name, is
        checked wherever a name is taken
        (:func:`~flint.model.models.check_name`).  A rule about one
        parameter or one message alone (PAR-2 to PAR-6, and the half of
        MSG-1 that says the sender is not the receiver) is checked when
        that part is made."""
        self._check_pro_2()
        self._check_pro_3()
        self._check_rol_1()
        self._check_rol_2()
        self._check_rol_3()
        self._check_typ_5()
        self._check_par_1()
        self._check_par_7()
        self._check_par_8()
        self._check_msg_1()
        self._check_msg_2()
        self._check_msg_3()
        self._check_msg_4()
        self._check_msg_5()
        self._check_msg_6()
        self._check_msg_7()
        self._check_msg_8()
        self._check_msg_9()

    def _check_pro_2(self) -> None:
        """PRO-2: two or more roles and one or more messages [BSPL L1]."""
        if len(self.roles) < 2:
            raise RuleBroken("PRO-2", f"Protocol '{self.name}' must have two or more roles")
        if len(self.messages) == 0:
            raise RuleBroken("PRO-2", f"Protocol '{self.name}' must have one or more messages")

    def _check_pro_3(self) -> None:
        """PRO-3: no two roles, no two parameters and no two messages have
        one name."""
        declared = (
            ("Role", SubjectKind.ROLE, [role.name for role in self.roles]),
            ("Parameter", SubjectKind.PARAMETER, [parameter.name for parameter in self.parameters]),
            ("Message", SubjectKind.MESSAGE, [message.name for message in self.messages]),
        )
        for what, kind, names in declared:
            seen: set[str] = set()
            for name in names:
                if name in seen:
                    raise RuleBroken("PRO-3", f"{what} '{name}' is declared twice", Subject(kind, name))
                seen.add(name)

    def _declared_role_types(self) -> dict[str, str]:
        """The type that each declared role type extends, by its name."""
        return {role_type.name: role_type.extends for role_type in self.role_types}

    def _check_rol_1(self) -> None:
        """ROL-1: the type of a role is Agent or a declared type."""
        declared = self._declared_role_types()
        for role in self.roles:
            if role.type != AGENT and role.type not in declared:
                raise RuleBroken(
                    "ROL-1", f"Role '{role.name}': the role type '{role.type}' is neither '{AGENT}' nor declared", _about_role(role.name),
                )

    def _check_rol_2(self) -> None:
        """ROL-2: Agent is built in and is not declared, and a role type is
        declared once."""
        seen: set[str] = set()
        for role_type in self.role_types:
            if role_type.name == AGENT:
                raise RuleBroken("ROL-2", f"Role type '{AGENT}' is built in and cannot be declared", _about_role_type(AGENT))
            if role_type.name in seen:
                raise RuleBroken("ROL-2", f"Role type '{role_type.name}' is declared twice", _about_role_type(role_type.name))
            seen.add(role_type.name)

    def _check_rol_3(self) -> None:
        """ROL-3: a declared type extends Agent or a declared type, and
        none extends itself, directly or through other types."""
        declared = self._declared_role_types()
        for name, base in declared.items():
            seen = {name}
            while base != AGENT:
                if base not in declared:
                    raise RuleBroken(
                        "ROL-3", f"Role type '{name}' extends '{base}', which is neither '{AGENT}' nor declared", _about_role_type(name),
                    )
                if base in seen:
                    raise RuleBroken("ROL-3", f"Role type '{name}' extends itself", _about_role_type(name))
                seen.add(base)
                base = declared[base]

    def _check_typ_5(self) -> None:
        """TYP-5: a kind is declared once, and a reference names a declared
        kind.  The name of a kind is a name (PRO-4)."""
        declared: set[str] = set()
        for kind in self.kinds:
            check_name(kind, "a kind")
            if kind in declared:
                raise RuleBroken("TYP-5", f"Kind '{kind}' is listed twice")
            declared.add(kind)
        for parameter in self.parameters:
            for reference in ref_types(parameter.type):
                if reference.of not in declared:
                    raise RuleBroken(
                        "TYP-5",
                        f"Parameter '{parameter.name}': Ref<{reference.of}> names a kind the protocol does not declare",
                        _about_parameter(parameter.name),
                    )

    def _key_names(self) -> set[str]:
        return {parameter.name for parameter in self.parameters if parameter.key}

    def _external_names(self) -> set[str]:
        return {parameter.name for parameter in self.parameters if parameter.external}

    def _check_par_1(self) -> None:
        """PAR-1: at least one key [BSPL section 2, "Uniqueness"; BSPL L3]."""
        if len(self._key_names()) == 0:
            raise RuleBroken("PAR-1", "Protocol must have at least one key parameter")

    def _check_par_7(self) -> None:
        """PAR-7: an external parameter brings an external key [LoST III-C,
        a nonkey parameter shared with another protocol brings its key;
        BSPL 3.3, an external value is supplied by an outer protocol]."""
        external = self._external_names()
        for name in self._key_names():
            if name in external:
                return
        for parameter in self.parameters:
            if parameter.external:
                raise RuleBroken(
                    "PAR-7",
                    f"Parameter '{parameter.name}' is external and no key is: an external value needs an external key",
                    _about_parameter(parameter.name),
                )

    def _check_par_8(self) -> None:
        """PAR-8: the role that a parameter is marked with is a role of the
        protocol."""
        roles = {role.name for role in self.roles}
        for parameter in self.parameters:
            if parameter.role is not None and parameter.role not in roles:
                raise RuleBroken("PAR-8", f"Parameter '{parameter.name}': role '{parameter.role}' not in roles", _about_parameter(parameter.name))

    def _check_msg_1(self) -> None:
        """MSG-1: the sender and the receiver of a message are roles of the
        protocol.  That they are not the same role is checked when the
        message is made."""
        roles = {role.name for role in self.roles}
        for message in self.messages:
            if message.sender not in roles:
                raise RuleBroken("MSG-1", f"Message '{message.name}': sender '{message.sender}' not in roles", _about_message(message.name))
            if message.receiver not in roles:
                raise RuleBroken(
                    "MSG-1", f"Message '{message.name}': receiver '{message.receiver}' not in roles", _about_message(message.name),
                )

    def _check_msg_2(self) -> None:
        """MSG-2: a parameter of a message is a parameter of the protocol,
        and the message has it once.  A parameter that is there twice under
        two adornments breaks MSG-3."""
        parameters = {parameter.name for parameter in self.parameters}
        for message in self.messages:
            seen: set[tuple[str, Adornment]] = set()
            for carried in message.parameters:
                if carried.name not in parameters:
                    raise RuleBroken(
                        "MSG-2", f"Message '{message.name}': parameter '{carried.name}' not defined in protocol", _about_message(message.name),
                    )
                if (carried.name, carried.adornment) in seen:
                    raise RuleBroken("MSG-2", f"Message '{message.name}': parameter '{carried.name}' appears twice", _about_message(message.name))
                seen.add((carried.name, carried.adornment))

    def _check_msg_3(self) -> None:
        """MSG-3: a parameter of a message has one adornment."""
        for message in self.messages:
            adorned: dict[str, Adornment] = {}
            for carried in message.parameters:
                if carried.name in adorned and adorned[carried.name] is not carried.adornment:
                    raise RuleBroken(
                        "MSG-3",
                        f"Message '{message.name}': parameter '{carried.name}' is adorned {adorned[carried.name]} and {carried.adornment}",
                        _about_message(message.name),
                    )
                adorned[carried.name] = carried.adornment

    def _check_msg_4(self) -> None:
        """MSG-4: every message carries a key [BSPL L3]."""
        keys = self._key_names()
        for message in self.messages:
            carries_a_key = False
            for carried in message.parameters:
                if carried.name in keys:
                    carries_a_key = True
            if not carries_a_key:
                raise RuleBroken("MSG-4", f"Message '{message.name}' carries no key parameter", _about_message(message.name))

    def _check_msg_5(self) -> None:
        """MSG-5: no message adorns a key nil [LoST III-C]."""
        keys = self._key_names()
        for message in self.messages:
            for carried in message.parameters:
                if carried.adornment is Adornment.NIL and carried.name in keys:
                    raise RuleBroken(
                        "MSG-5", f"Message '{message.name}': key '{carried.name}' must not be adorned nil", _about_message(message.name),
                    )

    def _check_msg_6(self) -> None:
        """MSG-6: an external parameter is in wherever a message carries it
        [BSPL section 3.3: such parameters "can take no adornment other
        than in"]."""
        external = self._external_names()
        for message in self.messages:
            for carried in message.parameters:
                if carried.adornment is not Adornment.IN and carried.name in external:
                    raise RuleBroken(
                        "MSG-6",
                        f"Message '{message.name}': external parameter '{carried.name}' must not be adorned {carried.adornment}",
                        _about_message(message.name),
                    )

    def _check_msg_7(self) -> None:
        """MSG-7: a parameter that is not external is adorned out by at
        least one message [BSPL section 3.3: "a parameter that is adorned
        out in the declaration must be out in at least one reference"].
        Without one it never has a value."""
        produced: set[str] = set()
        for message in self.messages:
            for carried in message.parameters:
                if carried.adornment is Adornment.OUT:
                    produced.add(carried.name)
        for parameter in self.parameters:
            if not parameter.external and parameter.name not in produced:
                raise RuleBroken(
                    "MSG-7",
                    f"Parameter '{parameter.name}' is not external and no message adorns it out, so it can never have a value",
                    _about_parameter(parameter.name),
                )

    def _check_msg_8(self) -> None:
        """MSG-8: the protocol has key integrity [LoST III-C: "if two
        constituent message schemas (or protocols) of a protocol share a
        nonkey parameter, the constituent schemas also share the key of
        the nonkey parameter"].  All the messages that produce a non-key
        have the same keys, its home, and each message that mentions it
        has the home among its keys.  Without it, "the home of a
        parameter" names no one set of keys, and the rules of the engine
        read the home.  The first violation is the one that the refusal
        names (:class:`~flint.model.integrity.KeyIntegrity`)."""
        violations = self.key_integrity().violations
        if violations:
            first = violations[0]
            raise RuleBroken("MSG-8", first.sentence, first.subject)

    def _check_msg_9(self) -> None:
        """MSG-9: each message has each entry key of the protocol [departs:
        BSPL L3, where a message has one key of the declaration or more].
        The values of the entry keys in a message say which enactment the
        message is of, and an agent keeps one record for each enactment
        (Richard, 2026-12-01).  A message has a key as an input or as an
        output: no message adorns a key nil (``MSG-5``)."""
        entry = self.entry_keys()
        for message in self.messages:
            carried = {parameter.name for parameter in message.parameters}
            for key in entry:
                if key not in carried:
                    raise RuleBroken(
                        "MSG-9", f"Message '{message.name}' does not have the entry key '{key}'", _about_message(message.name),
                    )

    # -- what a caller asks of a protocol ----------------------------------------

    def key_integrity(self) -> KeyIntegrity:
        """The home and the place of each non-key of this protocol
        (:class:`~flint.model.integrity.KeyIntegrity`).  It has no
        violation: a protocol that has one is not made (``MSG-8``)."""
        return KeyIntegrity(self.parameters, self.messages)

    def entry_keys(self) -> list[str]:
        """The entry keys of this protocol, by name (the specification's
        section 4): each key that is external, and each key that is an
        output of a message that has no key among its inputs.  A record has
        one value for each entry key, and each message has each of them
        (``MSG-9``)."""
        keys = {parameter.name for parameter in self.parameters if parameter.key}
        entry = {parameter.name for parameter in self.parameters if parameter.key and parameter.external}
        for message in self.messages:
            inputs = [carried.name for carried in message.parameters if carried.adornment is Adornment.IN]
            outputs = [carried.name for carried in message.parameters if carried.adornment is Adornment.OUT]
            if not keys.intersection(inputs):
                entry |= keys.intersection(outputs)
        return sorted_names(entry)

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


def _about_role(name: str) -> Subject:
    """The subject of a refusal that is about the role *name*."""
    return Subject(SubjectKind.ROLE, name)


def _about_role_type(name: str) -> Subject:
    """The subject of a refusal that is about the role type *name*."""
    return Subject(SubjectKind.ROLE_TYPE, name)


def _about_message(name: str) -> Subject:
    """The subject of a refusal that is about the message *name*."""
    return Subject(SubjectKind.MESSAGE, name)


def _about_parameter(name: str) -> Subject:
    """The subject of a refusal that is about the parameter *name*."""
    return Subject(SubjectKind.PARAMETER, name)


def _check_order(names: list[str], what: str) -> None:
    """Refuse the list *names* of a body unless it is in the order of
    names."""
    if names != sorted_names(names):
        raise RuleBroken(DOC_10, f"the body, {what}: the list is not in the order of names")


def _check_order_of_fields(described: Mapping[str, Any], what: str) -> None:
    """Refuse the type *described*, as a body writes one, unless the fields
    of each struct in it are in the order of names."""
    match described["type"]:
        case "optional":
            _check_order_of_fields(described["inner"], what)
        case "list":
            _check_order_of_fields(described["item"], what)
        case "struct":
            _check_order([entry["name"] for entry in described["fields"]], f"{what}, the fields of a struct")
            for entry in described["fields"]:
                _check_order_of_fields(entry["type"], what)
        case "scalar" | "ref" | "enum":
            # No list in the order of names: the values of an enumeration
            # are in the order in which the protocol declares them.
            return
        case unknown:
            raise ValueError(f"{what}: the 'type' '{unknown}' is not one a type has")


def _difference(canonical: Any, given: Any, at: str) -> str | None:
    """The first place where *given*, a part of a body, differs from
    *canonical*, the same part of the canonical form, in words; ``None``
    when the two are equal.  *at* is the place of the part, for the words:
    ``parameters[0].name``.  The members of an object are looked at in the
    order of names, the entries of a list in their order."""
    if isinstance(canonical, Mapping) and isinstance(given, Mapping):
        names = set(canonical)
        for name in given:
            names.add(name)
        for name in sorted_names(names):
            place = name if at == "" else f"{at}.{name}"
            if name not in given:
                return f"'{place}' is not written"
            if name not in canonical:
                return f"'{place}' is written, and the canonical form leaves it out"
            found = _difference(canonical[name], given[name], place)
            if found is not None:
                return found
        return None
    if isinstance(canonical, list) and isinstance(given, list):
        if len(canonical) != len(given):
            return f"'{at}' has {len(given)} entries, and the canonical form has {len(canonical)}"
        for i in range(len(canonical)):
            found = _difference(canonical[i], given[i], f"{at}[{i}]")
            if found is not None:
                return found
        return None
    if same_value(canonical, given):
        return None
    return f"it differs at '{at}'"
