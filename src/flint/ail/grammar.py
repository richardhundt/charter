"""The parser of a charter: Appendix B of the specification, written by hand.

Each production of Appendix B is one method of :class:`_Parser`, with the
production's name, and reads the text from left to right with no going
back.  The parser uses no library, so that it can be followed line by line
in another language.

* B.2, the characters between tokens: :meth:`_Parser.skip`.
* B.3, the tokens: ``name``, ``number``, ``string``, ``doc``, ``argument``,
  and the keywords (:meth:`_Parser.keyword`).
* B.4, the declarations, and B.5, the types: the methods from
  :meth:`_Parser.charter` on.

The parser produces the syntax tree of :mod:`flint.ail.ast`.  Where a node
has a place (a :class:`~flint.ail.errors.Span`), the place begins at the
first token of the construct, a doc comment included, and ends where the
next token begins.

Text that is not a charter is refused with :class:`CharterError`, which
names the rule of the charter (``CONF-8``) and the place where the parser
stopped.  Its sentence, "expected ... but found ...", is for a person and is
not part of an answer that is compared.
"""

from __future__ import annotations

import json

from flint.ail.ast import (
    Adornment,
    AliasDecl,
    AlignDecl,
    Annotation,
    AnnotationDecl,
    BindingDecl,
    DecimalType,
    EnumType,
    IncludeDecl,
    KindDecl,
    ListType,
    Literal,
    MessageDecl,
    MessageParam,
    Module,
    NamedType,
    OptionalType,
    ProtocolDecl,
    RefType,
    RoleDecl,
    RoleTypeDecl,
    StructType,
    TypeDecl,
    TypeExpr,
)
from flint.ail.errors import CHARTER_RULE, CharterError, Span

ANNOTATION_KEYWORD = "annotation"
"""The keyword of an annotation declaration, ``annotation retention;``.  The
one place the word is spelled: the compiler's messages and the printer read
it from here."""

KIND_KEYWORD = "kind"
"""The keyword of a kind declaration, ``kind Reviewer;``.  The one place the
word is spelled: the compiler's messages and the printer read it from
here."""

_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_DIGITS = "0123456789"
_HEX_DIGITS = "0123456789ABCDEFabcdef"
_WHITE_SPACE = " \t\r\n"
_SIMPLE_ESCAPES = '"\\/bfnrt'

_A_NAME = "an identifier"
_A_DOC = "a doc comment"


def _is_name_character(character: str) -> bool:
    """Whether *character* can be in a name after its first letter."""
    return character in _LETTERS or character in _DIGITS or character == "_"


def _doc_text(lines: list[str]) -> str:
    """The text of the doc comments *lines*: each without its ``///`` and the
    white space around it, joined by line feeds."""
    return "\n".join(line[3:].strip() for line in lines).strip()


