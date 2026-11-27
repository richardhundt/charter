"""Parsita grammar for the charter language (the platform's spec v0.3, sections 5 to
10 and 16).  There are no extension blocks: ``constraints`` and ``project``
are not part of the language (Richard, 2026-11-26), so a charter that has
one does not parse.

The grammar produces the syntax tree in :mod:`flint.ail.ast`.  It
is deliberately close to the spec's own EBNF so the two can be read side by
side.  Comments ``//`` and ``/* */`` are whitespace; ``///`` lines are doc
comments and attach to the message that follows them.
"""

from __future__ import annotations

import json

from typing import Any

from collections.abc import Sequence

from parsita import ParserContext, fwd, lit, opt, reg, rep, rep1sep, repsep
from parsita import options as _options
from parsita.parsers import Parser
from parsita.state import Continue, Failure, Reader, State, StringReader, Success

from flint.ail.ast import (
    Adornment,
    AliasDecl,
    AlignDecl,
    Annotation,
    AnnotationDecl,
    BindingDecl,
    DecimalType,
    IncludeDecl,
    KindDecl,
    KeyView,
    EnumType,
    ListType,
    MessageDecl,
    MessageParam,
    Module,
    NamedType,
    OptionalType,
    ProtocolDecl,
    StructType,
    RefType,
    RoleDecl,
    RoleTypeDecl,
    TypeDecl,
    TypeExpr,
)
from flint.ail.errors import CHARTER_RULE, CharterError, Span

ANNOTATION_KEYWORD = "annotation"
"""The keyword of an annotation declaration, ``annotation retention;``.  The
one place the word is spelled: the compiler's messages and the printer read
it from here."""

KIND_KEYWORD = "kind"
"""The keyword of a kind declaration, ``kind Reviewer;`` (spec 6.10).  The
one place the word is spelled: the compiler's messages and the printer read
it from here.  The Studio's highlighter mirrors it in
``studio/src/lib/charter-language.ts`` (``KIND_KEYWORD``)."""

# Whitespace: the space, the tab, the carriage return and the line feed;
# ``//`` comments (but not ``///``) and block comments.  No other character
# separates tokens: a no-break space, for one, is not white space.
WHITESPACE = r"(?:[ \t\r\n]+|//(?!/)[^\n]*|/\*[\s\S]*?\*/)*"


# --- Custom terminal parsers -----------------------------------------------


class _Position(Parser[str, int]):
    """Consume nothing; yield the source offset after leading whitespace."""

    def __init__(self, whitespace: Parser[str, object] | None) -> None:
        super().__init__()
        self.whitespace = whitespace

    def _consume(self, state: State, reader: Reader[str]) -> Continue[str, int] | None:
        if self.whitespace is not None:
            status = self.whitespace.consume(state, reader)
            assert status is not None, "the whitespace parser always succeeds"
            reader = status.remainder
        return Continue(reader, reader.position)

    def __repr__(self) -> str:
        return self.name_or_nothing() + "pos"


class _Balanced(Parser[str, str]):
    """``open`` ... matching ``close``; yields the raw text in between.

    Nesting is honoured and double-quoted strings are skipped, so an
    annotation's ``({ label: "a (b)" })`` parses without the grammar
    knowing its contents.
    """

    def __init__(self, open_: str, close: str, whitespace: Parser[str, object] | None) -> None:
        super().__init__()
        self.open = open_
        self.close = close
        self.whitespace = whitespace

    def _consume(self, state: State, reader: Reader[str]) -> Continue[str, str] | None:
        if self.whitespace is not None:
            status = self.whitespace.consume(state, reader)
            assert status is not None, "the whitespace parser always succeeds"
            reader = status.remainder
        assert isinstance(reader, StringReader), "the charter parser reads strings"
        src: str = reader.source
        i = reader.position
        if i >= len(src) or src[i] != self.open:
            state.register_failure(repr(self.open), reader)
            return None
        depth = 0
        j = i
        while j < len(src):
            c = src[j]
            if c == '"':
                j += 1
                while j < len(src) and src[j] != '"':
                    j += 2 if src[j] == "\\" else 1
            elif c == self.open:
                depth += 1
            elif c == self.close:
                depth -= 1
                if depth == 0:
                    break
            j += 1
        else:
            state.register_failure(f"matching {self.close!r}", reader)
            return None
        inner = src[i + 1 : j]
        rest: Reader[str] = reader.drop(j + 1 - i)
        if self.whitespace is not None:
            status = self.whitespace.consume(state, rest)
            assert status is not None, "the whitespace parser always succeeds"
            rest = status.remainder
        return Continue(rest, inner)

    def __repr__(self) -> str:
        return self.name_or_nothing() + f"balanced({self.open!r}, {self.close!r})"


