"""AIL charter compiler: lowers a parsed :class:`Module` into canonical
:class:`~charter.model.protocol.Protocol` models and protocol documents.

Implements specification sections 14 and 15 for self-contained single-text
charters. Compilation runs in three stages per protocol:

1. **Declaration resolution (sections 14.1–14.4)**: Expand declared type
   aliases and verify that all referenced types, kinds, annotations, and role
   types are built-in or declared in the charter.
2. **Composition flattening (section 14.6)**: Expand ``include`` directives
   into ``alias.member`` namespaces and unify equivalence classes declared
   under ``aliases``.
3. **Model emission (section 15)**: Construct :class:`charter.model.protocol.Protocol`
   and assemble the non-identity document head (role-type metadata, message
   instructions, and pass-through annotations).

Section 5 protocol well-formedness rules are enforced once by
:class:`~charter.model.protocol.Protocol` during emission (including for each
included component), not duplicated here. The compiler emits section 5 rule IDs
directly only where duplicate names or role-type cycles prevent table
construction.

All failures raise :class:`CharterError` with the violated rule ID — ``CHA-*``
for section 14 checks, or the model's section 5 rule mapped to the source span
of ``RuleBroken.subject``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any

from charter.model.models import (
    AGENT,
    BUILTIN_ANNOTATIONS,
    DIGITS_ARGUMENTS,
    DOCUMENT_RULES,
    SCALAR_NAMES,
    Adornment,
    EnumType,
    ListType,
    MessageDefinition,
    MessageParameter,
    OptionalType,
    ParameterDefinition,
    ParamType,
    RefType,
    RoleDefinition,
    RoleTypeDefinition,
    RuleBroken,
    Scalar,
    ScalarType,
    StructField,
    StructType,
    Subject,
    SubjectKind,
    is_part,
    ref_types,
)
from charter.model.protocol import Protocol
from charter.ail.ast import (
    AliasDecl,
    BindingDecl,
    DecimalExpr,
    EnumExpr,
    ListExpr,
    Module,
    NameExpr,
    OptionalExpr,
    ProtocolDecl,
    RefExpr,
    RoleTypeDecl,
    StructExpr,
    TypeExpr,
)
from charter.ail.errors import CharterError, Span
from charter.document import Document, ProtocolDocument
from charter.model.values import parse_json_text
from charter.ail.grammar import ANNOTATION_KEYWORD, KIND_KEYWORD

# Built-in scalar type names (``Text`` is intentionally excluded; use ``String``).
BUILTIN_TYPES: frozenset[str] = SCALAR_NAMES


# Built-in binding annotations understood by the compiler:
#   - ``@key``: marks a correlation key (key minting is indicated by ``out``,
#     not a separate ``@fresh`` annotation).
#   - ``@external``: protocol-level ``in`` binding supplied from outside the
#     enactment (e.g. a starting task ID).
#   - ``@role(Name)``: dynamic role binding whose produced value identifies the
#     participant filling ``Name``.
#   - ``@private``: BSPL private parameter excluded from the protocol's public
#     interface (not awaited for completion; cannot be a key; must be bound
#     ``out`` by some message).
#   - ``@nilable``: public non-key binding that a complete enactment may leave
#     unbound (spec 0.4 R-9.11-1); disallowed on key, private, and
#     ``@external`` bindings (R-9.11-2 to R-9.11-4).
#   - ``@personal``: marks personal data; disallowed on key bindings.
#
# All other annotations must be declared via ``annotation <name>;`` and are
# carried as pass-through metadata (``@name`` or ``@name(<JSON>)``) without
# semantic interpretation by the compiler. Rejecting undeclared names catches
# typos such as ``@privat``.
KNOWN_ANNOTATIONS = BUILTIN_ANNOTATIONS

# Root built-in role type; all declared role types inherit from ``Agent``
# unless they explicitly extend another declared role type.
BUILTIN_ROLE_TYPES: frozenset[str] = frozenset({AGENT})


# --- Flattened intermediate representation ----------------------------------


@dataclass(frozen=True)
class _Role:
    name: str
    type: str  # Charter role-type name, validated against the inheritance hierarchy.
    span: Span | None


@dataclass(frozen=True)
class _Param:
    name: str
    type: TypeExpr  # Alias-expanded type expression.
    key: bool
    external: bool  # ``@external``: supplied from outside the enactment.
    role: str | None  # ``@role(Name)``: value binds the participant for ``Name``.
    span: Span | None
    private: bool = False  # ``@private``: excluded from public interface (BSPL).
    nilable: bool = False  # ``@nilable``: may remain unbound on completion (R-9.11-1).
    personal: bool = False  # ``@personal``: personal data; forbidden on keys.
    annotations: tuple[tuple[str, Any], ...] = ()  # Pass-through annotations: (name, JSON value or None).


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
    """Intermediate protocol representation after include expansion and alias folding."""

    roles: dict[str, _Role] = field(default_factory=dict)
    params: dict[str, _Param] = field(default_factory=dict)
    messages: list[_Message] = field(default_factory=list)

    def replace(self, roles: dict[str, _Role], params: dict[str, _Param], messages: list[_Message]) -> None:
        """Overwrite this protocol's declarations with the merged composition output."""
        self.roles = roles
        self.params = params
        self.messages = messages


