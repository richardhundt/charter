"""Compiled :class:`Protocol` model, whole-protocol validation, and canonical body I/O.

Constructing a :class:`Protocol` executes three atomic steps in order:

1. Sorts every component collection into canonical UTF-16 name order.
2. Validates all specification section 5 and 6 whole-protocol rules, raising
   :class:`~charter.model.models.RuleBroken` on the first violation.
3. Eagerly computes ``content_hash`` as ``sha256:<64 lowercase hex>`` over the
   RFC 8785 canonical JSON (:func:`charter.model.identity.canonical_json`) of
   :meth:`Protocol.to_body`.

Computing the hash eagerly at build time guarantees every :class:`Protocol`
instance carries an authoritative, immutable ``content_hash`` with no lazy
mutation or circular dependency between model modules.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from charter.model.body import ProtocolBody
from charter.model.identity import FORM, canonical_json, hash_of
from charter.model.integrity import KeyIntegrity
from charter.model.models import (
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
from charter.model.names import sorted_by_name, sorted_names
from charter.model.values import same_value


@dataclass(init=False)
class Protocol:
    """Validated, canonically ordered protocol definition with precomputed content hash.

    Validates all specification section 5 and 6 rules on construction (component
    rules ``PRO-4``, ``PAR-2``–``PAR-6``, and the distinct-endpoints half of
    ``MSG-1`` are enforced by component constructors; whole-protocol rules are
    enforced in :meth:`_check_rules`).

    Attributes:
        name: Protocol name.
        roles: Canonically sorted role declarations.
        parameters: Canonically sorted parameter declarations.
        messages: Canonically sorted message declarations.
        kinds: Canonically sorted reference kind names (no kinds are built in).
        role_types: Canonically sorted declared role types (``Agent`` is built in
            and excluded).
        content_hash: Eagerly computed ``sha256:<64 hex>`` digest of the
            canonical JSON encoding of :meth:`to_body`, used to identify the
            protocol in records, templates, transactions, and document headers.
    """

    name: str
    roles: list[RoleDefinition]
    parameters: list[ParameterDefinition]
    messages: list[MessageDefinition]
    kinds: list[str]
    role_types: list[RoleTypeDefinition]

    content_hash: str = field(init=False)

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
        # 1. Copy and sort every collection in canonical name order.
        self.name = name
        self.roles = sorted_by_name(list_of(roles, RoleDefinition, f"{where}, roles", "a role", DOC_7))
        self.parameters = sorted_by_name(list_of(parameters, ParameterDefinition, f"{where}, parameters", "a parameter", DOC_7))
        self.messages = sorted_by_name(list_of(messages, MessageDefinition, f"{where}, messages", "a message", DOC_7))
        self.kinds = sorted_names(list_of(kinds, str, f"{where}, kinds", "the name of a kind", DOC_7))
        self.role_types = sorted_by_name(list_of(role_types, RoleTypeDefinition, f"{where}, role_types", "a role type", DOC_7))
        # 2. Enforce whole-protocol specification rules (section 5 & TYP-5).
        self._check_rules()
        # 3. Compute the canonical content hash from the validated fields.
        try:
            written = canonical_json(self.to_body())
        except ValueError as err:
            # Lone UTF-16 surrogates cannot be serialized to UTF-8 canonical JSON.
            raise RuleBroken(DOC_4, f"{where}: {err}") from err
        self.content_hash = hash_of(written)

    # -- Canonical JSON body serialization ---------------------------------------

    @classmethod
    def from_body(cls, body: object) -> Protocol:
        """Deserialize and strictly validate a :class:`Protocol` from a canonical JSON body.

        Enforces both protocol semantics and strict canonical body encoding
        (no type coercion, canonical list ordering, and omission of default
        false/empty fields).

        Args:
            body: Untrusted JSON value representing a canonical protocol body.

        Returns:
            Validated :class:`Protocol` instance.

        Raises:
            RuleBroken: On document schema violations (``DOC-7``–``DOC-11``) or
                protocol rule violations.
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
        # Verify strict canonical representation (list ordering and omitted defaults).
        cls._check_doc_10(members)
        protocol._check_doc_11(members)
        return protocol

    @staticmethod
    def _check_doc_10(body: Mapping[str, Any]) -> None:
        """Enforce DOC-10: all order-independent lists in ``body`` are in canonical name order."""
        for member in ("roles", "parameters", "messages", "roleTypes"):
            _check_order([entry["name"] for entry in body.get(member, [])], f"'{member}'")
        _check_order(body.get("kinds", []), "'kinds'")
        for message in body["messages"]:
            for adornment in Adornment:
                _check_order(message[adornment.value], f"message '{message['name']}', '{adornment.value}'")
        for parameter in body["parameters"]:
            _check_order_of_fields(parameter["type"], f"parameter '{parameter['name']}'")

    def _check_doc_11(self, body: Mapping[str, Any]) -> None:
        """Enforce DOC-11: ``body`` must match :meth:`to_body` exactly (no redundant false/empty fields)."""
        difference = _difference(self.to_body(), body, "")
        if difference is not None:
            raise RuleBroken(
                DOC_11,
                f"the body is not the canonical form of protocol '{self.name}': {difference}.  In the canonical form "
                f"a member that is false or empty is left out",
            )

    def to_body(self) -> ProtocolBody:
        """Return the canonical JSON body representing this protocol's semantic core.

        Does not read ``content_hash``, allowing ``__init__`` to call it while
        computing the hash.
        """
        body: ProtocolBody = {
            "form": FORM,
            "name": self.name,
            "roles": [role.to_body() for role in self.roles],
            "parameters": [parameter.to_body() for parameter in self.parameters],
            "messages": [message.to_body() for message in self.messages],
        }
        # Omit roleTypes when empty (DOC-11).
        if len(self.role_types) > 0:
            body["roleTypes"] = [role_type.to_body() for role_type in self.role_types]
        # Omit kinds when empty (DOC-11).
        if len(self.kinds) > 0:
            body["kinds"] = list(self.kinds)
        return body

    # -- Whole-protocol specification rules (sections 5 and 6) -------------------

    def _check_rules(self) -> None:
        """Run all whole-protocol validation checks in specification order, stopping at the first violation.

        ``PRO-1`` is the general refusal requirement; ``PRO-4`` (identifier
        syntax) is checked via :func:`~charter.model.models.check_name`; single-part
        rules (``PAR-2``–``PAR-6`` and distinct endpoints in ``MSG-1``) are
        checked in component constructors.
        """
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
        """Enforce PRO-2: protocol must declare at least two roles and at least one message [BSPL L1]."""
        if len(self.roles) < 2:
            raise RuleBroken("PRO-2", f"Protocol '{self.name}' must have two or more roles")
        if len(self.messages) == 0:
            raise RuleBroken("PRO-2", f"Protocol '{self.name}' must have one or more messages")

    def _check_pro_3(self) -> None:
        """Enforce PRO-3: role, parameter, and message names must each be unique."""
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
        """Map each declared role type name to its direct supertype name."""
        return {role_type.name: role_type.extends for role_type in self.role_types}

    def _check_rol_1(self) -> None:
        """Enforce ROL-1: every role's type must be ``Agent`` or a declared role type."""
        declared = self._declared_role_types()
        for role in self.roles:
            if role.type != AGENT and role.type not in declared:
                raise RuleBroken(
                    "ROL-1", f"Role '{role.name}': the role type '{role.type}' is neither '{AGENT}' nor declared", _about_role(role.name),
                )

    def _check_rol_2(self) -> None:
        """Enforce ROL-2: ``Agent`` cannot be redeclared, and declared role types must be unique."""
        seen: set[str] = set()
        for role_type in self.role_types:
            if role_type.name == AGENT:
                raise RuleBroken("ROL-2", f"Role type '{AGENT}' is built in and cannot be declared", _about_role_type(AGENT))
            if role_type.name in seen:
                raise RuleBroken("ROL-2", f"Role type '{role_type.name}' is declared twice", _about_role_type(role_type.name))
            seen.add(role_type.name)

    def _check_rol_3(self) -> None:
        """Enforce ROL-3: declared role types must form an acyclic hierarchy rooted at ``Agent``."""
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
        """Enforce TYP-5: kinds must be valid unique names (``PRO-4``) and every ``Ref<K>`` must reference a declared kind."""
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
        """Enforce PAR-1: protocol must declare at least one key parameter [BSPL section 2, "Uniqueness"; BSPL L3]."""
        if len(self._key_names()) == 0:
            raise RuleBroken("PAR-1", "Protocol must have at least one key parameter")

    def _check_par_7(self) -> None:
        """Enforce PAR-7: any external parameter requires at least one external key [LoST III-C; BSPL 3.3]."""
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
        """Enforce PAR-8: any role referenced by a parameter must be declared in the protocol."""
        roles = {role.name for role in self.roles}
        for parameter in self.parameters:
            if parameter.role is not None and parameter.role not in roles:
                raise RuleBroken("PAR-8", f"Parameter '{parameter.name}': role '{parameter.role}' not in roles", _about_parameter(parameter.name))

    def _check_msg_1(self) -> None:
        """Enforce MSG-1: message sender and receiver must be declared roles (distinctness is checked in ``MessageDefinition``)."""
        roles = {role.name for role in self.roles}
        for message in self.messages:
            if message.sender not in roles:
                raise RuleBroken("MSG-1", f"Message '{message.name}': sender '{message.sender}' not in roles", _about_message(message.name))
            if message.receiver not in roles:
                raise RuleBroken(
                    "MSG-1", f"Message '{message.name}': receiver '{message.receiver}' not in roles", _about_message(message.name),
                )

    def _check_msg_2(self) -> None:
        """Enforce MSG-2: message parameters must be declared and not duplicated with the same adornment (conflicting adornments violate ``MSG-3``)."""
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
        """Enforce MSG-3: a parameter may carry at most one adornment within a message."""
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
        """Enforce MSG-4: every message must carry at least one key parameter [BSPL L3]."""
        keys = self._key_names()
        for message in self.messages:
            carries_a_key = False
            for carried in message.parameters:
                if carried.name in keys:
                    carries_a_key = True
            if not carries_a_key:
                raise RuleBroken("MSG-4", f"Message '{message.name}' carries no key parameter", _about_message(message.name))

    def _check_msg_5(self) -> None:
        """Enforce MSG-5: no message may adorn a key parameter as ``nil`` [LoST III-C]."""
        keys = self._key_names()
        for message in self.messages:
            for carried in message.parameters:
                if carried.adornment is Adornment.NIL and carried.name in keys:
                    raise RuleBroken(
                        "MSG-5", f"Message '{message.name}': key '{carried.name}' must not be adorned nil", _about_message(message.name),
                    )

    def _check_msg_6(self) -> None:
        """Enforce MSG-6: external parameters may only be adorned ``in`` [BSPL section 3.3]."""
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
        """Enforce MSG-7: every non-external parameter must be adorned ``out`` by at least one message [BSPL section 3.3]."""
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
        """Enforce MSG-8: protocol must satisfy key integrity [LoST III-C].

        Every producer of a non-key parameter must carry the same key set (its
        home), and every message mentioning that parameter must carry its home
        keys. Reports the first violation from :class:`~charter.model.integrity.KeyIntegrity`.
        """
        violations = self.key_integrity().violations
        if violations:
            first = violations[0]
            raise RuleBroken("MSG-8", first.sentence, first.subject)

    def _check_msg_9(self) -> None:
        """Enforce MSG-9: every message must carry every entry key of the protocol.

        Departs from BSPL L3 (which requires only one key per message) so that
        every message uniquely identifies its enactment for per-enactment
        records. Keys carried by a message are always ``in`` or ``out`` (``MSG-5``).
        """
        entry = self.entry_keys()
        for message in self.messages:
            carried = {parameter.name for parameter in message.parameters}
            for key in entry:
                if key not in carried:
                    raise RuleBroken(
                        "MSG-9", f"Message '{message.name}' does not have the entry key '{key}'", _about_message(message.name),
                    )

    # -- Protocol queries --------------------------------------------------------

    def key_integrity(self) -> KeyIntegrity:
        """Return :class:`~charter.model.integrity.KeyIntegrity` (homes and places) for this protocol.

        Always violation-free because ``MSG-8`` is enforced at construction.
        """
        return KeyIntegrity(self.parameters, self.messages)

    def entry_keys(self) -> list[str]:
        """Return canonically sorted entry key names (specification section 4).

        Includes every external key and every key adorned ``out`` by a message
        that takes no key as ``in``. Each record binds a single value per entry
        key, and every message carries all entry keys (``MSG-9``).
        """
        keys = {parameter.name for parameter in self.parameters if parameter.key}
        entry = {parameter.name for parameter in self.parameters if parameter.key and parameter.external}
        for message in self.messages:
            inputs = [carried.name for carried in message.parameters if carried.adornment is Adornment.IN]
            outputs = [carried.name for carried in message.parameters if carried.adornment is Adornment.OUT]
            if not keys.intersection(inputs):
                entry |= keys.intersection(outputs)
        return sorted_names(entry)

    def role_type_chain(self, name: str) -> list[str]:
        """Return the inheritance chain ``[name, ..., "Agent"]`` for role type ``name``."""
        extends = {t.name: t.extends for t in self.role_types}
        chain = [name]
        while chain[-1] != AGENT:
            chain.append(extends[chain[-1]])
        return chain

    def parameter(self, name: str) -> ParameterDefinition:
        """Return the :class:`ParameterDefinition` named ``name``, raising ``KeyError`` if absent."""
        for p in self.parameters:
            if p.name == name:
                return p
        raise KeyError(name)

    def key_parameters(self) -> list[ParameterDefinition]:
        """Return all key :class:`ParameterDefinition` objects in canonical name order."""
        return [p for p in self.parameters if p.key]