def _pos() -> Parser[str, int]:
    return _Position(_options.whitespace)


def _balanced(open_: str, close: str) -> Parser[str, str]:
    return _Balanced(open_, close, _options.whitespace)


def _kw(word: str) -> Parser[str, str]:
    """A keyword: the word followed by a non-identifier character."""
    return reg(rf"{word}\b")


def _spanned(parser: Parser[str, Any]) -> Parser[str, tuple[Span, Any]]:
    """Wrap *parser* so it yields ``(Span, value)``."""
    return (_pos() & parser & _pos()) > (lambda r: (Span(r[0], r[2]), r[1]))


# --- Tree builders ----------------------------------------------------------


def _apply_suffixes(r: Any) -> TypeExpr:
    t: TypeExpr = r[0]
    for suffix in r[1]:
        t = OptionalType(t) if suffix == "?" else ListType(t)
    return t


def _struct(fields: Any) -> StructType:
    return StructType(tuple((name, t) for name, t in fields))


def _enum(values: Any) -> EnumType:
    return EnumType(tuple(_string_literal(v) for v in values))


def _annotation(r: Any) -> Annotation:
    name, args = r
    return Annotation(name, args[0] if args else None)


def _string_literal(text: str) -> str:
    """The token is a JSON string by the grammar: every character as it is
    written, every escape as JSON reads it."""
    value: str = json.loads(text)
    return value


def _number_literal(text: str) -> int | float:
    """The token is digits, with a point and more digits or without: a whole
    number without the point, and a number with a fraction with it."""
    if "." in text:
        return float(text)
    return int(text)


def _word_literal(text: str) -> str | bool:
    """A bare word is ``true``, ``false``, or a string of its own letters.
    No word is a number: ``inf`` and ``nan`` are the strings they spell."""
    if text == "true":
        return True
    if text == "false":
        return False
    return text


def _type_decl(r: Any) -> TypeDecl:
    span, (name, t) = r
    return TypeDecl(name, t, span)


def _kind_decl(r: Any) -> KindDecl:
    span, name = r
    return KindDecl(name, span)


def _annotation_decl(r: Any) -> AnnotationDecl:
    span, name = r
    return AnnotationDecl(name, span)


def _role_type_decl(r: Any) -> RoleTypeDecl:
    span, (name, base, body) = r
    meta = tuple((k, v) for k, v in (body[0] if body else []))
    return RoleTypeDecl(name, base[0] if base else None, meta, span)


def _role(r: Any) -> RoleDecl:
    span, (name, type_name) = r
    return RoleDecl(name, type_name, span)


def _binding(r: Any) -> BindingDecl:
    span, (name, t, annotations) = r
    return BindingDecl(name, t, tuple(annotations), span)


def _key_view(r: Any) -> KeyView:
    span, (name, params) = r
    return KeyView(name, tuple(params), span)


def _message_param(r: Any) -> MessageParam:
    span, (adornment, name) = r
    return MessageParam(Adornment(adornment), name, span)


def _doc_text(lines: list[str]) -> str:
    return "\n".join(line[3:].strip() for line in lines).strip()


def _message(r: Any) -> MessageDecl:
    span, (doc, sender, receiver, name, params) = r
    return MessageDecl(sender, receiver, name, tuple(params), _doc_text(doc), span)