# Built-in binding annotations that forbid arguments (``@role`` is the sole
# built-in annotation requiring one).
MARKS_WITHOUT_ARGUMENT = ("key", "external", "private", "nilable", "personal")


# --- Public compiler entry point --------------------------------------------


class Compiler:
    """Stateless compiler for self-contained AIL charter modules (spec section 14.1)."""

    def compile(self, module: Module, source: str | None = None) -> dict[str, Protocol]:
        """Compile all protocols declared in ``module`` into canonical models.

        Args:
            module: Parsed charter AST.
            source: Optional charter source text used to format error locations
                if not already stored on ``module.source``.

        Returns:
            Mapping from protocol name to compiled :class:`Protocol`.

        Raises:
            CharterError: On any charter (``CHA-*``) or protocol (section 5)
                violation.
        """
        return _Compilation(module, source).compile_all()

    def compile_documents(self, module: Module, source: str | None = None) -> dict[str, Document]:
        """Compile all protocols in ``module`` into unverified protocol documents.

        Args:
            module: Parsed charter AST.
            source: Optional charter source text for error positions.

        Returns:
            Mapping from protocol name to serialized :class:`Document` (without
            verdicts).

        Raises:
            CharterError: On any charter or protocol violation.
        """
        return _Compilation(module, source).compile_all_documents()

    def compile_one(self, module: Module, name: str, source: str | None = None) -> Protocol:
        """Compile a single named protocol from ``module``.

        Args:
            module: Parsed charter AST.
            name: Name of the protocol to compile.
            source: Optional charter source text for error positions.

        Returns:
            Compiled :class:`Protocol`.

        Raises:
            CharterError: If ``name`` is undeclared (``CHA-17``) or compilation
                fails.
        """
        return _Compilation(module, source).compile(name)


