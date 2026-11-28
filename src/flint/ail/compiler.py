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

import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from flint.model.models import (
    AGENT,
    BUILTIN_ANNOTATIONS,
    DIGITS_ARGUMENTS,
    FORM_RULE,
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
    digits_refusal,
    is_part,
    nilable_refusal,
    personal_refusal,
    ref_types,
)
from flint.model.protocol import Protocol
from flint.ail.ast import (
    AliasDecl,
    AlignDecl,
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
    TypeDecl,
    TypeExpr,
)
from flint.ail.errors import CHARTER_RULE, CharterError, Span
from flint.document import Document, ProtocolDocument
from flint.model.values import parse_json_text
from flint.ail.grammar import ANNOTATION_KEYWORD, KIND_KEYWORD

# The built-in scalars.  ``Text``, which the platform had beside ``String``, is not one.
BUILTIN_TYPES: frozenset[str] = SCALAR_NAMES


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

    def replace(self, roles: dict[str, _Role], params: dict[str, _Param], messages: list[_Message]) -> None:
        """Put the declarations of a composition in the place of the
        protocol's own."""
        self.roles = roles
        self.params = params
        self.messages = messages


# The built-in marks of a binding that take no argument.  ``@role`` is the
# one built-in mark that takes one.
MARKS_WITHOUT_ARGUMENT = ("key", "external", "private", "nilable", "personal")


# --- Compiler ---------------------------------------------------------------


class Compiler:
    """Compiles charters against one library.

    The library is charters whose protocols, types, kinds, annotations and
    role types are available to every charter that is compiled (for
    ``include`` and for the names of types).  The compiler is made from the
    library and checks it once: the same type, or the same role type, in two
    charters of the library is refused there, and is not a silent pick.

    A charter's own declarations come before the library's.
    """

    library: list[Module]
    library_types: dict[str, tuple[TypeDecl, Module]]
    """Each type that the library declares, with the charter that declares it."""
    library_role_types: dict[str, tuple[RoleTypeDecl, Module]]
    """Each role type that the library declares, with the charter that declares it."""

    def __init__(self, library: Sequence[Module] = ()) -> None:
        self.library = list(library)
        self.library_types = {}
        self.library_role_types = {}
        for module in self.library:
            for declared in module.types:
                if declared.name in BUILTIN_TYPES or declared.name in self.library_types:
                    raise CharterError(
                        CHARTER_RULE, f"type '{declared.name}' is declared twice in the library", declared.span, module.source,
                    )
                self.library_types[declared.name] = (declared, module)
            for declared in module.role_types:
                if declared.name in BUILTIN_ROLE_TYPES or declared.name in self.library_role_types:
                    raise CharterError(
                        CHARTER_RULE, f"roleType '{declared.name}' is declared twice in the library", declared.span, module.source,
                    )
                self.library_role_types[declared.name] = (declared, module)

    def compile(self, module: Module, source: str | None = None) -> dict[str, Protocol]:
        """Every protocol that the charter *module* declares, by name.
        *source* is the text of the charter, for the places of refusals,
        when the module does not hold it."""
        return _Compilation(self, module, source).compile_all()

    def compile_documents(self, module: Module, source: str | None = None) -> dict[str, Document]:
        """The protocol document of every protocol that *module* declares,
        by name, each without a verdict."""
        return _Compilation(self, module, source).compile_all_documents()

    def compile_one(self, module: Module, name: str, source: str | None = None) -> Protocol:
        """The protocol *name* of the charter *module*, or of the library."""
        return _Compilation(self, module, source).compile(name)