class _Parser:
    """The text of a charter and the place the parser has reached in it."""

    text: str
    at: int
    """The place the parser has reached: the number of characters before it."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.at = 0

    # -- B.2: the characters between tokens -----------------------------------

    def skip(self) -> None:
        """Move past white space, line comments and block comments.  ``///``
        begins a doc comment, which is a token, so it is not passed.  A
        block comment that does not end is not passed either: the token
        that is expected next is then not found."""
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
        """The place where the next token begins."""
        self.skip()
        return self.at

    # -- refusing -----------------------------------------------------------------

    def refuse(self, expected: list[str]) -> CharterError:
        """The refusal at the place where the next token begins: what was
        expected there, and what is there."""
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
        return CharterError(CHARTER_RULE, f"expected {' or '.join(expected)} but found {found}", Span(at, at), self.text)

    # -- B.3: the tokens ------------------------------------------------------------

    def symbol(self, characters: str) -> bool:
        """Read the token *characters*, which is not a word, if it is next."""
        self.skip()
        if self.text.startswith(characters, self.at):
            self.at += len(characters)
            return True
        return False

    def need(self, characters: str) -> None:
        if not self.symbol(characters):
            raise self.refuse([repr(characters)])

    def keyword(self, word: str) -> bool:
        """Read the keyword *word* if it is next.  A keyword matches only if
        the character after it is not a letter, not a digit and not ``_``."""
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
        """Read a name if one is next: a letter, then letters, digits and
        ``_``."""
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
        """Read a number if one is next, and give its text: an optional
        ``-``, digits, and an optional point with digits after it."""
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
        """Read a string if one is next, and give its text with the quotes:
        a string of JSON (RFC 8259, section 7).  A control character, a
        line break among them, and an escape that JSON does not have are
        not in a string."""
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
        """Read the doc comments that are next, each to the end of its
        line."""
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
        """Read the argument of an annotation if ``(`` is next, and give the
        text between that ``(`` and the ``)`` that closes it.  Parentheses
        inside are in pairs.  Inside double quotes a parenthesis does not
        count, and a backslash takes the character after it."""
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

    # -- B.4: the declarations ---------------------------------------------------------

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
        """A string, a number, or a word.  ``true`` and ``false`` are the
        two truth values; any other word is the string of its letters.  No
        word is a number."""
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
        aligns: list[AlignDecl] = []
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
            elif self.keyword("align"):
                self.need("{")
                while not self.symbol("}"):
                    aligns.append(self.alignment())
            else:
                raise self.refuse(["'roles'", "'bindings'", "'messages'", "'include'", "'aliases'", "'align'", "'}'"])
        return ProtocolDecl(
            name=name, span=Span(start, self.place()), doc=_doc_text(doc), roles=tuple(roles), bindings=tuple(bindings),
            messages=tuple(messages), includes=tuple(includes), aliases=tuple(aliases), aligns=tuple(aligns),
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

    def alignment(self) -> AlignDecl:
        start = self.place()
        if self.name_is_next() is False:
            raise self.refuse([_A_NAME, "'}'"])
        left = self.dotted_name()
        self.need("==")
        right = self.dotted_name()
        self.need(";")
        return AlignDecl(left, right, Span(start, self.place()))

    def name_is_next(self) -> bool:
        at = self.place()
        return at < len(self.text) and self.text[at] in _LETTERS

    def dotted_name(self) -> str:
        parts = [self.need_name()]
        while self.symbol("."):
            parts.append(self.need_name())
        return ".".join(parts)

    # -- B.5: the types -------------------------------------------------------------------

    def type(self) -> TypeExpr:
        declared = self.type_atom()
        while True:
            if self.symbol("?"):
                declared = OptionalType(declared)
            elif self.symbol("[]"):
                declared = ListType(declared)
            else:
                return declared

    def type_atom(self) -> TypeExpr:
        at = self.place()
        # ``Ref`` is a reference only if ``<`` follows it, and ``Decimal`` is
        # a decimal with digits only if ``(`` follows it.  If not, each is a
        # name.
        if self.keyword("Ref"):
            if self.symbol("<"):
                of = self.dotted_name()
                self.need(">")
                return RefType(of)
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
            return StructType(tuple(fields))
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
        return NamedType(name)

    def decimal(self) -> DecimalType:
        """The digits of a ``Decimal``, each as its text: a number, a name
        or a string.  The compiler says which texts are digits."""
        arguments: list[str] = []
        if self.symbol(")"):
            return DecimalType(())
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
                return DecimalType(tuple(arguments))
            if not self.symbol(","):
                raise self.refuse(["','", "')'"])

    def enumeration(self, first: str) -> EnumType:
        values: list[str] = [json.loads(first)]
        while self.symbol("|"):
            text = self.string()
            if text is None:
                raise self.refuse(["a string"])
            values.append(json.loads(text))
        return EnumType(tuple(values))


def parse_charter(source: str) -> Module:
    """Parse charter *source* into a :class:`Module`, by Appendix B of the
    specification.

    Text that is not a charter raises :class:`CharterError`, which names the
    rule of the charter and the place where the parser stopped.
    """
    return _Parser(source).charter()