class _Compilation:
    """Per-charter compilation session holding symbol tables and flattening caches."""

    module: Module
    source: str | None
    """Charter source text used to resolve diagnostic line/column positions."""

    # Module-level symbol tables (non-protocol declarations).
    _type_aliases: dict[str, TypeExpr]
    _kinds: set[str]
    _annotations: set[str]
    _role_type_bases: dict[str, str]
    _role_type_metadata: dict[str, dict[str, Any]]
    # Memoized flattened protocols and their emitted (Protocol, head_content) pairs.
    _flat_cache: dict[str, _Flat]
    _emitted: dict[str, tuple[Protocol, dict[str, Any]]]

    def __init__(self, module: Module, source: str | None = None) -> None:
        self.module = module
        self.source = source if source is not None else module.source
        self._type_aliases = {}
        self._kinds = set()
        self._annotations = set()
        self._role_type_bases = {}
        self._role_type_metadata = {}
        self._flat_cache = {}
        self._emitted = {}
        self._collect_declarations()

    # -- Public session entry points -------------------------------------------

    def compile_all(self) -> dict[str, Protocol]:
        return {p.name: self.compile(p.name) for p in self.module.protocols}

    def compile_all_documents(self) -> dict[str, Document]:
        return {p.name: self.compile_document(p.name) for p in self.module.protocols}

    def compile(self, name: str) -> Protocol:
        """Compile protocol ``name`` and return its canonical :class:`Protocol`."""
        return self._compiled(name)[0]

    def compile_document(self, name: str) -> Document:
        """Compile protocol ``name`` and return its unverified :class:`Document`
        (body plus hash, role-type entries, message instructions, and
        pass-through annotations)."""
        return self._compiled(name)[1]

    def _compiled(self, name: str) -> tuple[Protocol, Document]:
        decl = self._find_protocol(name, None)
        flat = self._flatten(decl, ())
        protocol, head = self._emitted[decl.name]
        try:
            document = ProtocolDocument(protocol, head).to_json()
        except RuleBroken as broken:
            raise self._refusal_of_the_model(broken, decl, flat) from None
        return protocol, document

    def _checked_by_the_model(self, decl: ProtocolDecl, flat: _Flat) -> tuple[Protocol, dict[str, Any]]:
        """Emit ``flat`` into a :class:`Protocol` and document head, translating
        any section 5 :class:`RuleBroken` from model construction into a
        positioned :class:`CharterError`."""
        try:
            return self._emit(decl, flat)
        except RuleBroken as broken:
            raise self._refusal_of_the_model(broken, decl, flat) from None

    def _refusal_of_the_model(self, broken: RuleBroken, decl: ProtocolDecl, flat: _Flat) -> CharterError:
        """Convert a model :class:`RuleBroken` into a :class:`CharterError`.

        Document-envelope violations (``DOCUMENT_RULES``) map to ``CHA-16``
        because the charter describes a protocol with no valid document form.
        """
        rule = broken.rules[0]
        if rule in DOCUMENT_RULES:
            rule = "CHA-16"
        return self._error(rule, str(broken), self._place_of(broken.subject, decl, flat))

    def _place_of(self, subject: Subject | None, decl: ProtocolDecl, flat: _Flat) -> Span | None:
        """Resolve ``subject`` to the source :class:`Span` of the offending
        role, binding, or message, falling back to ``decl.span``."""
        part = self._part_named(subject, flat)
        if part is None or part.span is None:
            return decl.span
        return part.span

    @staticmethod
    def _part_named(subject: Subject | None, flat: _Flat) -> _Role | _Param | _Message | None:
        """Look up the flattened role, binding, or message named by ``subject``
        (choosing the last declaration when a message name is duplicated)."""
        match subject:
            case Subject(kind=SubjectKind.ROLE, name=name) if name in flat.roles:
                return flat.roles[name]
            case Subject(kind=SubjectKind.PARAMETER, name=name) if name in flat.params:
                return flat.params[name]
            case Subject(kind=SubjectKind.MESSAGE, name=name):
                found: _Message | None = None
                for message in flat.messages:
                    if message.name == name:
                        found = message
                return found
            case _:
                return None

    def _error(self, rule: str, message: str, span: Span | None) -> CharterError:
        return CharterError(rule, message, span, self.source)

    # -- Top-level declaration collection and validation -----------------------

    def _collect_declarations(self) -> None:
        """Index and validate all module-level types, kinds, annotations, role
        types, and protocol names (spec sections 14.1–14.4), including unused
        declarations. Enforces disjointness between type and kind namespaces."""
        self._declare_types()
        self._declare_kinds()
        self._declare_annotations()
        self._declare_role_types()
        self._check_protocol_names()
        self._check_declarations()

    def _declare_types(self) -> None:
        for declared in self.module.types:
            if declared.name in BUILTIN_TYPES:
                raise self._error("CHA-3", f"type '{declared.name}' has the name of a built-in type", declared.span)
            if declared.name in self._type_aliases:
                raise self._error("CHA-2", f"type '{declared.name}' is already declared", declared.span)
            self._type_aliases[declared.name] = declared.type

    def _declare_kinds(self) -> None:
        for declared in self.module.kinds:
            if declared.name in self._kinds:
                raise self._error("CHA-2", f"{KIND_KEYWORD} '{declared.name}' is already declared", declared.span)
            if declared.name in BUILTIN_TYPES:
                raise self._error("CHA-3", f"{KIND_KEYWORD} '{declared.name}' has the name of a built-in type", declared.span)
            if declared.name in self._type_aliases:
                raise self._error(
                    "CHA-3",
                    f"{KIND_KEYWORD} '{declared.name}' is already declared as a type; a name is a type or a kind, not both",
                    declared.span,
                )
            self._kinds.add(declared.name)

    def _declare_annotations(self) -> None:
        for declared in self.module.annotations:
            if declared.name in self._annotations:
                raise self._error("CHA-2", f"{ANNOTATION_KEYWORD} '{declared.name}' is already declared", declared.span)
            if declared.name in BUILTIN_ANNOTATIONS:
                raise self._error("CHA-9", f"{ANNOTATION_KEYWORD} '{declared.name}' is a built-in annotation", declared.span)
            self._annotations.add(declared.name)

    def _declare_role_types(self) -> None:
        for declared in self.module.role_types:
            # ROL-2: Agent is built-in and each roleType name must be unique.
            if declared.name in BUILTIN_ROLE_TYPES or declared.name in self._role_type_bases:
                raise self._error("ROL-2", f"roleType '{declared.name}' is already declared", declared.span)
            self._role_type_bases[declared.name] = declared.base or AGENT
            self._role_type_metadata[declared.name] = self._role_type_body(declared)

    def _check_protocol_names(self) -> None:
        seen: set[str] = set()
        for declared in self.module.protocols:
            if declared.name in seen:
                raise self._error("CHA-2", f"protocol '{declared.name}' is already declared", declared.span)
            seen.add(declared.name)

    def _check_declarations(self) -> None:
        """Validate all role-type inheritance chains (acyclic, declared bases)
        and expand/lower every declared type alias so invalid decimal digits,
        struct fields, or duplicate enum literals fail even if unreferenced."""
        for role_type in self.module.role_types:
            self._role_type_chain(role_type.name, role_type.span)
        for declared in self.module.types:
            expanded = self._expand_type(declared.type, declared.span, ())
            self._check_digits(expanded, f"type '{declared.name}'", declared.span)
            try:
                self._lower_type(expanded)
            except RuleBroken as broken:
                raise self._error(broken.rules[0], f"type '{declared.name}': {broken}", declared.span) from None

    def _find_protocol(self, name: str, span: Span | None) -> ProtocolDecl:
        for p in self.module.protocols:
            if p.name == name:
                return p
        raise self._error("CHA-17", f"protocol '{name}' is not declared", span)

    # -- Type resolution and lowering ------------------------------------------

    def _expand_type(self, t: TypeExpr, span: Span | None, seen: tuple[str, ...]) -> TypeExpr:
        """Recursively expand type aliases in ``t`` and validate ``Ref<K>``
        kinds and enum literals, tracking active aliases in ``seen`` to detect
        cycles (``CHA-5``)."""
        match t:
            case NameExpr():
                return self._expand_named_type(t, span, seen)
            case OptionalExpr(inner=inner):
                return OptionalExpr(self._expand_type(inner, span, seen))
            case ListExpr(item=item):
                return ListExpr(self._expand_type(item, span, seen))
            case StructExpr(fields=fields):
                expanded: list[tuple[str, TypeExpr]] = []
                for name, field_type in fields:
                    expanded.append((name, self._expand_type(field_type, span, seen)))
                return StructExpr(tuple(expanded))
            case EnumExpr(values=values):
                self._check_enumeration(values, span)
                return t
            case DecimalExpr(args=args):
                if self._digits_refusal(t) is not None:
                    return t    # Deferred to _check_digits where the owning declaration name is known.
                # Normalize leading zeros so e.g. Decimal(012, 2) == Decimal(12, 2).
                return DecimalExpr((str(int(args[0])), str(int(args[1]))))
            case RefExpr():
                self._check_ref_kind(t, span)
                return t
            case _:
                raise TypeError(f"{t!r} is not a type of the syntax tree")

    def _expand_named_type(self, t: NameExpr, span: Span | None, seen: tuple[str, ...]) -> TypeExpr:
        """Resolve ``NameExpr`` as a built-in scalar or declared type alias,
        rejecting recursive aliases (``CHA-5``), bare kinds, and unknown names (``CHA-4``)."""
        if t.name in BUILTIN_TYPES:
            return t
        if t.name in self._type_aliases:
            if t.name in seen:
                raise self._error("CHA-5", f"type '{t.name}' is defined in terms of itself", span)
            return self._expand_type(self._type_aliases[t.name], span, (*seen, t.name))
        if t.name in self._kinds:
            raise self._error("CHA-4", f"'{t.name}' is a kind, not a type; a binding refers to one as Ref<{t.name}>", span)
        raise self._error("CHA-4", f"unknown type '{t.name}'", span)

    def _check_enumeration(self, values: tuple[str, ...], span: Span | None) -> None:
        """Delegate enum literal validation (``TYP-4``: no duplicates) to
        :class:`EnumType` and attach ``span`` to any error."""
        try:
            EnumType(values=list(values))
        except RuleBroken as broken:
            raise self._error(broken.rules[0], str(broken), span) from None

    @staticmethod
    def _digits_refusal(t: DecimalExpr) -> tuple[str, str] | None:
        """Validate ``Decimal(p, s)`` arguments, returning ``(rule, message)`` or ``None``.

        Checks charter syntax (two non-negative integer tokens, ``CHA-7``) and
        delegates precision/scale bounds (``TYP-2``) to :class:`ScalarType`.
        """
        if len(t.args) != 2:
            return "CHA-7", f"Decimal({', '.join(t.args)}): {DIGITS_ARGUMENTS}"
        for written in t.args:
            if re.fullmatch(r"[0-9]+", written) is None:
                return "CHA-7", f"Decimal({', '.join(t.args)}): {DIGITS_ARGUMENTS}"
        try:
            ScalarType(name=Scalar.DECIMAL, precision=int(t.args[0]), scale=int(t.args[1]))
        except RuleBroken as broken:
            return broken.rules[0], str(broken)
        return None

    def _check_digits(self, t: TypeExpr, owner: str, span: Span | None) -> None:
        """Validate all ``Decimal(p, s)`` nodes in expanded type ``t``,
        prefixing any error with ``owner`` (e.g. ``binding 'amount'`` or
        ``type 'Money'``)."""
        match t:
            case DecimalExpr():
                refusal = self._digits_refusal(t)
                if refusal is not None:
                    rule, reason = refusal
                    raise self._error(rule, f"{owner}: {reason}", span)
            case OptionalExpr(inner=inner) | ListExpr(item=inner):
                self._check_digits(inner, owner, span)
            case StructExpr(fields=fields):
                for _, field_type in fields:
                    self._check_digits(field_type, owner, span)
            case NameExpr() | RefExpr() | EnumExpr():
                pass    # Leaf types without precision/scale arguments.
            case _:
                raise TypeError(f"{t!r} is not a type of the syntax tree")

    def _check_ref_kind(self, t: RefExpr, span: Span | None) -> None:
        """Verify that ``Ref<K>`` references a kind declared in the charter (``CHA-6``)."""
        if t.of in self._kinds:
            return
        raise self._error("CHA-6", f"unknown kind '{t.of}' in Ref<{t.of}>: declare it with '{KIND_KEYWORD} {t.of};'", span)

    @staticmethod
    def _lower_type(t: TypeExpr) -> ParamType:
        """Lower an alias-expanded, digit-validated AST :class:`TypeExpr` into a model :class:`ParamType`."""
        match t:
            case NameExpr(name=name):
                return ScalarType(Scalar(name))    # Guaranteed in BUILTIN_TYPES after alias expansion.
            case OptionalExpr(inner=inner):
                return OptionalType(inner=_Compilation._lower_type(inner))
            case ListExpr(item=item):
                return ListType(item=_Compilation._lower_type(item))
            case RefExpr(of=of):
                return RefType(of=of)
            case EnumExpr(values=values):
                return EnumType(values=list(values))
            case DecimalExpr(args=args):
                return ScalarType(name=Scalar.DECIMAL, precision=int(args[0]), scale=int(args[1]))
            case StructExpr(fields=fields):
                lowered: list[StructField] = []
                for name, field_type in fields:
                    lowered.append(StructField(name=name, type=_Compilation._lower_type(field_type)))
                return StructType(fields=lowered)
            case _:
                raise TypeError(f"{t!r} is not a type of the syntax tree")

    @staticmethod
    def _types_compatible(a: TypeExpr, b: TypeExpr) -> TypeExpr | None:
        """Return the unified type for aliased bindings per ``CHA-24`` (equal,
        or ``T`` joined with ``T?`` to yield ``T?``), or ``None`` if incompatible."""
        if a == b:
            return a
        if isinstance(a, OptionalExpr) and a.inner == b:
            return a
        if isinstance(b, OptionalExpr) and b.inner == a:
            return b
        return None

    # -- Role types ------------------------------------------------------------

    def _role_type_body(self, declared: RoleTypeDecl) -> dict[str, Any]:
        """Collect ``roleType`` metadata entries, rejecting duplicate keys (``CHA-15``)."""
        body: dict[str, Any] = {}
        for key, value in declared.metadata:
            if key in body:
                raise self._error("CHA-15", f"roleType '{declared.name}' gives the entry '{key}' twice", declared.span)
            body[key] = value
        return body

    def _role_type_chain(self, name: str, span: Span | None) -> list[str]:
        """Return the inheritance chain ``[name, base, ..., "Agent"]``,
        checking unknown types (``ROL-1``/``ROL-3``) and cycles (``ROL-3``)."""
        chain = [name]
        current = name
        while current not in BUILTIN_ROLE_TYPES:
            if current not in self._role_type_bases:
                # ROL-1 for an unknown role type on a role; ROL-3 for an unknown base type.
                rule = "ROL-1" if current == name else "ROL-3"
                raise self._error(rule, f"unknown role type '{current}'", span)
            current = self._role_type_bases[current]
            if current in chain:
                raise self._error("ROL-3", f"roleType '{name}' extends itself", span)
            chain.append(current)
        return chain

    def _role_types_compatible(self, a: str, b: str, span: Span | None) -> str | None:
        """Return the more specific role type per ``CHA-23`` if ``a`` and ``b``
        are equal or one transitively extends the other, else ``None``."""
        if a == b:
            return a
        if b in self._role_type_chain(a, span):
            return a
        if a in self._role_type_chain(b, span):
            return b
        return None

    # -- Protocol flattening ---------------------------------------------------

    def _flatten(self, decl: ProtocolDecl, stack: tuple[str, ...]) -> _Flat:
        if decl.name in self._flat_cache:
            return self._flat_cache[decl.name]
        if decl.name in stack:
            raise self._error("CHA-18", f"protocol '{decl.name}' includes itself via {' -> '.join(stack)}", decl.span)

        flat = _Flat()
        self._add_role_declarations(decl, flat)
        self._add_binding_declarations(decl, flat)
        self._add_message_declarations(decl, flat)

        if decl.includes or decl.aliases:
            self._compose(decl, flat, stack)

        self._emitted[decl.name] = self._checked_by_the_model(decl, flat)
        self._flat_cache[decl.name] = flat
        return flat

    # -- Protocol member lowering ----------------------------------------------

    def _add_role_declarations(self, decl: ProtocolDecl, flat: _Flat) -> None:
        for role in decl.roles:
            if role.name in flat.roles:
                raise self._error("PRO-3", f"role '{role.name}' is declared twice", role.span)
            self._role_type_chain(role.type, role.span)     # Ensure role.type is Agent or declared.
            flat.roles[role.name] = _Role(role.name, role.type, role.span)

    def _add_binding_declarations(self, decl: ProtocolDecl, flat: _Flat) -> None:
        for binding in decl.bindings:
            if binding.name in flat.params:
                raise self._error("PRO-3", f"binding '{binding.name}' is declared twice", binding.span)
            flat.params[binding.name] = self._parameter_of(binding)

    def _add_message_declarations(self, decl: ProtocolDecl, flat: _Flat) -> None:
        for message in decl.messages:
            flat.messages.append(_Message(
                name=message.name,
                sender=message.sender,
                receiver=message.receiver,
                params=tuple((parameter.adornment, parameter.name) for parameter in message.params),
                doc=message.doc,
                span=message.span,
            ))

    # -- Binding lowering ------------------------------------------------------

    def _parameter_of(self, binding: BindingDecl) -> _Param:
        """Validate ``binding`` annotations and expand its type into an intermediate :class:`_Param`."""
        self._check_each_annotation_once(binding)
        passed = self._passed_annotations(binding)
        marks = self._marks_of(binding)
        key = "key" in marks
        external = "external" in marks
        private = "private" in marks
        nilable = "nilable" in marks
        personal = "personal" in marks
        return _Param(
            name=binding.name,
            type=self._binding_type(binding),
            key=key,
            external=external,
            role=self._role_of(binding),
            span=binding.span,
            private=private,
            nilable=nilable,
            personal=personal,
            annotations=tuple(sorted(passed.items())),
        )

    def _check_each_annotation_once(self, binding: BindingDecl) -> None:
        """Reject duplicate annotations (built-in or declared) on ``binding`` (``CHA-11``)."""
        seen: set[str] = set()
        for annotation in binding.annotations:
            if annotation.name in seen:
                raise self._error("CHA-11", f"binding '{binding.name}': '@{annotation.name}' is written twice", binding.span)
            seen.add(annotation.name)

    def _passed_annotations(self, binding: BindingDecl) -> dict[str, Any]:
        """Extract and validate declared pass-through annotations on ``binding``
        (rejecting undeclared names with ``CHA-10``)."""
        passed: dict[str, Any] = {}
        for annotation in binding.annotations:
            if annotation.name in KNOWN_ANNOTATIONS:
                continue
            if annotation.name not in self._annotations:
                raise self._error(
                    "CHA-10",
                    f"binding '{binding.name}': unknown annotation '@{annotation.name}'; "
                    f"one that is not built in is declared first, as in '{ANNOTATION_KEYWORD} {annotation.name};'",
                    binding.span,
                )
            passed[annotation.name] = self._annotation_argument(binding.name, annotation.name, annotation.args, binding.span)
        return passed

    def _annotation_argument(self, binding: str, name: str, raw: str | None, span: Span | None) -> Any:
        """Parse a pass-through annotation argument as a single non-null JSON
        value (``CHA-13``), returning ``None`` when no argument list was written."""
        if raw is None:
            return None
        try:
            argument = parse_json_text(raw)
        except ValueError:
            raise self._error(
                "CHA-13", f"binding '{binding}': the argument of '@{name}' is one JSON value, not {raw.strip()!r}", span,
            ) from None
        if argument is None:
            raise self._error("CHA-13", f"binding '{binding}': '@{name}(null)' has no argument; write '@{name}'", span)
        return argument

    def _marks_of(self, binding: BindingDecl) -> set[str]:
        """Collect zero-argument built-in flags (``key``, ``external``,
        ``private``, ``nilable``, ``personal``), rejecting arguments with ``CHA-12``."""
        marks: set[str] = set()
        for annotation in binding.annotations:
            if annotation.name in MARKS_WITHOUT_ARGUMENT:
                if annotation.args is not None:
                    raise self._error("CHA-12", f"binding '{binding.name}': @{annotation.name} takes no argument", binding.span)
                marks.add(annotation.name)
        return marks

    def _binding_type(self, binding: BindingDecl) -> TypeExpr:
        """Expand type aliases and validate ``Decimal(p, s)`` digits for ``binding``."""
        expanded = self._expand_type(binding.type, binding.span, ())
        self._check_digits(expanded, f"binding '{binding.name}'", binding.span)
        return expanded

    def _role_of(self, binding: BindingDecl) -> str | None:
        """Extract the role name from ``@role(Name)`` on ``binding`` (``CHA-12``), or ``None``."""
        role: str | None = None
        for annotation in binding.annotations:
            if annotation.name == "role":
                if not annotation.args or not is_part(annotation.args.strip()):
                    raise self._error("CHA-12", f"binding '{binding.name}': @role needs a role name, as in @role(Worker)", binding.span)
                role = annotation.args.strip()
        return role

    # -- Composition -----------------------------------------------------------

    def _compose(self, decl: ProtocolDecl, flat: _Flat, stack: tuple[str, ...]) -> None:
        """Expand ``include`` directives into namespaced components and unify
        ``aliases`` equivalence classes in place (spec section 14.6)."""
        components: dict[str, _Flat] = {}
        for include in decl.includes:
            if include.alias in components:
                raise self._error("CHA-19", f"include alias '{include.alias}' is used twice", include.span)
            included = self._find_protocol(include.protocol, include.span)
            components[include.alias] = self._flatten(included, (*stack, decl.name))
        composition = _Composition(self, flat, components)
        for alias in decl.aliases:
            composition.add_alias(alias)
        composition.merge()

    # -- Model emission --------------------------------------------------------

    def _parameter_type(self, parameter: _Param) -> ParamType:
        """Lower ``parameter.type`` into a model :class:`ParamType`, tagging any
        :class:`RuleBroken` with ``Subject(SubjectKind.PARAMETER, parameter.name)``."""
        try:
            return self._lower_type(parameter.type)
        except RuleBroken as broken:
            raise RuleBroken(
                broken.rules[0], f"parameter '{parameter.name}': {broken}", Subject(SubjectKind.PARAMETER, parameter.name),
            ) from None

    def _emit(self, decl: ProtocolDecl, flat: _Flat) -> tuple[Protocol, dict[str, Any]]:
        """Build the canonical :class:`Protocol` and non-identity document head for ``decl``."""
        roles = [
            RoleDefinition(name=r.name, type=r.type)
            for r in flat.roles.values()
        ]
        # Collect every non-Agent role type referenced by roles plus its full
        # ancestor chain so consumers can resolve inheritance to Agent.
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
                external=p.external,
                key=p.key, type=self._parameter_type(p), role=p.role, private=p.private, nilable=p.nilable,
                personal=p.personal,
            ))
        messages = [
            MessageDefinition(
                name=m.name, sender=m.sender, receiver=m.receiver,
                parameters=[
                    MessageParameter(name=n, adornment=ad)
                    for ad, n in m.params
                ],
            )
            for m in flat.messages
        ]
        kinds = sorted({
            r.of for p in parameters for r in ref_types(p.type)
        })
        protocol = Protocol(
            name=decl.name, roles=roles, parameters=parameters, messages=messages, kinds=kinds, role_types=role_types,
        )
        return protocol, head


