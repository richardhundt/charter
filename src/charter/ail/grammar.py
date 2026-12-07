"""Hand-written recursive-descent parser for AIL charters (spec Appendix B).

Each grammar production in Appendix B maps to a correspondingly named method on
:class:`_Parser`, scanning left-to-right without backtracking or external
parsing dependencies so the implementation can be ported directly across
languages:

- Appendix B.2 (whitespace and comments): :meth:`_Parser.skip`.
- Appendix B.3 (lexical tokens): ``name``, ``number``, ``string``, ``docs``,
  ``argument``, and :meth:`_Parser.keyword`.
- Appendix B.4 (declarations) and B.5 (type expressions):
  :meth:`_Parser.charter` and its subordinate production methods.

Produces the AST defined in :mod:`charter.ail.ast`. Node spans begin at the
construct's first token (including leading ``///`` doc comments) and end at the
start of the following token.

Syntax errors raise :class:`CharterError` with rule ``CHA-1`` and a zero-width
span at the failure offset. Diagnostic prose ("expected ... but found ...") is
presentational and excluded from conformance comparisons.
"""

from __future__ import annotations

import json

from charter.ail.ast import (
    Adornment,
    AliasDecl,
    Annotation,
    AnnotationDecl,
    BindingDecl,
    DecimalExpr,
    EnumExpr,
    IncludeDecl,
    KindDecl,
    ListExpr,
    Literal,
    MessageDecl,
    MessageParam,
    Module,
    NameExpr,
    OptionalExpr,
    ProtocolDecl,
    RefExpr,
    RoleDecl,
    RoleTypeDecl,
    StructExpr,
    TypeDecl,
    TypeExpr,
)
from charter.ail.errors import SYNTAX_RULE, CharterError, Span

ANNOTATION_KEYWORD = "annotation"
"""Keyword introducing a pass-through annotation declaration (``annotation retention;``).

Single source of truth shared by the parser, compiler diagnostics, and printer.
"""

KIND_KEYWORD = "kind"
"""Keyword introducing a nominal kind declaration (``kind Reviewer;``).

Single source of truth shared by the parser, compiler diagnostics, and printer.
"""

_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_DIGITS = "0123456789"
_HEX_DIGITS = "0123456789ABCDEFabcdef"
_WHITE_SPACE = " \t\r\n"
_SIMPLE_ESCAPES = '"\\/bfnrt'

_A_NAME = "an identifier"
_A_DOC = "a doc comment"


def _is_name_character(character: str) -> bool:
    """Return ``True`` if ``character`` is valid in an identifier body (ASCII letter, digit, or ``_``)."""
    return character in _LETTERS or character in _DIGITS or character == "_"


def _doc_text(lines: list[str]) -> str:
    """Strip leading ``///`` prefixes and surrounding whitespace from doc-comment lines and join with ``\\n``."""
    return "\n".join(line[3:].strip() for line in lines).strip()