def _about_role(name: str) -> Subject:
    """Build a :class:`Subject` targeting role ``name``."""
    return Subject(SubjectKind.ROLE, name)


def _about_role_type(name: str) -> Subject:
    """Build a :class:`Subject` targeting role type ``name``."""
    return Subject(SubjectKind.ROLE_TYPE, name)


def _about_message(name: str) -> Subject:
    """Build a :class:`Subject` targeting message ``name``."""
    return Subject(SubjectKind.MESSAGE, name)


def _about_parameter(name: str) -> Subject:
    """Build a :class:`Subject` targeting parameter ``name``."""
    return Subject(SubjectKind.PARAMETER, name)


def _check_order(names: list[str], what: str) -> None:
    """Raise :class:`RuleBroken` (``DOC-10``) if ``names`` is not in canonical name order."""
    if names != sorted_names(names):
        raise RuleBroken(DOC_10, f"the body, {what}: the list is not in the order of names")


def _check_order_of_fields(described: Mapping[str, Any], what: str) -> None:
    """Recursively verify that all nested struct field lists in ``described`` are canonically sorted."""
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
            # Enum value order is semantically significant and not sorted by name.
            return
        case unknown:
            raise ValueError(f"{what}: the 'type' '{unknown}' is not one a type has")


def _difference(canonical: Any, given: Any, at: str) -> str | None:
    """Return a diagnostic describing the first canonical-order difference between ``canonical`` and ``given``, or ``None`` if equal."""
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
