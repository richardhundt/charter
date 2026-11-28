"""Lower a charter :class:`Module` to :class:`flint.model.protocol.Protocol`.

The compiler is the test of the promise that charter is sugar over BSPL:
every construct lowers to the protocol model the engine already runs.

Lowering, per protocol:

1. resolve role types and binding types against the module's declarations
   and the built-ins (sections 6 and 7), and the kind ``K`` of every
   ``Ref<K>`` against the kinds the module declares;
2. expand ``include`` declarations, alpha-renaming each component into its
   namespace, and fold ``aliases``/``align`` into equivalence classes with
   a canonical name each (section 16.6);
3. check the composition for type, key and role-type compatibility
   (section 16.5);
4. emit the flat ``Protocol``, listing the declared kinds its references name.

A charter that is refused raises :class:`CharterError`, which names the
rule of the specification that is broken and the place of the declaration.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, get_args

from flint.model import models as mt
from flint.model.models import (
    DIGITS_ARGUMENTS,
    Designation,
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    AGENT,
    RoleDefinition,
    RoleTypeDefinition,
    ScalarName,
    BUILTIN_ANNOTATIONS,
    digits_refusal,
    nilable_refusal,
    personal_refusal,
    ref_types,
)
from flint.model.protocol import Protocol
from flint.ail.ast import (
    Adornment,
    DecimalType,
    EnumType,
    ListType,
    Module,
    NamedType,
    OptionalType,
    ProtocolDecl,
    StructType,
    RefType,
    TypeExpr,
)
from flint.ail.errors import CHARTER_RULE, CharterError, Span
from flint.document import protocol_document
from flint.model.values import parse_json_text
from flint.ail.grammar import ANNOTATION_KEYWORD, KIND_KEYWORD

# The built-in scalars.  ``Text``, which the platform had beside ``String``, is not one.
BUILTIN_TYPES: frozenset[str] = frozenset(get_args(mt.ScalarName))


# Binding annotations the core compiler understands.  ``@key`` marks a key.
# ``@fresh`` is not one: it meant nothing, and a key that a message makes is
# said by ``out`` (Richard, 2026-11-27).  ``@external`` is the spelling of a protocol-level
# ``in`` binding (one supplied from outside the enactment, such as a task id
# the enactment is started with), which the spec has no syntax for yet.
# ``@role(Name)`` is likewise this implementation's: the binding's value names
# the participant who takes role ``Name`` (the engine binds the role when the
# value is produced).  ``@private`` marks a BSPL private parameter: bound and
# known like any other, but outside the protocol's public interface, so
# completion does not wait for it.  A key is public, and some message must
# bind a private binding ``out`` (BSPL's well-formedness rule).  ``@nilable``
# marks a public non-key binding a complete enactment may leave unbound (spec
# 0.4 R-9.11-1); it is refused on a key, a private and an ``@external``
# binding (R-9.11-2 to R-9.11-4).  ``@personal`` marks a binding whose values
# are personal data: it is never a key, and that is all the compiler reads
# into it (Flint, 2026-11-25).
#
# Any other annotation is one the charter declares, ``annotation retention;``,
# and a binding then carries as ``@retention`` or ``@retention(<JSON>)``.  The
# compiler passes it through as data and reads nothing into it; a name that
# is neither built in nor declared is refused, so a misspelt ``@privat`` is
# an error and not a silent tag.  Nothing registers with the compiler and
# nothing runs inside it: whoever wants to check a protocol by its
# annotations runs a function of their own over the compiled protocol.
KNOWN_ANNOTATIONS = BUILTIN_ANNOTATIONS

# The one built-in role type, and the top one: every other is declared
# (``roleType Human``), and extends Agent when it names no other type.
BUILTIN_ROLE_TYPES: frozenset[str] = frozenset({AGENT})


# --- Flat intermediate form -------------------------------------------------


@dataclass(frozen=True)
class _Role:
    name: str
    type: str  # charter role type name, resolved later
    span: Span | None


@dataclass(frozen=True)
class _Param:
    name: str
    type: TypeExpr  # alias-expanded
    key: bool
    external: bool  # ``@external``: provided from outside the enactment
    role: str | None  # ``@role(Name)``: the value names Name's participant
    span: Span | None
    private: bool = False  # ``@private``: not part of the public interface (BSPL)
    nilable: bool = False  # ``@nilable``: a complete enactment may leave it unbound (R-9.11-1)
    personal: bool = False  # ``@personal``: its values are personal data; never a key
    annotations: tuple[tuple[str, Any], ...] = ()  # declared annotations, passed through: (name, JSON argument or None)


@dataclass(frozen=True)
class _Message:
    name: str
    sender: str
    receiver: str
    params: tuple[tuple[Adornment, str], ...]
    doc: str
    span: Span | None


@dataclass
class _Flat:
    """A protocol after includes are expanded and aliases folded."""

    roles: dict[str, _Role] = field(default_factory=dict)
    params: dict[str, _Param] = field(default_factory=dict)
    messages: list[_Message] = field(default_factory=list)


# --- Compiler ---------------------------------------------------------------


class Compiler:
    """Compiles the protocols of one module.

    ``library`` supplies further modules whose protocols, types and role
    types are available to this one (for ``include`` and for type names);
    the module's own declarations take precedence.
    """

    def __init__(
        self,
        module: Module,
        library: Sequence[Module] | None = None,
        *,
        source: str | None = None,
    ) -> None:
        self.module = module
        self.library = list(library or [])
        self.source = source if source is not None else module.source
        self._type_aliases: dict[str, TypeExpr] = {}
        self._kinds: set[str] = set()
        self._annotations: set[str] = set()
        self._role_type_bases: dict[str, str] = {}
        self._role_type_metadata: dict[str, dict[str, Any]] = {}
        self._flat_cache: dict[str, _Flat] = {}
        # Declaration object -> the source text its spans index into.
        self._origin: dict[int, str | None] = {}
        self._collect_declarations()

    # -- public ------------------------------------------------------------

    def compile_all(self) -> dict[str, Protocol]:
        return {p.name: self.compile(p.name) for p in self.module.protocols}

    def compile_all_documents(self) -> dict[str, dict[str, Any]]:
        return {p.name: self.compile_document(p.name) for p in self.module.protocols}

    def compile(self, name: str) -> Protocol:
        """The protocol *name* of the charter: what the body of its document
        describes, with its lists in the order the charter declares them."""
        return self._compiled(name)[0]

    def compile_document(self, name: str) -> dict[str, Any]:
        """The protocol document of the protocol *name*, without a verdict:
        the body, and a head with the hash, the entries of the role types,
        the instructions of the messages and the passed-through annotations
        of the parameters.  This is what a compiler makes."""
        return self._compiled(name)[1]

    def _compiled(self, name: str) -> tuple[Protocol, dict[str, Any]]:
        decl = self._find_protocol(name, None)
        flat = self._flatten(decl, ())
        try:
            protocol, head = self._emit(decl, flat)
            document = protocol_document(protocol, head)
        except CharterError:
            raise
        except mt.RuleBroken as broken:
            # A rule that only the model or the document checks: the refusal
            # is their sentence and their rule, with the place every other
            # refusal has.  Where they name the rule of the form of a
            # document, the charter is what is at fault.
            rule = broken.rules[0]
            if rule == mt.FORM_RULE:
                rule = CHARTER_RULE
            raise self._error(rule, str(broken), decl.span) from None
        return protocol, document

    # -- declarations ------------------------------------------------------

    def _error(self, rule: str, message: str, span: Span | None, source: str | None = None) -> CharterError:
        return CharterError(rule, message, span, self.source if source is None else source)

    def _collect_declarations(self) -> None:
        """Gather types, kinds and role types from the module, then
        the library.

        A library declaration never shadows a local one; the same type or
        role type name in two library modules is an error rather than a
        silent pick.  Kinds are nominal and have no body, so the same kind
        declared in several modules is one kind.  A name is a type or a kind,
        never both.
        """
        library_type_owner: dict[str, Module] = {}
        library_role_type_owner: dict[str, Module] = {}
        for t in self.module.types:
            if t.name in BUILTIN_TYPES or t.name in self._type_aliases:
                raise self._error(CHARTER_RULE, f"type '{t.name}' is already declared", t.span)
            self._type_aliases[t.name] = t.type
            self._origin[id(t)] = self.module.source
        local_kinds: set[str] = set()
        for k in self.module.kinds:
            if k.name in local_kinds:
                raise self._error(CHARTER_RULE, f"{KIND_KEYWORD} '{k.name}' is already declared", k.span)
            local_kinds.add(k.name)
        # Annotations are nominal and have no body, as kinds are: the same
        # one declared in several modules is one annotation.
        local_annotations: set[str] = set()
        for a in self.module.annotations:
            if a.name in local_annotations:
                raise self._error(CHARTER_RULE, f"{ANNOTATION_KEYWORD} '{a.name}' is already declared", a.span)
            local_annotations.add(a.name)
        for module in (self.module, *self.library):
            for a in module.annotations:
                if a.name in BUILTIN_ANNOTATIONS:
                    raise self._error(CHARTER_RULE, f"{ANNOTATION_KEYWORD} '{a.name}' is a built-in annotation", a.span, module.source,
                    )
                self._annotations.add(a.name)
        for rt in self.module.role_types:
            # ROL-2: Agent is built in, and a role type is declared once.
            if rt.name in BUILTIN_ROLE_TYPES or rt.name in self._role_type_bases:
                raise self._error("ROL-2", f"roleType '{rt.name}' is already declared", rt.span)
            self._role_type_bases[rt.name] = rt.base or AGENT
            self._role_type_metadata[rt.name] = self._role_type_body(rt, self.module.source)
            self._origin[id(rt)] = self.module.source
        for p in self.module.protocols:
            self._origin[id(p)] = self.module.source
        for module in self.library:
            for t in module.types:
                if t.name in BUILTIN_TYPES or t.name in library_type_owner:
                    raise self._error(CHARTER_RULE, f"type '{t.name}' is declared twice in the library", t.span, module.source)
                library_type_owner[t.name] = module
                if t.name not in self._type_aliases:
                    self._type_aliases[t.name] = t.type
                    self._origin[id(t)] = module.source
            for rt in module.role_types:
                if rt.name in BUILTIN_ROLE_TYPES or rt.name in library_role_type_owner:
                    raise self._error(CHARTER_RULE, f"roleType '{rt.name}' is declared twice in the library", rt.span, module.source)
                library_role_type_owner[rt.name] = module
                if rt.name not in self._role_type_bases:
                    self._role_type_bases[rt.name] = rt.base or AGENT
                    self._role_type_metadata[rt.name] = self._role_type_body(rt, module.source)
                    self._origin[id(rt)] = module.source
            for p in module.protocols:
                self._origin.setdefault(id(p), module.source)
        for module in (self.module, *self.library):
            for e in module.kinds:
                if e.name in BUILTIN_TYPES:
                    raise self._error(CHARTER_RULE, f"{KIND_KEYWORD} '{e.name}' is a built-in type", e.span, module.source)
                if e.name in self._type_aliases:
                    raise self._error(CHARTER_RULE,
                        f"{KIND_KEYWORD} '{e.name}' is already declared as a type; a name is a type or a kind, not both",
                        e.span, module.source,
                    )
                self._kinds.add(e.name)
        for module in (self.module, *self.library):
            for rt in module.role_types:
                self._role_type_chain(rt.name, rt.span)  # bases exist, no cycles
            for t in module.types:
                self._check_digits(self._expand_type(t.type, t.span, (), module.source), f"type '{t.name}'", t.span, module.source)

    def _find_protocol(self, name: str, span: Span | None) -> ProtocolDecl:
        for module in (self.module, *self.library):
            for p in module.protocols:
                if p.name == name:
                    return p
        raise self._error(CHARTER_RULE, f"protocol '{name}' is not declared or in the library", span)

    # -- types -------------------------------------------------------------

    def _expand_type(
        self, t: TypeExpr, span: Span | None, seen: tuple[str, ...], source: str | None = None,
    ) -> TypeExpr:
        """Replace type aliases by their definitions, recursively, and check
        the kind of each ``Ref<K>``.  *source* is the text *span* indexes
        into, when it is not the one being compiled."""
        if isinstance(t, NamedType):
            if t.name in BUILTIN_TYPES:
                return t
            if t.name in self._type_aliases:
                if t.name in seen:
                    raise self._error(CHARTER_RULE, f"type '{t.name}' is defined in terms of itself", span, source)
                return self._expand_type(self._type_aliases[t.name], span, (*seen, t.name), source)
            if t.name in self._kinds:
                raise self._error(CHARTER_RULE,
                    f"'{t.name}' is a kind, not a type; a binding refers to one as Ref<{t.name}>",
                    span, source,
                )
            raise self._error(CHARTER_RULE, f"unknown type '{t.name}'", span, source)
        if isinstance(t, OptionalType):
            return OptionalType(self._expand_type(t.inner, span, seen, source))
        if isinstance(t, ListType):
            return ListType(self._expand_type(t.inner, span, seen, source))
        if isinstance(t, StructType):
            return StructType(tuple((n, self._expand_type(ft, span, seen, source)) for n, ft in t.fields))
        if isinstance(t, EnumType):
            repeated = next((v for i, v in enumerate(t.values) if v in t.values[:i]), None)
            if repeated is not None:
                raise self._error(CHARTER_RULE, f"enumeration repeats the value {repeated!r}", span, source)
            return t
        if isinstance(t, DecimalType):
            # Two spellings of one number are one type (``Decimal(012, 2)``).
            digits = self._digits(t)
            return t if isinstance(digits, str) else DecimalType((str(digits[0]), str(digits[1])))
        self._check_ref_kind(t, span, source)
        return t

    @staticmethod
    def _digits(t: DecimalType) -> tuple[int, int] | str:
        """``Decimal(p, s)``'s digits, or why they are not (record 0030):
        two whole numbers, the precision at least 1, the scale from 0 to it
        (:func:`~flint.model.models.digits_refusal`, the model's wording)."""
        if len(t.args) != 2 or not all(re.fullmatch(r"[0-9]+", a) for a in t.args):
            return f"Decimal({', '.join(t.args)}): {DIGITS_ARGUMENTS}"
        precision, scale = int(t.args[0]), int(t.args[1])
        return digits_refusal(precision, scale) or (precision, scale)

    def _check_digits(self, t: TypeExpr, owner: str, span: Span | None, source: str | None = None) -> None:
        """Refuse a ``Decimal(p, s)`` anywhere in the expanded *t* whose
        digits are not, naming *owner* (``binding 'amount'``, ``type 'Money'``)."""
        if isinstance(t, DecimalType):
            digits = self._digits(t)
            if isinstance(digits, str):
                raise self._error(CHARTER_RULE, f"{owner}: {digits}", span, source)
        elif isinstance(t, OptionalType | ListType):
            self._check_digits(t.inner, owner, span, source)
        elif isinstance(t, StructType):
            for _, ft in t.fields:
                self._check_digits(ft, owner, span, source)

    def _check_ref_kind(self, t: RefType, span: Span | None, source: str | None) -> None:
        """``K`` is a kind the charter declares.  None is built in, so a
        mistyped kind is noticed."""
        if t.of in self._kinds:
            return
        raise self._error(CHARTER_RULE,
            f"unknown kind '{t.of}' in Ref<{t.of}>: declare it with '{KIND_KEYWORD} {t.of};'",
            span, source,
        )

    @staticmethod
    def _lower_type(t: TypeExpr) -> mt.ParamType:
        """Map an alias-expanded syntax type to the model's declared type."""
        if isinstance(t, NamedType):
            name: ScalarName = t.name  # type: ignore[assignment]  # validated against BUILTIN_TYPES
            return mt.ScalarType(name=name)
        if isinstance(t, OptionalType):
            return mt.OptionalType(inner=Compiler._lower_type(t.inner))
        if isinstance(t, ListType):
            return mt.ListType(item=Compiler._lower_type(t.inner))
        if isinstance(t, RefType):
            return mt.RefType(of=t.of)
        if isinstance(t, EnumType):
            return mt.EnumType(values=list(t.values))
        if isinstance(t, DecimalType):
            return mt.ScalarType(name="Decimal", precision=int(t.args[0]), scale=int(t.args[1]))
        return mt.StructType(fields=[
            mt.StructField(name=n, type=Compiler._lower_type(ft)) for n, ft in t.fields
        ])

    @staticmethod
    def _types_compatible(a: TypeExpr, b: TypeExpr) -> TypeExpr | None:
        """Section 16.5: equal, or ``T`` into ``T?``.  Returns the joined type."""
        if a == b:
            return a
        if isinstance(a, OptionalType) and a.inner == b:
            return a
        if isinstance(b, OptionalType) and b.inner == a:
            return b
        return None

    # -- role types --------------------------------------------------------

    def _role_type_body(self, rt: Any, source: str | None) -> dict[str, Any]:
        """The entries of a ``roleType`` declaration's body, by name.  An
        entry written twice is refused."""
        body: dict[str, Any] = {}
        for key, value in rt.metadata:
            if key in body:
                raise self._error(CHARTER_RULE, f"roleType '{rt.name}' gives the entry '{key}' twice", rt.span, source,
                )
            body[key] = value
        return body

    def _role_type_chain(self, name: str, span: Span | None) -> list[str]:
        """``[name, base, ..., "Agent"]`` for a role type."""
        chain = [name]
        current = name
        while current not in BUILTIN_ROLE_TYPES:
            if current not in self._role_type_bases:
                # ROL-1 for the type of a role; ROL-3 for the type that a
                # declared type extends.
                rule = "ROL-1" if current == name else "ROL-3"
                raise self._error(rule, f"unknown role type '{current}'", span)
            current = self._role_type_bases[current]
            if current in chain:
                raise self._error("ROL-3", f"roleType '{name}' extends itself", span)
            chain.append(current)
        return chain

    def _role_types_compatible(self, a: str, b: str, span: Span | None) -> str | None:
        """Section 16.5: equal, or one a declared subtype of the other.

        Returns the more specific of the two.
        """
        if a == b:
            return a
        if b in self._role_type_chain(a, span):
            return a
        if a in self._role_type_chain(b, span):
            return b
        return None

    # -- flattening --------------------------------------------------------

    def _flatten(self, decl: ProtocolDecl, stack: tuple[str, ...]) -> _Flat:
        if decl.name in self._flat_cache:
            return self._flat_cache[decl.name]
        outer_source = self.source
        self.source = self._origin.get(id(decl), outer_source)
        try:
            return self._flatten_in_source(decl, stack)
        finally:
            self.source = outer_source

    def _flatten_in_source(self, decl: ProtocolDecl, stack: tuple[str, ...]) -> _Flat:
        if decl.name in stack:
            raise self._error(CHARTER_RULE, f"protocol '{decl.name}' includes itself via {' -> '.join(stack)}", decl.span)

        flat = _Flat()
        self._add_own_declarations(decl, flat)

        if decl.includes or decl.aliases or decl.aligns:
            self._compose(decl, flat, stack)

        self._check_messages(decl, flat)
        self._flat_cache[decl.name] = flat
        return flat

    def _annotation_argument(self, binding: str, name: str, raw: str | None, span: Span | None) -> Any:
        """The argument of a passed-through annotation: nothing, written
        ``@name``, or one JSON value between the parens.  ``null`` is not an
        argument: an annotation with none is written without parens."""
        if raw is None:
            return None
        try:
            argument = parse_json_text(raw)
        except ValueError:
            raise self._error(CHARTER_RULE, f"binding '{binding}': the argument of '@{name}' is one JSON value, not {raw.strip()!r}", span,
            ) from None
        if argument is None:
            raise self._error(CHARTER_RULE, f"binding '{binding}': '@{name}(null)' has no argument; write '@{name}'", span,
            )
        return argument

    def _add_own_declarations(self, decl: ProtocolDecl, flat: _Flat) -> None:
        for r in decl.roles:
            if r.name in flat.roles:
                raise self._error("PRO-3", f"role '{r.name}' is declared twice", r.span)
            self._role_type_chain(r.type, r.span)
            flat.roles[r.name] = _Role(r.name, r.type, r.span)
        for b in decl.bindings:
            if b.name in flat.params:
                raise self._error("PRO-3", f"binding '{b.name}' is declared twice", b.span)
            passed: dict[str, Any] = {}
            for a in b.annotations:
                if a.name in KNOWN_ANNOTATIONS:
                    continue
                if a.name not in self._annotations:
                    raise self._error(CHARTER_RULE,
                        f"binding '{b.name}': unknown annotation '@{a.name}'; "
                        f"one that is not built in is declared first, as in '{ANNOTATION_KEYWORD} {a.name};'",
                        b.span,
                    )
                if a.name in passed:
                    raise self._error(CHARTER_RULE, f"binding '{b.name}': '@{a.name}' is written twice", b.span)
                passed[a.name] = self._annotation_argument(b.name, a.name, a.args, b.span)
            for a in b.annotations:
                if a.name in ("key", "external", "private", "nilable") and a.args is not None:
                    raise self._error(CHARTER_RULE, f"binding '{b.name}': @{a.name} takes no argument", b.span)
            external = any(a.name == "external" for a in b.annotations)
            personal = False
            for a in b.annotations:
                if a.name == "personal":
                    if a.args is not None:
                        raise self._error(CHARTER_RULE, f"binding '{b.name}': @personal takes no argument", b.span)
                    personal = True
            reason = personal_refusal(personal, b.is_key)
            if reason is not None:
                raise self._error("PAR-5", f"binding '{b.name}': {reason}", b.span)
            private = any(a.name == "private" for a in b.annotations)
            if private and b.is_key:
                raise self._error("PAR-2", f"binding '{b.name}': a key is public and cannot be @private", b.span)
            nilable = any(a.name == "nilable" for a in b.annotations)
            reason = nilable_refusal(nilable, b.is_key, private, external)
            if reason is not None:
                # PAR-3: a key is not nilable.  PAR-6: a nilable parameter
                # is neither private nor external.
                rule = "PAR-3" if b.is_key else "PAR-6"
                raise self._error(rule, f"binding '{b.name}': {reason}", b.span)
            expanded = self._expand_type(b.type, b.span, ())
            self._check_digits(expanded, f"binding '{b.name}'", b.span)
            if b.is_key and isinstance(expanded, OptionalType):
                raise self._error("PAR-4", f"key '{b.name}' cannot have an optional type", b.span)
            role: str | None = None
            for a in b.annotations:
                if a.name == "role":
                    if not a.args or not mt.is_part(a.args.strip()):
                        raise self._error(CHARTER_RULE, f"binding '{b.name}': @role needs a role name, as in @role(Worker)", b.span)
                    role = a.args.strip()
            flat.params[b.name] = _Param(
                b.name, expanded, b.is_key, external, role, b.span, private, nilable, personal, tuple(sorted(passed.items())),
            )
        for m in decl.messages:
            qualified = m.name
            if any(x.name == qualified for x in flat.messages):
                raise self._error("PRO-3", f"message '{m.name}' is declared twice", m.span)
            seen: dict[str, Any] = {}
            for p in m.params:
                if p.name in seen:
                    # MSG-3 when the two adornments differ; MSG-2 when the
                    # parameter is written twice with one adornment.
                    rule = "MSG-2" if seen[p.name] is p.adornment else "MSG-3"
                    raise self._error(rule, f"'{p.name}' appears twice in message '{m.name}'", p.span)
                seen[p.name] = p.adornment
            flat.messages.append(_Message(
                qualified, m.sender, m.receiver,
                tuple((p.adornment, p.name) for p in m.params), m.doc, m.span,
            ))

    def _compose(self, decl: ProtocolDecl, flat: _Flat, stack: tuple[str, ...]) -> None:
        """Section 16.6: expand includes, alpha-rename, fold aliases."""
        # 1-2. Expand and namespace each component.
        namespaces: dict[str, _Flat] = {}
        for inc in decl.includes:
            if inc.alias in namespaces:
                raise self._error(CHARTER_RULE, f"include alias '{inc.alias}' is used twice", inc.span)
            component = self._flatten(self._find_protocol(inc.protocol, inc.span), (*stack, decl.name))
            namespaces[inc.alias] = component

        def kind_of(qualified: str, span: Span) -> tuple[str, str, str]:
            """(kind, namespace, local) for a member reference."""
            ns, _, local = qualified.rpartition(".")
            if ns:
                if ns not in namespaces:
                    raise self._error(CHARTER_RULE, f"'{ns}' is not an include alias", span)
                target = namespaces[ns]
            else:
                target = flat
            if local in target.roles:
                return ("role", ns, local)
            if local in target.params:
                return ("binding", ns, local)
            raise self._error(CHARTER_RULE, f"'{qualified}' names neither a role nor a binding", span)

        # 4. Equivalence classes.  canonical[(ns, local)] -> canonical name
        canonical: dict[tuple[str, str], str] = {}
        class_kind: dict[str, str] = {}
        class_members: dict[str, list[tuple[str, str, Span]]] = {}
        order: list[str] = []

        def unite(name: str, members: list[tuple[str, str, Span]], kind: str, span: Span) -> None:
            if name in class_kind and class_kind[name] != kind:
                raise self._error(CHARTER_RULE, f"'{name}' aliases both a role and a binding", span)
            class_kind[name] = kind
            if name not in class_members:
                class_members[name] = []
                order.append(name)
            for ns, local, mspan in members:
                key = (ns, local)
                if key in canonical and canonical[key] != name:
                    raise self._error(CHARTER_RULE,
                        f"'{ns + '.' if ns else ''}{local}' is already aliased as '{canonical[key]}'",
                        mspan,
                    )
                canonical[key] = name
                class_members[name].append((ns, local, mspan))

        for a in decl.aliases:
            kinds = [kind_of(m, a.span) for m in a.members]
            kind = kinds[0][0]
            if any(k[0] != kind for k in kinds):
                raise self._error(CHARTER_RULE, f"alias '{a.name}' mixes roles and bindings", a.span)
            own_kind = "role" if a.name in flat.roles else "binding" if a.name in flat.params else None
            if own_kind is not None and own_kind != kind:
                raise self._error(CHARTER_RULE, f"alias '{a.name}' collides with a declared {own_kind}", a.span)
            members = [(ns, local, a.span) for _, ns, local in kinds]
            if own_kind is not None:
                members.append(("", a.name, a.span))
            unite(a.name, members, kind, a.span)

        for al in decl.aligns:
            lk = kind_of(al.left, al.span)
            rk = kind_of(al.right, al.span)
            if lk[0] != rk[0]:
                raise self._error(CHARTER_RULE, f"'{al.left}' and '{al.right}' are not the same kind", al.span)
            existing = canonical.get((lk[1], lk[2])) or canonical.get((rk[1], rk[2]))
            name = existing or al.left
            unite(name, [(lk[1], lk[2], al.span), (rk[1], rk[2], al.span)], lk[0], al.span)

        # 5-6. Build the renamed, merged declarations and validate classes.
        def rename(ns: str, local: str) -> str:
            return canonical.get((ns, local), f"{ns}.{local}" if ns else local)

        merged_roles: dict[str, _Role] = {}
        merged_params: dict[str, _Param] = {}

        def merge_role(name: str, role: _Role, span: Span | None) -> None:
            if name not in merged_roles:
                merged_roles[name] = _Role(name, role.type, span or role.span)
                return
            joined = self._role_types_compatible(merged_roles[name].type, role.type, span)
            if joined is None:
                raise self._error(CHARTER_RULE,
                    f"role '{name}' aliases incompatible role types "
                    f"'{merged_roles[name].type}' and '{role.type}'",
                    span,
                )
            merged_roles[name] = _Role(name, joined, span or role.span)

        def merge_param(name: str, param: _Param, span: Span | None) -> None:
            if name not in merged_params:
                merged_params[name] = _Param(
                    name, param.type, param.key, param.external, param.role, span or param.span,
                    param.private, param.nilable, param.personal, param.annotations,
                )
                return
            current = merged_params[name]
            joined = self._types_compatible(current.type, param.type)
            if joined is None:
                raise self._error(CHARTER_RULE, f"binding '{name}' aliases incompatible types", span)
            if current.key != param.key:
                raise self._error(CHARTER_RULE, f"binding '{name}' aliases a key with a non-key", span)
            # The annotations of both, each once; one name with two arguments is refused.
            carried = dict(current.annotations)
            for annotation, argument in param.annotations:
                if annotation in carried and carried[annotation] != argument:
                    raise self._error(CHARTER_RULE, f"binding '{name}' aliases two arguments of '@{annotation}'", span,
                    )
                carried[annotation] = argument
            merged_params[name] = _Param(
                name, joined, current.key, current.external and param.external,
                current.role or param.role, span or param.span,
                # Aliasing a private binding with a public one makes it public.
                current.private and param.private,
                # Nilable only when every member of the class is (R-9.11-6).
                current.nilable and param.nilable,
                # Personal when any member of the class is: the data is the same data.
                current.personal or param.personal,
                tuple(sorted(carried.items())),
            )

        # Aliased classes first, in declaration order: this fixes the
        # composite key order (section 16.5) and role order.
        for name in order:
            for ns, local, span in class_members[name]:
                target = namespaces[ns] if ns else flat
                if class_kind[name] == "role":
                    merge_role(name, target.roles[local], span)
                else:
                    merge_param(name, target.params[local], span)
        # Then the composite's own declarations and each component's rest.
        for local, role in flat.roles.items():
            merge_role(rename("", local), role, role.span)
        for local, param in flat.params.items():
            merge_param(rename("", local), param, param.span)
        for ns, component in namespaces.items():
            for local, role in component.roles.items():
                merge_role(rename(ns, local), role, None)
            for local, param in component.params.items():
                renamed = param if param.role is None else _Param(
                    param.name, param.type, param.key, param.external, rename(ns, param.role), param.span,
                    param.private, param.nilable, param.personal, param.annotations,
                )
                merge_param(rename(ns, local), renamed, None)

        merged_messages: list[_Message] = [
            _Message(
                m.name, rename("", m.sender), rename("", m.receiver),
                tuple((ad, rename("", p)) for ad, p in m.params), m.doc, m.span,
            )
            for m in flat.messages
        ]
        for ns, component in namespaces.items():
            for m in component.messages:
                merged_messages.append(_Message(
                    f"{ns}.{m.name}", rename(ns, m.sender), rename(ns, m.receiver),
                    tuple((ad, rename(ns, p)) for ad, p in m.params), m.doc, None,
                ))

        flat.roles = merged_roles
        flat.params = merged_params
        flat.messages = merged_messages

    def _check_messages(self, decl: ProtocolDecl, flat: _Flat) -> None:
        for m in flat.messages:
            if m.sender not in flat.roles:
                raise self._error("MSG-1", f"message '{m.name}': unknown sender '{m.sender}'", m.span)
            if m.receiver not in flat.roles:
                raise self._error("MSG-1", f"message '{m.name}': unknown recipient '{m.receiver}'", m.span)
            if m.sender == m.receiver:
                raise self._error("MSG-1", f"message '{m.name}': sender and recipient are both '{m.sender}'", m.span)
            for adornment, name in m.params:
                if name not in flat.params:
                    raise self._error("MSG-2", f"message '{m.name}': unknown binding '{name}'", m.span)
                if adornment is Adornment.NIL and flat.params[name].key:
                    raise self._error("MSG-5", f"message '{m.name}': key '{name}' must not be adorned nil", m.span)
                if adornment is Adornment.OUT and flat.params[name].external:
                    raise self._error("MSG-6", f"message '{m.name}': '{name}' is @external and cannot be produced", m.span)
                if adornment is Adornment.NIL and flat.params[name].external:
                    raise self._error("MSG-6", f"message '{m.name}': '{name}' is @external and cannot be adorned nil", m.span)
        produced = {name for m in flat.messages for adornment, name in m.params if adornment is Adornment.OUT}
        for p in flat.params.values():
            if p.role is not None and p.role not in flat.roles:
                raise self._error("PAR-8", f"binding '{p.name}': @role names unknown role '{p.role}'", p.span)
            # BSPL section 3.3: "a parameter that is adorned out in the
            # declaration must be out in at least one reference".  A binding
            # that is not @external and that no message binds out never has
            # a value.  The model refuses the same in any form.
            if not p.external and p.name not in produced:
                raise self._error("MSG-7", f"binding '{p.name}' is not @external and no message binds it out", p.span,
                )
        if not any(p.key for p in flat.params.values()):
            raise self._error("PAR-1", f"protocol '{decl.name}' declares no @key binding", decl.span)
        # Every message carries a key (R-11.1-2, BSPL L3; record 0020).
        for m in flat.messages:
            if not any(flat.params[name].key for _, name in m.params):
                raise self._error("MSG-4", f"message '{m.name}' carries no @key binding", m.span)

    # -- emission ----------------------------------------------------------

    def _emit(self, decl: ProtocolDecl, flat: _Flat) -> tuple[Protocol, dict[str, Any]]:
        """The protocol of *decl*, and beside it the content of its head:
        what the charter says that is not part of the protocol's identity."""
        roles = [
            RoleDefinition(name=r.name, type=r.type)
            for r in flat.roles.values()
        ]
        # The declared types the roles name, with every type those extend:
        # what a reader needs to place each role's type under Agent.
        named = {t for r in flat.roles.values() for t in self._role_type_chain(r.type, r.span)[:-1]}
        role_types = [
            RoleTypeDefinition(name=t, extends=self._role_type_bases[t])
            for t in sorted(named)
        ]
        head: dict[str, Any] = {
            "roleTypes": {t: dict(self._role_type_metadata[t]) for t in sorted(named)},
            "instructions": {m.name: m.doc for m in flat.messages},
            "annotations": {p.name: dict(p.annotations) for p in flat.params.values() if len(dict(p.annotations)) > 0},
        }
        parameters: list[ParameterDefinition] = []
        for p in flat.params.values():
            parameters.append(ParameterDefinition(
                name=p.name,
                is_=Designation.IN if p.external else Designation.OUT,
                key=p.key, datatype=self._lower_type(p.type), role=p.role, private=p.private, nilable=p.nilable,
                personal=p.personal,
            ))
        messages = [
            MessageDefinition(
                name=m.name, sender=m.sender, receiver=m.receiver,
                parameters=[
                    MessageParameter(name=n, is_=Designation(ad.value))
                    for ad, n in m.params
                ],
            )
            for m in flat.messages
        ]
        kinds = sorted({
            r.of for p in parameters for r in ref_types(p.datatype)
        })
        protocol = Protocol(
            name=decl.name, roles=roles, parameters=parameters, messages=messages, kinds=kinds, role_types=role_types,
        )
        return protocol, head