class _Compilation:
    """One charter being compiled against the library of a compiler.

    It holds what the charter and the library declare together, the
    charter's own declarations first, and each protocol that it has
    flattened.  It is made for one charter and kept by nobody.
    """

    module: Module
    library: list[Module]
    source: str | None
    """The text that the places of refusals are in.  While a protocol of the
    library is flattened, it is the text of that protocol's module."""

    _compiler: Compiler
    # What the module and the library declare beside protocols.
    _type_aliases: dict[str, TypeExpr]
    _kinds: set[str]
    _annotations: set[str]
    _role_type_bases: dict[str, str]
    _role_type_metadata: dict[str, dict[str, Any]]
    # Each protocol that is flattened already, by its name.
    _flat_cache: dict[str, _Flat]
    # The text that a declaration's places are in, by the declaration's identity.
    _origin: dict[int, str | None]

    def __init__(self, compiler: Compiler, module: Module, source: str | None = None) -> None:
        self._compiler = compiler
        self.module = module
        self.library = compiler.library
        self.source = source if source is not None else module.source
        self._type_aliases = {}
        self._kinds = set()
        self._annotations = set()
        self._role_type_bases = {}
        self._role_type_metadata = {}
        self._flat_cache = {}
        self._origin = {}
        self._collect_declarations()

    # -- what the compiler asks of it ------------------------------------------

    def compile_all(self) -> dict[str, Protocol]:
        return {p.name: self.compile(p.name) for p in self.module.protocols}

    def compile_all_documents(self) -> dict[str, Document]:
        return {p.name: self.compile_document(p.name) for p in self.module.protocols}

    def compile(self, name: str) -> Protocol:
        """The protocol *name* of the charter: what the body of its document
        describes."""
        return self._compiled(name)[0]

    def compile_document(self, name: str) -> Document:
        """The protocol document of the protocol *name*, without a verdict:
        the body, and a head with the hash, the entries of the role types,
        the instructions of the messages and the passed-through annotations
        of the parameters.  This is what a compiler makes."""
        return self._compiled(name)[1]

    def _compiled(self, name: str) -> tuple[Protocol, Document]:
        decl = self._find_protocol(name, None)
        flat = self._flatten(decl, ())
        try:
            protocol, head = self._emit(decl, flat)
            document = ProtocolDocument(protocol, head).to_json()
        except CharterError:
            raise
        except RuleBroken as broken:
            # A rule that only the model or the document checks: the refusal
            # is their sentence and their rule, with the place every other
            # refusal has.  Where they name the rule of the form of a
            # document, the charter is what is at fault.
            rule = broken.rules[0]
            if rule == FORM_RULE:
                rule = CHARTER_RULE
            raise self._error(rule, str(broken), decl.span) from None
        return protocol, document

    def _error(self, rule: str, message: str, span: Span | None, source: str | None = None) -> CharterError:
        return CharterError(rule, message, span, self.source if source is None else source)

    # -- declarations ------------------------------------------------------

    def _collect_declarations(self) -> None:
        """Gather types, kinds, annotations and role types from the module,
        then the library.

        A library declaration never shadows a local one; the same type or
        role type name in two library modules is an error rather than a
        silent pick.  Kinds are nominal and have no body, so the same kind
        declared in several modules is one kind, and so it is with
        annotations.  A name is a type or a kind, never both.
        """
        self._declare_own_types()
        self._check_own_kinds()
        self._check_own_annotations()
        self._declare_annotations()
        self._declare_own_role_types()
        for protocol in self.module.protocols:
            self._origin[id(protocol)] = self.module.source
        self._declare_library_types()
        self._declare_library_role_types()
        for module in self.library:
            for protocol in module.protocols:
                self._origin.setdefault(id(protocol), module.source)
        self._declare_kinds()
        self._check_declarations()

    def _declare_own_types(self) -> None:
        for declared in self.module.types:
            if declared.name in BUILTIN_TYPES or declared.name in self._type_aliases:
                raise self._error(CHARTER_RULE, f"type '{declared.name}' is already declared", declared.span)
            self._type_aliases[declared.name] = declared.type
            self._origin[id(declared)] = self.module.source

    def _check_own_kinds(self) -> None:
        seen: set[str] = set()
        for declared in self.module.kinds:
            if declared.name in seen:
                raise self._error(CHARTER_RULE, f"{KIND_KEYWORD} '{declared.name}' is already declared", declared.span)
            seen.add(declared.name)

    def _check_own_annotations(self) -> None:
        seen: set[str] = set()
        for declared in self.module.annotations:
            if declared.name in seen:
                raise self._error(CHARTER_RULE, f"{ANNOTATION_KEYWORD} '{declared.name}' is already declared", declared.span)
            seen.add(declared.name)

    def _declare_annotations(self) -> None:
        for module in (self.module, *self.library):
            for declared in module.annotations:
                if declared.name in BUILTIN_ANNOTATIONS:
                    raise self._error(
                        CHARTER_RULE, f"{ANNOTATION_KEYWORD} '{declared.name}' is a built-in annotation", declared.span, module.source,
                    )
                self._annotations.add(declared.name)

    def _declare_own_role_types(self) -> None:
        for declared in self.module.role_types:
            # ROL-2: Agent is built in, and a role type is declared once.
            if declared.name in BUILTIN_ROLE_TYPES or declared.name in self._role_type_bases:
                raise self._error("ROL-2", f"roleType '{declared.name}' is already declared", declared.span)
            self._declare_role_type(declared, self.module.source)

    def _declare_role_type(self, declared: RoleTypeDecl, source: str | None) -> None:
        self._role_type_bases[declared.name] = declared.base or AGENT
        self._role_type_metadata[declared.name] = self._role_type_body(declared, source)
        self._origin[id(declared)] = source

    def _declare_library_types(self) -> None:
        """The types of the library, but for those that the charter declares
        itself."""
        for name, (declared, module) in self._compiler.library_types.items():
            if name not in self._type_aliases:
                self._type_aliases[name] = declared.type
                self._origin[id(declared)] = module.source

    def _declare_library_role_types(self) -> None:
        """The role types of the library, but for those that the charter
        declares itself."""
        for name, (declared, module) in self._compiler.library_role_types.items():
            if name not in self._role_type_bases:
                self._declare_role_type(declared, module.source)

    def _declare_kinds(self) -> None:
        for module in (self.module, *self.library):
            for declared in module.kinds:
                if declared.name in BUILTIN_TYPES:
                    raise self._error(
                        CHARTER_RULE, f"{KIND_KEYWORD} '{declared.name}' is a built-in type", declared.span, module.source,
                    )
                if declared.name in self._type_aliases:
                    raise self._error(
                        CHARTER_RULE,
                        f"{KIND_KEYWORD} '{declared.name}' is already declared as a type; a name is a type or a kind, not both",
                        declared.span, module.source,
                    )
                self._kinds.add(declared.name)

    def _check_declarations(self) -> None:
        """Every role type extends a declared one and none extends itself;
        every declared type names only what is declared, and its digits are
        digits."""
        for module in (self.module, *self.library):
            for role_type in module.role_types:
                self._role_type_chain(role_type.name, role_type.span)
            for declared in module.types:
                expanded = self._expand_type(declared.type, declared.span, (), module.source)
                self._check_digits(expanded, f"type '{declared.name}'", declared.span, module.source)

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
        the kind of each ``Ref<K>``.  *seen* holds the aliases that are being
        expanded.  *source* is the text *span* indexes into, when it is not
        the one being compiled."""
        match t:
            case NameExpr():
                return self._expand_named_type(t, span, seen, source)
            case OptionalExpr(inner=inner):
                return OptionalExpr(self._expand_type(inner, span, seen, source))
            case ListExpr(item=item):
                return ListExpr(self._expand_type(item, span, seen, source))
            case StructExpr(fields=fields):
                expanded: list[tuple[str, TypeExpr]] = []
                for name, field_type in fields:
                    expanded.append((name, self._expand_type(field_type, span, seen, source)))
                return StructExpr(tuple(expanded))
            case EnumExpr(values=values):
                self._check_enumeration(values, span, source)
                return t
            case DecimalExpr(args=args):
                if self._digits_refusal(t) is not None:
                    return t    # refused later, where the owner of the type is known (_check_digits)
                # Two spellings of one number are one type (``Decimal(012, 2)``).
                return DecimalExpr((str(int(args[0])), str(int(args[1]))))
            case RefExpr():
                self._check_ref_kind(t, span, source)
                return t
            case _:
                raise TypeError(f"{t!r} is not a type of the syntax tree")

    def _expand_named_type(self, t: NameExpr, span: Span | None, seen: tuple[str, ...], source: str | None) -> TypeExpr:
        """A name is a built-in scalar, or a declared type, which is
        replaced by its definition.  Any other name is refused."""
        if t.name in BUILTIN_TYPES:
            return t
        if t.name in self._type_aliases:
            if t.name in seen:
                raise self._error(CHARTER_RULE, f"type '{t.name}' is defined in terms of itself", span, source)
            return self._expand_type(self._type_aliases[t.name], span, (*seen, t.name), source)
        if t.name in self._kinds:
            raise self._error(
                CHARTER_RULE, f"'{t.name}' is a kind, not a type; a binding refers to one as Ref<{t.name}>", span, source,
            )
        raise self._error(CHARTER_RULE, f"unknown type '{t.name}'", span, source)

    def _check_enumeration(self, values: tuple[str, ...], span: Span | None, source: str | None) -> None:
        """No value of an enumeration is written twice."""
        seen: list[str] = []
        for value in values:
            if value in seen:
                raise self._error(CHARTER_RULE, f"enumeration repeats the value {value!r}", span, source)
            seen.append(value)

    @staticmethod
    def _digits_refusal(t: DecimalExpr) -> str | None:
        """Why the digits of ``Decimal(p, s)`` are not digits, or ``None``
        (record 0030): two whole numbers, the precision at least 1, the scale
        from 0 to it (:func:`~flint.model.models.digits_refusal`, the model's
        wording)."""
        if len(t.args) != 2:
            return f"Decimal({', '.join(t.args)}): {DIGITS_ARGUMENTS}"
        for written in t.args:
            if re.fullmatch(r"[0-9]+", written) is None:
                return f"Decimal({', '.join(t.args)}): {DIGITS_ARGUMENTS}"
        return digits_refusal(int(t.args[0]), int(t.args[1]))

    def _check_digits(self, t: TypeExpr, owner: str, span: Span | None, source: str | None = None) -> None:
        """Refuse a ``Decimal(p, s)`` anywhere in the expanded *t* whose
        digits are not, naming *owner* (``binding 'amount'``, ``type 'Money'``)."""
        match t:
            case DecimalExpr():
                reason = self._digits_refusal(t)
                if reason is not None:
                    raise self._error(CHARTER_RULE, f"{owner}: {reason}", span, source)
            case OptionalExpr(inner=inner) | ListExpr(item=inner):
                self._check_digits(inner, owner, span, source)
            case StructExpr(fields=fields):
                for _, field_type in fields:
                    self._check_digits(field_type, owner, span, source)
            case NameExpr() | RefExpr() | EnumExpr():
                pass    # no digits
            case _:
                raise TypeError(f"{t!r} is not a type of the syntax tree")

    def _check_ref_kind(self, t: RefExpr, span: Span | None, source: str | None) -> None:
        """``K`` is a kind the charter declares.  None is built in, so a
        mistyped kind is noticed."""
        if t.of in self._kinds:
            return
        raise self._error(
            CHARTER_RULE, f"unknown kind '{t.of}' in Ref<{t.of}>: declare it with '{KIND_KEYWORD} {t.of};'", span, source,
        )

    @staticmethod
    def _lower_type(t: TypeExpr) -> ParamType:
        """The type of the model for *t*, a type of the syntax tree with its
        aliases expanded and its digits checked."""
        match t:
            case NameExpr(name=name):
                return ScalarType(Scalar(name))    # one of BUILTIN_TYPES: every other name was expanded or refused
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
        """Section 16.5: equal, or ``T`` into ``T?``.  Returns the joined type."""
        if a == b:
            return a
        if isinstance(a, OptionalExpr) and a.inner == b:
            return a
        if isinstance(b, OptionalExpr) and b.inner == a:
            return b
        return None

    # -- role types --------------------------------------------------------

    def _role_type_body(self, declared: RoleTypeDecl, source: str | None) -> dict[str, Any]:
        """The entries of a ``roleType`` declaration's body, by name.  An
        entry written twice is refused."""
        body: dict[str, Any] = {}
        for key, value in declared.metadata:
            if key in body:
                raise self._error(CHARTER_RULE, f"roleType '{declared.name}' gives the entry '{key}' twice", declared.span, source)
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
        self._add_role_declarations(decl, flat)
        self._add_binding_declarations(decl, flat)
        self._add_message_declarations(decl, flat)

        if decl.includes or decl.aliases or decl.aligns:
            self._compose(decl, flat, stack)

        self._check_messages(decl, flat)
        self._flat_cache[decl.name] = flat
        return flat

    # -- the declarations of one protocol ------------------------------------

    def _add_role_declarations(self, decl: ProtocolDecl, flat: _Flat) -> None:
        for role in decl.roles:
            if role.name in flat.roles:
                raise self._error("PRO-3", f"role '{role.name}' is declared twice", role.span)
            self._role_type_chain(role.type, role.span)     # the type is Agent or declared
            flat.roles[role.name] = _Role(role.name, role.type, role.span)

    def _add_binding_declarations(self, decl: ProtocolDecl, flat: _Flat) -> None:
        for binding in decl.bindings:
            if binding.name in flat.params:
                raise self._error("PRO-3", f"binding '{binding.name}' is declared twice", binding.span)
            flat.params[binding.name] = self._parameter_of(binding)

    def _add_message_declarations(self, decl: ProtocolDecl, flat: _Flat) -> None:
        for message in decl.messages:
            for earlier in flat.messages:
                if earlier.name == message.name:
                    raise self._error("PRO-3", f"message '{message.name}' is declared twice", message.span)
            adorned: dict[str, Adornment] = {}
            for parameter in message.params:
                if parameter.name in adorned:
                    # MSG-3 when the two adornments differ; MSG-2 when the
                    # parameter is written twice with one adornment.
                    rule = "MSG-2" if adorned[parameter.name] is parameter.adornment else "MSG-3"
                    raise self._error(rule, f"'{parameter.name}' appears twice in message '{message.name}'", parameter.span)
                adorned[parameter.name] = parameter.adornment
            flat.messages.append(_Message(
                name=message.name,
                sender=message.sender,
                receiver=message.receiver,
                params=tuple((parameter.adornment, parameter.name) for parameter in message.params),
                doc=message.doc,
                span=message.span,
            ))

    # -- one binding -----------------------------------------------------------

    def _parameter_of(self, binding: BindingDecl) -> _Param:
        """The parameter that *binding* declares: its annotations read and
        checked, and its type with the aliases expanded."""
        passed = self._passed_annotations(binding)
        marks = self._marks_of(binding)
        key = "key" in marks
        external = "external" in marks
        private = "private" in marks
        nilable = "nilable" in marks
        personal = "personal" in marks
        self._check_marks_agree(binding, key, external, private, nilable, personal)
        return _Param(
            name=binding.name,
            type=self._binding_type(binding, key),
            key=key,
            external=external,
            role=self._role_of(binding),
            span=binding.span,
            private=private,
            nilable=nilable,
            personal=personal,
            annotations=tuple(sorted(passed.items())),
        )

    def _passed_annotations(self, binding: BindingDecl) -> dict[str, Any]:
        """The annotations of *binding* that the charter declares, each with
        its argument.  The compiler passes them through and reads nothing
        into them."""
        passed: dict[str, Any] = {}
        for annotation in binding.annotations:
            if annotation.name in KNOWN_ANNOTATIONS:
                continue
            if annotation.name not in self._annotations:
                raise self._error(
                    CHARTER_RULE,
                    f"binding '{binding.name}': unknown annotation '@{annotation.name}'; "
                    f"one that is not built in is declared first, as in '{ANNOTATION_KEYWORD} {annotation.name};'",
                    binding.span,
                )
            if annotation.name in passed:
                raise self._error(CHARTER_RULE, f"binding '{binding.name}': '@{annotation.name}' is written twice", binding.span)
            passed[annotation.name] = self._annotation_argument(binding.name, annotation.name, annotation.args, binding.span)
        return passed

    def _annotation_argument(self, binding: str, name: str, raw: str | None, span: Span | None) -> Any:
        """The argument of a passed-through annotation: nothing, written
        ``@name``, or one JSON value between the parens.  ``null`` is not an
        argument: an annotation with none is written without parens."""
        if raw is None:
            return None
        try:
            argument = parse_json_text(raw)
        except ValueError:
            raise self._error(
                CHARTER_RULE, f"binding '{binding}': the argument of '@{name}' is one JSON value, not {raw.strip()!r}", span,
            ) from None
        if argument is None:
            raise self._error(CHARTER_RULE, f"binding '{binding}': '@{name}(null)' has no argument; write '@{name}'", span)
        return argument

    def _marks_of(self, binding: BindingDecl) -> set[str]:
        """The built-in marks that *binding* carries, of those that take no
        argument: ``key``, ``external``, ``private``, ``nilable``,
        ``personal``.  One written with an argument is refused."""
        marks: set[str] = set()
        for annotation in binding.annotations:
            if annotation.name in MARKS_WITHOUT_ARGUMENT:
                if annotation.args is not None:
                    raise self._error(CHARTER_RULE, f"binding '{binding.name}': @{annotation.name} takes no argument", binding.span)
                marks.add(annotation.name)
        return marks

    def _check_marks_agree(
        self, binding: BindingDecl, key: bool, external: bool, private: bool, nilable: bool, personal: bool,
    ) -> None:
        """The rules about the marks of one parameter (PAR-2, PAR-3, PAR-5,
        PAR-6), in the model's wording."""
        reason = personal_refusal(personal, key)
        if reason is not None:
            raise self._error("PAR-5", f"binding '{binding.name}': {reason}", binding.span)
        if private and key:
            raise self._error("PAR-2", f"binding '{binding.name}': a key is public and cannot be @private", binding.span)
        reason = nilable_refusal(nilable, key, private, external)
        if reason is not None:
            # PAR-3: a key is not nilable.  PAR-6: a nilable parameter is
            # neither private nor external.
            rule = "PAR-3" if key else "PAR-6"
            raise self._error(rule, f"binding '{binding.name}': {reason}", binding.span)

    def _binding_type(self, binding: BindingDecl, key: bool) -> TypeExpr:
        """The type of *binding* with its aliases expanded and its digits
        checked.  A key has no optional type (PAR-4)."""
        expanded = self._expand_type(binding.type, binding.span, ())
        self._check_digits(expanded, f"binding '{binding.name}'", binding.span)
        if key and isinstance(expanded, OptionalExpr):
            raise self._error("PAR-4", f"key '{binding.name}' cannot have an optional type", binding.span)
        return expanded

    def _role_of(self, binding: BindingDecl) -> str | None:
        """The role that ``@role(Name)`` names on *binding*, or ``None``."""
        role: str | None = None
        for annotation in binding.annotations:
            if annotation.name == "role":
                if not annotation.args or not is_part(annotation.args.strip()):
                    raise self._error(
                        CHARTER_RULE, f"binding '{binding.name}': @role needs a role name, as in @role(Worker)", binding.span,
                    )
                role = annotation.args.strip()
        return role

    # -- composition -------------------------------------------------------

    def _compose(self, decl: ProtocolDecl, flat: _Flat, stack: tuple[str, ...]) -> None:
        """Section 16.6: expand the includes, give each member its name in
        the composite, and fold what ``aliases`` and ``align`` say is one."""
        components: dict[str, _Flat] = {}
        for include in decl.includes:
            if include.alias in components:
                raise self._error(CHARTER_RULE, f"include alias '{include.alias}' is used twice", include.span)
            included = self._find_protocol(include.protocol, include.span)
            components[include.alias] = self._flatten(included, (*stack, decl.name))
        composition = _Composition(self, flat, components)
        for alias in decl.aliases:
            composition.add_alias(alias)
        for align in decl.aligns:
            composition.add_align(align)
        composition.merge()

    def _check_messages(self, decl: ProtocolDecl, flat: _Flat) -> None:
        for message in flat.messages:
            if message.sender not in flat.roles:
                raise self._error("MSG-1", f"message '{message.name}': unknown sender '{message.sender}'", message.span)
            if message.receiver not in flat.roles:
                raise self._error("MSG-1", f"message '{message.name}': unknown recipient '{message.receiver}'", message.span)
            if message.sender == message.receiver:
                raise self._error(
                    "MSG-1", f"message '{message.name}': sender and recipient are both '{message.sender}'", message.span,
                )
            for adornment, name in message.params:
                if name not in flat.params:
                    raise self._error("MSG-2", f"message '{message.name}': unknown binding '{name}'", message.span)
                param = flat.params[name]
                if adornment is Adornment.NIL and param.key:
                    raise self._error("MSG-5", f"message '{message.name}': key '{name}' must not be adorned nil", message.span)
                if adornment is Adornment.OUT and param.external:
                    raise self._error(
                        "MSG-6", f"message '{message.name}': '{name}' is @external and cannot be produced", message.span,
                    )
                if adornment is Adornment.NIL and param.external:
                    raise self._error(
                        "MSG-6", f"message '{message.name}': '{name}' is @external and cannot be adorned nil", message.span,
                    )
        produced: set[str] = set()
        for message in flat.messages:
            for adornment, name in message.params:
                if adornment is Adornment.OUT:
                    produced.add(name)
        for param in flat.params.values():
            if param.role is not None and param.role not in flat.roles:
                raise self._error("PAR-8", f"binding '{param.name}': @role names unknown role '{param.role}'", param.span)
            # BSPL section 3.3: "a parameter that is adorned out in the
            # declaration must be out in at least one reference".  A binding
            # that is not @external and that no message binds out never has
            # a value.  The model refuses the same in any form.
            if not param.external and param.name not in produced:
                raise self._error(
                    "MSG-7", f"binding '{param.name}' is not @external and no message binds it out", param.span,
                )
        if not any(param.key for param in flat.params.values()):
            raise self._error("PAR-1", f"protocol '{decl.name}' declares no @key binding", decl.span)
        # Every message carries a key (R-11.1-2, BSPL L3; record 0020).
        for message in flat.messages:
            if not any(flat.params[name].key for _, name in message.params):
                raise self._error("MSG-4", f"message '{message.name}' carries no @key binding", message.span)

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
                external=p.external,
                key=p.key, type=self._lower_type(p.type), role=p.role, private=p.private, nilable=p.nilable,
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