def _include(r: Any) -> IncludeDecl:
    span, (protocol, alias) = r
    return IncludeDecl(protocol, alias, span)


def _alias(r: Any) -> AliasDecl:
    span, (name, members) = r
    return AliasDecl(name, tuple(members), span)


def _align(r: Any) -> AlignDecl:
    span, (left, right) = r
    return AlignDecl(left, right, span)


def _protocol(r: Any) -> ProtocolDecl:
    span, (doc, name, items) = r
    roles: list[RoleDecl] = []
    bindings: list[BindingDecl] = []
    keys: list[KeyView] = []
    messages: list[MessageDecl] = []
    includes: list[IncludeDecl] = []
    aliases: list[AliasDecl] = []
    aligns: list[AlignDecl] = []
    buckets: dict[str, list[Any]] = {
        "roles": roles, "bindings": bindings, "keys": keys, "messages": messages,
        "include": includes, "aliases": aliases, "align": aligns,
    }
    for kind, value in items:
        if kind == "include":
            buckets[kind].append(value)
        else:
            buckets[kind].extend(value)
    return ProtocolDecl(
        name=name, span=span, doc=_doc_text(doc), roles=tuple(roles), bindings=tuple(bindings),
        keys=tuple(keys), messages=tuple(messages), includes=tuple(includes),
        aliases=tuple(aliases), aligns=tuple(aligns),
    )


def _module(items: Sequence[tuple[str, Any]]) -> Module:
    types = tuple(v for k, v in items if k == "type")
    role_types = tuple(v for k, v in items if k == "roleType")
    protocols = tuple(v for k, v in items if k == "protocol")
    kinds = tuple(v for k, v in items if k == "kind")
    annotations = tuple(v for k, v in items if k == "annotation")
    return Module(types=types, role_types=role_types, protocols=protocols, kinds=kinds, annotations=annotations)


def _tag(kind: str):
    return lambda value: (kind, value)


# --- The grammar ------------------------------------------------------------