class _Parser:
    """Recursive-descent cursor over a single charter source string."""

    text: str
    at: int
    """Current 0-based character offset in ``text``."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.at = 0

    # -- B.2: trivia (whitespace and comments) --------------------------------

    def skip(self) -> None:
        """Advance past whitespace, ``//`` line comments, and ``/* ... */`` block comments.

        Stops at ``///`` doc comments (which are significant tokens) and at
        unterminated block comments (causing the next expected token check to
        fail cleanly).
        """
        text = self.text
        while self.at < len(text):
            character = text[self.at]
            if character in _WHITE_SPACE:
                self.at += 1
            elif text.startswith("//", self.at) and not text.startswith("///", self.at):
                end = text.find("\n", self.at)
                self.at = len(text) if end == -1 else end
            elif text.startswith("/*", self.at):
                end = text.find("*/", self.at + 2)
                if end == -1:
                    return
                self.at = end + 2
            else:
                return

    def place(self) -> int:
        """Skip trivia and return the starting offset of the next token."""
        self.skip()
        return self.at

    # -- Error construction ----------------------------------------------------

    def refuse(self, expected: list[str]) -> CharterError:
        """Build a ``CHA-1`` syntax error at the next token position listing ``expected``."""
        at = self.place()
        if at >= len(self.text):
            found = "end of source"
        elif _is_name_character(self.text[at]):
            end = at
            while end < len(self.text) and _is_name_character(self.text[end]):
                end += 1
            found = repr(self.text[at:end])
        else:
            found = repr(self.text[at])
        return CharterError(SYNTAX_RULE, f"expected {' or '.join(expected)} but found {found}", Span(at, at), self.text)

    # -- B.3: lexical tokens ---------------------------------------------------

    def symbol(self, characters: str) -> bool:
        """Consume punctuation token ``characters`` if present next, returning whether it matched."""
        self.skip()
        if self.text.startswith(characters, self.at):
            self.at += len(characters)
            return True
        return False

    def need(self, characters: str) -> None:
        if not self.symbol(characters):
            raise self.refuse([repr(characters)])

    def keyword(self, word: str) -> bool:
        """Consume keyword ``word`` if present next and not followed by an identifier character."""
        self.skip()
        end = self.at + len(word)
        if not self.text.startswith(word, self.at):
            return False
        if end < len(self.text) and _is_name_character(self.text[end]):
            return False
        self.at = end
        return True

    def need_keyword(self, word: str) -> None:
        if not self.keyword(word):
            raise self.refuse([repr(word)])

    def name(self) -> str | None:
        """Consume an ASCII identifier (``[A-Za-z][A-Za-z0-9_]*``) if present next."""
        self.skip()
        start = self.at
        if start >= len(self.text) or self.text[start] not in _LETTERS:
            return None
        end = start + 1
        while end < len(self.text) and _is_name_character(self.text[end]):
            end += 1
        self.at = end
        return self.text[start:end]

    def need_name(self) -> str:
        found = self.name()
        if found is None:
            raise self.refuse([_A_NAME])
        return found

    def number(self) -> str | None:
        """Consume a signed decimal number literal (``-?[0-9]+(\\.[0-9]+)?``) and return its raw text."""
        self.skip()
        text = self.text
        end = self.at
        if end < len(text) and text[end] == "-":
            end += 1
        if end >= len(text) or text[end] not in _DIGITS:
            return None
        while end < len(text) and text[end] in _DIGITS:
            end += 1
        if end + 1 < len(text) and text[end] == "." and text[end + 1] in _DIGITS:
            end += 1
            while end < len(text) and text[end] in _DIGITS:
                end += 1
        start = self.at
        self.at = end
        return text[start:end]

    def string(self) -> str | None:
        """Consume a JSON string literal (RFC 8259, section 7) and return its raw quoted text.

        Rejects unescaped control characters (U+0000..U+001F, including
        newlines) and invalid escape sequences.
        """
        self.skip()
        text = self.text
        start = self.at
        if start >= len(text) or text[start] != '"':
            return None
        end = start + 1
        while end < len(text):
            character = text[end]
            if character == '"':
                self.at = end + 1
                return text[start : end + 1]
            if character == "\\":
                if end + 1 >= len(text):
                    return None
                escape = text[end + 1]
                if escape in _SIMPLE_ESCAPES:
                    end += 2
                elif escape == "u":
                    digits = text[end + 2 : end + 6]
                    if len(digits) != 4:
                        return None
                    for digit in digits:
                        if digit not in _HEX_DIGITS:
                            return None
                    end += 6
                else:
                    return None
            elif ord(character) < 0x20:
                return None
            else:
                end += 1
        return None

    def docs(self) -> list[str]:
        """Consume consecutive ``///`` doc-comment lines through each line's end."""
        lines: list[str] = []
        while True:
            self.skip()
            if not self.text.startswith("///", self.at):
                return lines
            end = self.text.find("\n", self.at)
            if end == -1:
                end = len(self.text)
            lines.append(self.text[self.at : end])
            self.at = end

    def argument(self) -> str | None:
        """Consume a balanced parenthesized annotation argument ``(...)`` and return its inner text.

        Tracks nested parentheses outside double-quoted strings and respects
        backslash escapes inside strings. Raises a ``CHA-1`` error if no
        matching ``)`` is found.
        """
        self.skip()
        text = self.text
        start = self.at
        if start >= len(text) or text[start] != "(":
            return None
        depth = 0
        end = start
        while end < len(text):
            character = text[end]
            if character == '"':
                end += 1
                while end < len(text) and text[end] != '"':
                    if text[end] == "\\":
                        end += 2
                    else:
                        end += 1
            elif character == "(":
                depth += 1
            elif character == ")":
                depth -= 1
                if depth == 0:
                    self.at = end + 1
                    return text[start + 1 : end]
            end += 1
        raise self.refuse(["matching ')'"])

    # -- B.4: declarations -----------------------------------------------------

    def charter(self) -> Module:
        types: list[TypeDecl] = []
        kinds: list[KindDecl] = []
        annotations: list[AnnotationDecl] = []
        role_types: list[RoleTypeDecl] = []
        protocols: list[ProtocolDecl] = []
        while self.place() < len(self.text):
            start = self.at
            doc = self.docs()
            if self.keyword("type"):
                types.append(self.type_decl(start))
            elif self.keyword(KIND_KEYWORD):
                kinds.append(self.kind_decl(start))
            elif self.keyword(ANNOTATION_KEYWORD):
                annotations.append(self.annotation_decl(start))
            elif self.keyword("roleType"):
                role_types.append(self.role_type_decl(start))
            elif self.keyword("protocol"):
                protocols.append(self.protocol(start, doc))
            else:
                raise self.refuse([
                    _A_DOC, "'type'", repr(KIND_KEYWORD), repr(ANNOTATION_KEYWORD), "'roleType'", "'protocol'",
                ])
        return Module(
            types=tuple(types), role_types=tuple(role_types), protocols=tuple(protocols), kinds=tuple(kinds),
            annotations=tuple(annotations), source=self.text,
        )

    def type_decl(self, start: int) -> TypeDecl:
        name = self.need_name()
        self.need("=")
        declared = self.type()
        self.need(";")
        return TypeDecl(name, declared, Span(start, self.place()))

    def kind_decl(self, start: int) -> KindDecl:
        name = self.need_name()
        self.need(";")
        return KindDecl(name, Span(start, self.place()))

    def annotation_decl(self, start: int) -> AnnotationDecl:
        name = self.need_name()
        self.need(";")
        return AnnotationDecl(name, Span(start, self.place()))

    def role_type_decl(self, start: int) -> RoleTypeDecl:
        name = self.need_name()
        base: str | None = None
        if self.keyword("extends"):
            base = self.need_name()
        entries: list[tuple[str, Literal]] = []
        if self.symbol("{"):
            while not self.symbol("}"):
                entries.append(self.entry())
        return RoleTypeDecl(name, base, tuple(entries), Span(start, self.place()))

    def entry(self) -> tuple[str, Literal]:
        found = self.name()
        if found is None:
            raise self.refuse([_A_NAME, "'}'"])
        self.need(":")
        value = self.literal()
        self.need(";")
        return (found, value)

    def literal(self) -> Literal:
        """Parse a role-type entry literal: string, int/float number, boolean
        (``true``/``false``), or bare identifier string."""
        text = self.string()
        if text is not None:
            value: str = json.loads(text)
            return value
        text = self.number()
        if text is not None:
            if "." in text:
                return float(text)
            return int(text)
        word = self.name()
        if word is None:
            raise self.refuse(["a string", "a number", "a word"])
        if word == "true":
            return True
        if word == "false":
            return False
        return word

    def protocol(self, start: int, doc: list[str]) -> ProtocolDecl:
        name = self.need_name()
        self.need("{")
        roles: list[RoleDecl] = []
        bindings: list[BindingDecl] = []
        messages: list[MessageDecl] = []
        includes: list[IncludeDecl] = []
        aliases: list[AliasDecl] = []
        while not self.symbol("}"):
            item = self.place()
            if self.keyword("roles"):
                self.need("{")
                while not self.symbol("}"):
                    roles.append(self.role())
            elif self.keyword("bindings"):
                self.need("{")
                while not self.symbol("}"):
                    bindings.append(self.binding())
            elif self.keyword("messages"):
                self.need("{")
                while not self.symbol("}"):
                    messages.append(self.message())
            elif self.keyword("include"):
                includes.append(self.include(item))
            elif self.keyword("aliases"):
                self.need("{")
                while not self.symbol("}"):
                    aliases.append(self.alias())
            else:
                raise self.refuse(["'roles'", "'bindings'", "'messages'", "'include'", "'aliases'", "'}'"])
        return ProtocolDecl(
            name=name, span=Span(start, self.place()), doc=_doc_text(doc), roles=tuple(roles), bindings=tuple(bindings),
            messages=tuple(messages), includes=tuple(includes), aliases=tuple(aliases),
        )

    def role(self) -> RoleDecl:
        start = self.place()
        name = self.name()
        if name is None:
            raise self.refuse([_A_NAME, "'}'"])
        self.need(":")
        role_type = self.need_name()
        self.need(";")
        return RoleDecl(name, role_type, Span(start, self.place()))

    def binding(self) -> BindingDecl:
        start = self.place()
        name = self.name()
        if name is None:
            raise self.refuse([_A_NAME, "'}'"])
        self.need(":")
        declared = self.type()
        annotations: list[Annotation] = []
        while self.symbol("@"):
            annotations.append(Annotation(self.need_name(), self.argument()))
        if not self.symbol(";"):
            raise self.refuse(["'?'", "'[]'", "'@'", "';'"])
        return BindingDecl(name, declared, tuple(annotations), Span(start, self.place()))

    def message(self) -> MessageDecl:
        start = self.place()
        doc = self.docs()
        sender = self.name()
        if sender is None:
            raise self.refuse([_A_DOC, _A_NAME, "'}'"])
        self.need("->")
        receiver = self.need_name()
        self.need(".")
        name = self.need_name()
        self.need("{")
        parameters: list[MessageParam] = []
        while not self.symbol("}"):
            parameters.append(self.parameter())
        return MessageDecl(sender, receiver, name, tuple(parameters), _doc_text(doc), Span(start, self.place()))

    def parameter(self) -> MessageParam:
        start = self.place()
        if self.keyword("in"):
            adornment = Adornment.IN
        elif self.keyword("out"):
            adornment = Adornment.OUT
        elif self.keyword("nil"):
            adornment = Adornment.NIL
        else:
            raise self.refuse(["in, out or nil", "'}'"])
        name = self.need_name()
        self.need(";")
        return MessageParam(adornment, name, Span(start, self.place()))

    def include(self, start: int) -> IncludeDecl:
        protocol = self.need_name()
        self.need_keyword("as")
        alias = self.need_name()
        self.need(";")
        return IncludeDecl(protocol, alias, Span(start, self.place()))

    def alias(self) -> AliasDecl:
        start = self.place()
        name = self.name()
        if name is None:
            raise self.refuse([_A_NAME, "'}'"])
        self.need(":")
        members = [self.dotted_name()]
        while self.symbol("|"):
            members.append(self.dotted_name())
        self.need(";")
        return AliasDecl(name, tuple(members), Span(start, self.place()))

    def dotted_name(self) -> str:
        parts = [self.need_name()]
        while self.symbol("."):
            parts.append(self.need_name())
        return ".".join(parts)

    # -- B.5: type expressions -------------------------------------------------

    def type(self) -> TypeExpr:
        declared = self.type_atom()
        while True:
            if self.symbol("?"):
                declared = OptionalExpr(declared)
            elif self.symbol("[]"):
                declared = ListExpr(declared)
            else:
                return declared

    def type_atom(self) -> TypeExpr:
        at = self.place()
        # Disambiguate ``Ref<K>`` and ``Decimal(p, s)`` by lookahead; otherwise
        # backtrack and parse as a plain type name.
        if self.keyword("Ref"):
            if self.symbol("<"):
                of = self.dotted_name()
                self.need(">")
                return RefExpr(of)
            self.at = at
        if self.keyword("Decimal"):
            if self.symbol("("):
                return self.decimal()
            self.at = at
        if self.symbol("{"):
            fields: list[tuple[str, TypeExpr]] = []
            while not self.symbol("}"):
                field = self.name()
                if field is None:
                    raise self.refuse([_A_NAME, "'}'"])
                self.need(":")
                field_type = self.type()
                self.need(";")
                fields.append((field, field_type))
            return StructExpr(tuple(fields))
        text = self.string()
        if text is not None:
            return self.enumeration(text)
        if self.symbol("("):
            inner = self.type()
            self.need(")")
            return inner
        name = self.name()
        if name is None:
            raise self.refuse(["'Ref'", "'Decimal'", "'{'", "a string", "'('", _A_NAME])
        return NameExpr(name)

    def decimal(self) -> DecimalExpr:
        """Parse raw arguments of ``Decimal(...)`` as numbers, names, or strings
        for downstream semantic validation by the compiler."""
        arguments: list[str] = []
        if self.symbol(")"):
            return DecimalExpr(())
        while True:
            argument = self.number()
            if argument is None:
                argument = self.name()
            if argument is None:
                argument = self.string()
            if argument is None:
                raise self.refuse(["a number", _A_NAME, "a string"])
            arguments.append(argument)
            if self.symbol(")"):
                return DecimalExpr(tuple(arguments))
            if not self.symbol(","):
                raise self.refuse(["','", "')'"])

    def enumeration(self, first: str) -> EnumExpr:
        values: list[str] = [json.loads(first)]
        while self.symbol("|"):
            text = self.string()
            if text is None:
                raise self.refuse(["a string"])
            values.append(json.loads(text))
        return EnumExpr(tuple(values))


def parse_charter(source: str) -> Module:
    """Parse AIL charter ``source`` into a :class:`Module` AST per Appendix B.

    Args:
        source: Charter source text.

    Returns:
        Parsed :class:`Module` AST with ``source`` attached.

    Raises:
        CharterError: With rule ``CHA-1`` and a source span on syntax error.
    """
    return _Parser(source).charter()