# --- Composition ------------------------------------------------------------


@dataclass(frozen=True)
class _Member:
    """A role or a binding that an alias or an ``align`` names: of the
    composite itself, when *namespace* is the empty string, or of the
    component that was included under the alias *namespace*."""

    kind: str   # "role" or "binding"
    namespace: str
    name: str

    def written(self) -> str:
        """The member as a charter writes it: ``review.itemId``, or ``itemId``."""
        return f"{self.namespace}.{self.name}" if self.namespace else self.name


class _Composition:
    """One protocol put together from the protocols that it includes.

    Each included protocol is a *component*, flattened already, under the
    alias of its ``include``.  A member of a component gets the name
    ``alias.member`` in the composite.

    ``aliases`` and ``align`` say that several members are one.  The members
    that are one form a *class*.  A class has one name, which every member
    of it gets, and it is of roles or of bindings.

    :meth:`add_alias` and :meth:`add_align` form the classes.  :meth:`merge`
    then makes one declaration of each class, gives every other member its
    name, renames the messages, and puts the result in the place of the
    composite's own declarations.
    """

    # The compilation, for refusals and for the rules of types and role types.
    _compilation: _Compilation
    # What the composite declares itself.
    _own: _Flat
    # Each included protocol, by the alias of its include.
    _components: dict[str, _Flat]
    # The classes, in the order they are formed; of each its kind ("role" or
    # "binding") and its members; and of each member, by its namespace and
    # name, its class.
    _classes: list[str]
    _kind_of_class: dict[str, str]
    _members_of_class: dict[str, list[tuple[_Member, Span]]]
    _class_of: dict[tuple[str, str], str]
    # The declarations of the composite, by their names in it.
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

    def _error(self, message: str, span: Span | None) -> CharterError:
        return self._compilation._error(CHARTER_RULE, message, span)

    def _declarations(self, namespace: str) -> _Flat:
        """What the composite itself declares, or what a component does."""
        return self._components[namespace] if namespace else self._own

    # -- forming the classes ---------------------------------------------------

    def add_alias(self, alias: AliasDecl) -> None:
        """``name: a.x | b.y;``: the members are one, under *name*.  When
        the composite declares *name* itself, that declaration is one more
        member."""
        members = [self._member(written, alias.span) for written in alias.members]
        kind = members[0].kind
        for member in members:
            if member.kind != kind:
                raise self._error(f"alias '{alias.name}' mixes roles and bindings", alias.span)
        own_kind = self._own_kind(alias.name)
        if own_kind is not None and own_kind != kind:
            raise self._error(f"alias '{alias.name}' collides with a declared {own_kind}", alias.span)
        if own_kind is not None:
            members.append(_Member(kind, "", alias.name))
        self._unite(alias.name, members, kind, alias.span)

    def add_align(self, align: AlignDecl) -> None:
        """``a.x == b.y;``: the two are one.  The class is the one that
        either is in already, or a new one named as the left side is
        written."""
        left = self._member(align.left, align.span)
        right = self._member(align.right, align.span)
        if left.kind != right.kind:
            raise self._error(f"'{align.left}' and '{align.right}' are not the same kind", align.span)
        existing = self._class_of.get((left.namespace, left.name)) or self._class_of.get((right.namespace, right.name))
        self._unite(existing or align.left, [left, right], left.kind, align.span)

    def _member(self, written: str, span: Span) -> _Member:
        """The member that *written* names: ``alias.name`` for a member of a
        component, ``name`` for one the composite declares."""
        namespace, _, name = written.rpartition(".")
        if namespace and namespace not in self._components:
            raise self._error(f"'{namespace}' is not an include alias", span)
        declared = self._declarations(namespace)
        if name in declared.roles:
            return _Member("role", namespace, name)
        if name in declared.params:
            return _Member("binding", namespace, name)
        raise self._error(f"'{written}' names neither a role nor a binding", span)

    def _own_kind(self, name: str) -> str | None:
        """Whether the composite itself declares *name*, and as what."""
        if name in self._own.roles:
            return "role"
        if name in self._own.params:
            return "binding"
        return None

    def _unite(self, class_name: str, members: list[_Member], kind: str, span: Span) -> None:
        """Put *members* in the class *class_name*, which is of *kind*."""
        if class_name in self._kind_of_class and self._kind_of_class[class_name] != kind:
            raise self._error(f"'{class_name}' aliases both a role and a binding", span)
        self._kind_of_class[class_name] = kind
        if class_name not in self._members_of_class:
            self._members_of_class[class_name] = []
            self._classes.append(class_name)
        for member in members:
            key = (member.namespace, member.name)
            if key in self._class_of and self._class_of[key] != class_name:
                raise self._error(f"'{member.written()}' is already aliased as '{self._class_of[key]}'", span)
            self._class_of[key] = class_name
            self._members_of_class[class_name].append((member, span))

    # -- merging ---------------------------------------------------------------

    def merge(self) -> None:
        """Make the declarations of the composite and put them in the place
        of its own."""
        self._merge_classes()
        self._merge_own_declarations()
        self._merge_components()
        self._own.replace(self._roles, self._params, self._renamed_messages())

    def _name_in_composite(self, namespace: str, name: str) -> str:
        """The name that a member has in the composite: the name of its
        class; with no class, ``alias.name`` for a member of a component and
        the name itself for one the composite declares."""
        key = (namespace, name)
        if key in self._class_of:
            return self._class_of[key]
        return f"{namespace}.{name}" if namespace else name

    def _merge_classes(self) -> None:
        """The classes first, in the order they were formed: this fixes the
        order of the composite's keys (section 16.5) and of its roles."""
        for class_name in self._classes:
            for member, span in self._members_of_class[class_name]:
                declared = self._declarations(member.namespace)
                if self._kind_of_class[class_name] == "role":
                    self._merge_role(class_name, declared.roles[member.name], span)
                else:
                    self._merge_param(class_name, declared.params[member.name], span)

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
                if param.role is not None:
                    # The role that the parameter names has a name in the composite too.
                    param = replace(param, role=self._name_in_composite(namespace, param.role))
                self._merge_param(self._name_in_composite(namespace, name), param, None)

    def _merge_role(self, name: str, role: _Role, span: Span | None) -> None:
        """Add *role* under *name*.  Where a role of that name is there
        already, the two are one, with the more specific of their types."""
        if name not in self._roles:
            self._roles[name] = _Role(name, role.type, span or role.span)
            return
        current = self._roles[name]
        joined = self._compilation._role_types_compatible(current.type, role.type, span)
        if joined is None:
            raise self._error(f"role '{name}' aliases incompatible role types '{current.type}' and '{role.type}'", span)
        self._roles[name] = _Role(name, joined, span or role.span)

    def _merge_param(self, name: str, param: _Param, span: Span | None) -> None:
        """Add *param* under *name*.  Where a parameter of that name is
        there already, the two are one."""
        if name not in self._params:
            self._params[name] = replace(param, name=name, span=span or param.span)
            return
        current = self._params[name]
        joined = _Compilation._types_compatible(current.type, param.type)
        if joined is None:
            raise self._error(f"binding '{name}' aliases incompatible types", span)
        if current.key != param.key:
            raise self._error(f"binding '{name}' aliases a key with a non-key", span)
        # The annotations of both, each once; one name with two arguments is refused.
        carried = dict(current.annotations)
        for annotation, argument in param.annotations:
            if annotation in carried and carried[annotation] != argument:
                raise self._error(f"binding '{name}' aliases two arguments of '@{annotation}'", span)
            carried[annotation] = argument
        self._params[name] = _Param(
            name=name,
            type=joined,
            key=current.key,
            external=current.external and param.external,
            role=current.role or param.role,
            span=span or param.span,
            # Aliasing a private binding with a public one makes it public.
            private=current.private and param.private,
            # Nilable only when every member of the class is (R-9.11-6).
            nilable=current.nilable and param.nilable,
            # Personal when any member of the class is: the data is the same data.
            personal=current.personal or param.personal,
            annotations=tuple(sorted(carried.items())),
        )

    def _renamed_messages(self) -> list[_Message]:
        """The messages of the composite: its own, then those of each
        component under ``alias.Message``, each with its roles and
        parameters under their names in the composite."""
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
            span=None if namespace else message.span,
        )