# --- Composition helper -----------------------------------------------------


@dataclass(frozen=True)
class _Member:
    """Reference to a role or binding in an ``aliases`` entry.

    ``namespace`` is ``""`` for declarations owned directly by the composite
    protocol, or the ``include`` alias for a component declaration.
    """

    kind: str   # "role" or "binding"
    namespace: str
    name: str

    def written(self) -> str:
        """Format as written in charter source (``alias.name`` or ``name``)."""
        return f"{self.namespace}.{self.name}" if self.namespace else self.name


class _Composition:
    """Flattens a composite protocol from its own declarations and included components.

    Included component members receive ``alias.member`` names unless unified
    into a named equivalence class by an ``aliases`` entry (either all roles or
    all bindings). :meth:`add_alias` builds equivalence classes; :meth:`merge`
    checks compatibility across each class, namespaces remaining members,
    rewrites message references, and updates the composite's :class:`_Flat` in
    place.
    """

    # Enclosing compilation session (diagnostics, type and role-type compatibility).
    _compilation: _Compilation
    # Composite protocol's own local declarations.
    _own: _Flat
    # Flattened included components keyed by include alias.
    _components: dict[str, _Flat]
    # Equivalence classes in insertion order: kind ("role" | "binding"),
    # member list with alias spans, and reverse lookup (namespace, name) -> class.
    _classes: list[str]
    _kind_of_class: dict[str, str]
    _members_of_class: dict[str, list[tuple[_Member, Span]]]
    _class_of: dict[tuple[str, str], str]
    # Merged composite roles and bindings keyed by their final composite name.
    _roles: dict[str, _Role]
    _params: dict[str, _Param]

    def __init__(self, compilation: _Compilation, own: _Flat, components: dict[str, _Flat]) -> None:
        self._compilation = compilation
        self._own = own
        self._components = components
        self._classes = []
        self._kind_of_class = {}
        self._members_of_class = {}
        self._class_of = {}
        self._roles = {}
        self._params = {}

    def _error(self, rule: str, message: str, span: Span | None) -> CharterError:
        return self._compilation._error(rule, message, span)

    def _declarations(self, namespace: str) -> _Flat:
        """Return the :class:`_Flat` for ``namespace`` (empty string selects ``_own``)."""
        return self._components[namespace] if namespace else self._own

    # -- Equivalence class construction ----------------------------------------

    def add_alias(self, alias: AliasDecl) -> None:
        """Register ``alias`` (``name: a.x | b.y;``) as an equivalence class.

        If the composite itself declares ``name``, that local declaration is
        implicitly included in the class (or rejected under ``CHA-21`` on kind
        mismatch).
        """
        members = [self._member(written, alias.span) for written in alias.members]
        kind = members[0].kind
        for member in members:
            if member.kind != kind:
                raise self._error("CHA-21", f"alias '{alias.name}' mixes roles and bindings", alias.span)
        own_kind = self._own_kind(alias.name)
        if own_kind is not None and own_kind != kind:
            raise self._error("CHA-21", f"alias '{alias.name}' collides with a declared {own_kind}", alias.span)
        if own_kind is not None:
            members.append(_Member(kind, "", alias.name))
        self._unite(alias.name, members, kind, alias.span)

    def _member(self, written: str, span: Span) -> _Member:
        """Resolve a dotted or bare member reference (``alias.name`` or ``name``)
        to a :class:`_Member` (``CHA-20``)."""
        namespace, _, name = written.rpartition(".")
        if namespace and namespace not in self._components:
            raise self._error("CHA-20", f"'{namespace}' is not an include alias", span)
        declared = self._declarations(namespace)
        if name in declared.roles and name in declared.params:
            raise self._error("CHA-20", f"'{written}' names a role and a binding", span)
        if name in declared.roles:
            return _Member("role", namespace, name)
        if name in declared.params:
            return _Member("binding", namespace, name)
        raise self._error("CHA-20", f"'{written}' names neither a role nor a binding", span)

    def _own_kind(self, name: str) -> str | None:
        """Return ``"role"``, ``"binding"``, or ``None`` for a local declaration ``name``."""
        if name in self._own.roles:
            return "role"
        if name in self._own.params:
            return "binding"
        return None

    def _unite(self, class_name: str, members: list[_Member], kind: str, span: Span) -> None:
        """Add ``members`` to equivalence class ``class_name`` of ``kind``,
        enforcing single-kind (``CHA-21``) and single-class membership (``CHA-22``)."""
        if class_name in self._kind_of_class and self._kind_of_class[class_name] != kind:
            raise self._error("CHA-21", f"'{class_name}' aliases both a role and a binding", span)
        self._kind_of_class[class_name] = kind
        if class_name not in self._members_of_class:
            self._members_of_class[class_name] = []
            self._classes.append(class_name)
        for member in members:
            key = (member.namespace, member.name)
            if key in self._class_of and self._class_of[key] != class_name:
                raise self._error("CHA-22", f"'{member.written()}' is already aliased as '{self._class_of[key]}'", span)
            self._class_of[key] = class_name
            self._members_of_class[class_name].append((member, span))

    # -- Merging ---------------------------------------------------------------

    def merge(self) -> None:
        """Merge equivalence classes, local declarations, component members,
        and renamed messages into ``self._own``."""
        self._merge_classes()
        self._merge_own_declarations()
        self._merge_components()
        self._own.replace(self._roles, self._params, self._renamed_messages())

    def _name_in_composite(self, namespace: str, name: str) -> str:
        """Return the final composite name for ``(namespace, name)``: its alias
        class name if aliased, else ``namespace.name`` (or bare ``name`` if local)."""
        key = (namespace, name)
        if key in self._class_of:
            return self._class_of[key]
        return f"{namespace}.{name}" if namespace else name

    def _merge_classes(self) -> None:
        """Merge aliased equivalence classes first so compatibility errors
        report the ``aliases`` entry's span."""
        for class_name in self._classes:
            for member, span in self._members_of_class[class_name]:
                declared = self._declarations(member.namespace)
                if self._kind_of_class[class_name] == "role":
                    self._merge_role(class_name, declared.roles[member.name], span)
                else:
                    self._merge_param(class_name, self._with_its_role_renamed(member.namespace, declared.params[member.name]), span)

    def _with_its_role_renamed(self, namespace: str, param: _Param) -> _Param:
        """Return ``param`` with its ``@role`` target rewritten to the role's composite name."""
        if param.role is None:
            return param
        return replace(param, role=self._name_in_composite(namespace, param.role))

    def _merge_own_declarations(self) -> None:
        for name, role in self._own.roles.items():
            self._merge_role(self._name_in_composite("", name), role, role.span)
        for name, param in self._own.params.items():
            self._merge_param(self._name_in_composite("", name), param, param.span)

    def _merge_components(self) -> None:
        for namespace, component in self._components.items():
            for name, role in component.roles.items():
                self._merge_role(self._name_in_composite(namespace, name), role, None)
            for name, param in component.params.items():
                self._merge_param(self._name_in_composite(namespace, name), self._with_its_role_renamed(namespace, param), None)

    def _merge_role(self, name: str, role: _Role, span: Span | None) -> None:
        """Insert or unify ``role`` under ``name``, taking the more specific
        compatible role type (``CHA-23``)."""
        place = span if span is not None else role.span
        if name not in self._roles:
            self._roles[name] = _Role(name, role.type, place)
            return
        current = self._roles[name]
        joined = self._compilation._role_types_compatible(current.type, role.type, span)
        if joined is None:
            raise self._error("CHA-23", f"role '{name}' aliases incompatible role types '{current.type}' and '{role.type}'", span)
        self._roles[name] = _Role(name, joined, place)

    def _merge_param(self, name: str, param: _Param, span: Span | None) -> None:
        """Insert or unify ``param`` under ``name``, checking type, key, role,
        and annotation compatibility (``CHA-24``)."""
        place = span if span is not None else param.span
        if name not in self._params:
            self._params[name] = replace(param, name=name, span=place)
            return
        current = self._params[name]
        joined = _Compilation._types_compatible(current.type, param.type)
        if joined is None:
            raise self._error("CHA-24", f"binding '{name}' aliases incompatible types", span)
        if current.key != param.key:
            raise self._error("CHA-24", f"binding '{name}' aliases a key with a non-key", span)
        if current.role is not None and param.role is not None and current.role != param.role:
            raise self._error("CHA-24", f"binding '{name}' aliases the roles '{current.role}' and '{param.role}'", span)
        # Union pass-through annotations; conflicting arguments for the same name are rejected.
        carried = dict(current.annotations)
        for annotation, argument in param.annotations:
            if annotation in carried and carried[annotation] != argument:
                raise self._error("CHA-24", f"binding '{name}' aliases two arguments of '@{annotation}'", span)
            carried[annotation] = argument
        self._params[name] = _Param(
            name=name,
            type=joined,
            key=current.key,
            external=current.external and param.external,
            role=current.role or param.role,
            span=place,
            # Aliasing a private binding with a public one promotes it to public.
            private=current.private and param.private,
            # Nilable only if every member in the equivalence class is nilable (R-9.11-6).
            nilable=current.nilable and param.nilable,
            # Personal propagates if any member in the class is marked personal.
            personal=current.personal or param.personal,
            annotations=tuple(sorted(carried.items())),
        )

    def _renamed_messages(self) -> list[_Message]:
        """Collect local messages and namespaced component messages
        (``alias.Message``) with senders, receivers, and parameters rewritten
        to composite names."""
        messages: list[_Message] = []
        for message in self._own.messages:
            messages.append(self._renamed(message, ""))
        for namespace, component in self._components.items():
            for message in component.messages:
                messages.append(self._renamed(message, namespace))
        return messages

    def _renamed(self, message: _Message, namespace: str) -> _Message:
        params: list[tuple[Adornment, str]] = []
        for adornment, name in message.params:
            params.append((adornment, self._name_in_composite(namespace, name)))
        return _Message(
            name=f"{namespace}.{message.name}" if namespace else message.name,
            sender=self._name_in_composite(namespace, message.sender),
            receiver=self._name_in_composite(namespace, message.receiver),
            params=tuple(params),
            doc=message.doc,
            span=message.span,
        )