class CharterGrammar(ParserContext, whitespace=WHITESPACE):  # type: ignore[call-arg]
    # Section 5: lexical conventions
    ident = reg(r"[A-Za-z][A-Za-z0-9_]*")
    qname = rep1sep(ident, ".") > ".".join
    doc = reg(r"///[^\n]*")
    # A string literal is a JSON string (RFC 8259): any character but a quote,
    # a backslash or a control character, or one of JSON's escapes.  Another
    # escape, or a line break inside the quotes, is not a string.
    string = reg(r'"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9A-Fa-f]{4}))*"')
    number = reg(r"-?[0-9]+(?:\.[0-9]+)?")
    literal = (string > _string_literal) | (number > _number_literal) | (ident > _word_literal)

    # Section 6: type expressions (recursive through structs)
    type_expr: Parser[str, TypeExpr] = fwd()
    ref_type = (_kw("Ref") >> "<" >> qname << ">") > RefType
    decimal_type = (_kw("Decimal") >> "(" >> repsep(number | ident | string, ",") << ")") > (lambda a: DecimalType(tuple(a)))
    struct_field = ident << ":" & type_expr << ";"
    struct_type = ("{" >> rep(struct_field) << "}") > _struct
    enum_type = rep1sep(string, "|") > _enum
    named_type = ident > NamedType
    paren_type = "(" >> type_expr << ")"
    type_atom = ref_type | decimal_type | struct_type | enum_type | paren_type | named_type
    type_suffix = lit("?") | lit("[]")
    type_expr.define((type_atom & rep(type_suffix)) > _apply_suffixes)
    type_decl = _spanned(rep(doc) >> _kw("type") >> ident << "=" & type_expr << ";") > _type_decl

    # Section 6.10: kinds a reference may name
    kind_decl = _spanned(rep(doc) >> _kw(KIND_KEYWORD) >> ident << ";") > _kind_decl

    # Annotations a binding may carry beside the built-in ones
    annotation_decl = _spanned(rep(doc) >> _kw(ANNOTATION_KEYWORD) >> ident << ";") > _annotation_decl

    # Section 7: role types
    meta_entry = ident << ":" & literal << ";"
    role_type_body = "{" >> rep(meta_entry) << "}"
    role_type_decl = _spanned(
        rep(doc) >> _kw("roleType") >> ident & opt(_kw("extends") >> ident) & opt(role_type_body)
    ) > _role_type_decl

    # Section 9: bindings
    annotation = ("@" >> ident & opt(_balanced("(", ")"))) > _annotation
    binding = _spanned(ident << ":" & type_expr & rep(annotation) << ";") > _binding
    bindings_block = (_kw("bindings") >> "{" >> rep(binding) << "}") > _tag("bindings")
    key_view = _spanned(ident << "(" & repsep(ident, ",") << ")" << ";") > _key_view
    keys_block = (_kw("keys") >> "{" >> rep(key_view) << "}") > _tag("keys")

    # Section 7.3: roles
    role = _spanned(ident << ":" & ident << ";") > _role
    roles_block = (_kw("roles") >> "{" >> rep(role) << "}") > _tag("roles")

    # Section 10: messages
    adornment = reg(r"(?:in|out|nil)\b")
    message_param = _spanned(adornment & ident << ";") > _message_param
    message = _spanned(
        rep(doc) & ident << "->" & ident << "." & ident << "{" & rep(message_param) << "}"
    ) > _message
    messages_block = (_kw("messages") >> "{" >> rep(message) << "}") > _tag("messages")

    # Section 16: composition
    include = _spanned(_kw("include") >> ident << _kw("as") & ident << ";") > _include
    include_item = include > _tag("include")
    alias = _spanned(ident << ":" & rep1sep(qname, "|") << ";") > _alias
    aliases_block = (_kw("aliases") >> "{" >> rep(alias) << "}") > _tag("aliases")
    align = _spanned(qname << "==" & qname << ";") > _align
    align_block = (_kw("align") >> "{" >> rep(align) << "}") > _tag("align")

    # Section 8: protocol
    body_item = (
        roles_block | bindings_block | keys_block | messages_block
        | include_item | aliases_block | align_block
    )
    protocol = _spanned(
        rep(doc) & _kw("protocol") >> ident << "{" & rep(body_item) << "}"
    ) > _protocol

    module_item = (
        (type_decl > _tag("type"))
        | (kind_decl > _tag("kind"))
        | (annotation_decl > _tag("annotation"))
        | (role_type_decl > _tag("roleType"))
        | (protocol > _tag("protocol"))
    )
    module = rep(module_item) > _module


# --- Entry point ------------------------------------------------------------


def parse_charter(source: str) -> Module:
    """Parse charter *source* into a :class:`Module`.

    Text that is not a charter raises :class:`CharterError`, which names the
    rule of the charter and the farthest point that the parser reached.
    """
    result = CharterGrammar.module.parse(source)
    if isinstance(result, Success):
        module = result.unwrap()
        return Module(
            types=module.types, role_types=module.role_types, protocols=module.protocols,
            kinds=module.kinds, annotations=module.annotations, source=source,
        )
    assert isinstance(result, Failure), "a parse that did not succeed failed"
    error = result.failure()
    reader = error.farthest
    assert isinstance(reader, StringReader), "the charter parser reads strings"
    expected = " or ".join(_describe(e) for e in error.expected)
    found = "end of source" if reader.finished else repr(reader.next_token())
    span = Span(reader.position, reader.position)
    raise CharterError(CHARTER_RULE, f"expected {expected} but found {found}", span, source)


def _describe(expected: str) -> str:
    """Turn parsita's ``r'...'`` / ``'...'`` expectations into plain words."""
    names = {
        r"r'[A-Za-z][A-Za-z0-9_]*'": "an identifier",
        r"r'(?:in|out|nil)\b'": "in, out or nil",
        r"r'///[^\n]*'": "a doc comment",
    }
    if expected in names:
        return names[expected]
    if expected.startswith("r'") and expected.endswith(r"\b'"):
        return repr(expected[2:-3])
    return expected
