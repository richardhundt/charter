"""A string literal in a charter is a JSON string.

Fixed on 2026-11-25 (``docs/founding.md``).  The borrowed grammar read a
string through Python's ``unicode_escape``, which took the UTF-8 bytes of a
letter outside ASCII for Latin-1: ``"Größe"`` was read as ``GrÃ¶Ã\\x9fe``,
in an enumeration's values (so in the schema and the hash) and in a role
type's body.  The platform's specification leaves literal syntax to the
implementation; a standard cannot, since two compilers must read the same
value.  Here a string literal is a JSON string (RFC 8259): every character
as written, JSON's escapes and no other, no line break inside the quotes.
The printer writes one.
"""

from __future__ import annotations

import pytest

from flint.ail import CharterError, compile_charter, compile_documents, to_charter
from flint.model.identity import canonical_form, content_hash
from flint.model.models import Protocol
from flint.ail.printer import describe_type
from flint.model.schema import json_schema


def _charter(size: str, desk: str = '"north"') -> str:
    return f"""roleType Human {{ desk: {desk}; }}
protocol P {{
  roles {{ a: Human; b: Agent; }}
  bindings {{ id: String @key; size: {size}; }}
  messages {{ a -> b.M {{ out id; out size; }} }}
}}"""


def _compile(size: str, desk: str = '"north"') -> Protocol:
    return compile_charter(_charter(size, desk))["P"]


def _values(protocol: Protocol) -> list[str]:
    return protocol.param_defs["size"].datatype.values


@pytest.mark.parametrize("value", ["Größe", "返品 ✓", "naïve café", "😀", "Ω", "a b"])
def test_a_character_is_read_as_it_is_written(value: str) -> None:
    protocol = _compile(f'"{value}" | "klein"', desk=f'"{value}"')
    assert _values(protocol) == [value, "klein"]
    head = compile_documents(_charter(f'"{value}" | "klein"', desk=f'"{value}"'))["P"]["head"]
    assert head["roleTypes"] == {"Human": {"desk": value}}
    # and it reaches the schema and the canonical form as that value
    assert json_schema(protocol.param_defs["size"].datatype)["enum"] == [value, "klein"]
    size = next(p for p in canonical_form(protocol)["parameters"] if p["name"] == "size")
    assert size["type"] == {"type": "enum", "values": [value, "klein"]}


@pytest.mark.parametrize(("written", "value"), [
    (r'"a\"b"', 'a"b'), (r'"a\\b"', "a\\b"), (r'"a\/b"', "a/b"), (r'"a\nb"', "a\nb"), (r'"a\tb"', "a\tb"),
    (r'"\b\f\r"', "\b\f\r"), (r'"Größe"', "Größe"), (r'"😀"', "😀"), ('""', ""),
])
def test_an_escape_is_read_as_json_reads_it(written: str, value: str) -> None:
    assert _values(_compile(f'{written} | "klein"')) == [value, "klein"]


def test_the_escaped_and_the_plain_spelling_are_one_protocol() -> None:
    plain = _compile('"Größe" | "klein"')
    escaped = _compile(r'"Größe" | "klein"')
    assert plain == escaped and content_hash(plain) == content_hash(escaped)
    assert content_hash(plain) != content_hash(_compile('"Grosse" | "klein"'))


@pytest.mark.parametrize("written", [
    r'"\x41"', r'"\'"', r'"\0"', r'"\101"', r'"\N{BULLET}"', r'"\u12"', r'"\a"', '"two\nlines"', '"a\tb"',
], ids=["hex", "a single quote", "nul", "octal", "a named character", "a short unicode escape", "bell",
        "a line break inside the quotes", "a tab inside the quotes"])
def test_what_is_not_a_json_string_is_refused(written: str) -> None:
    with pytest.raises(CharterError) as refused:
        compile_charter(_charter(f'{written} | "klein"'))
    assert refused.value.rules == ["CONF-8"]


def test_the_printer_writes_the_value_and_it_compiles_back() -> None:
    protocol = _compile('"Größe" | "a\\"b" | "line\\nbreak"', desk='"返品 ✓"')
    document = compile_documents(_charter('"Größe" | "a\\"b" | "line\\nbreak"', desk='"返品 ✓"'))["P"]
    printed = to_charter(protocol, document["head"])
    assert printed.splitlines()[0] == 'roleType Human { desk: "返品 ✓"; }'
    assert '    size: "Größe" | "a\\"b" | "line\\nbreak";' in printed.splitlines()
    assert compile_charter(printed)["P"] == protocol
    assert compile_documents(printed)["P"] == document
    assert describe_type(protocol.param_defs["size"].datatype) == '"Größe" | "a\\"b" | "line\\nbreak"'
