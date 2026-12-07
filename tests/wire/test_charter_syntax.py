"""The syntax of a charter: Appendix B of the specification, held by
vectors.

Each vector is one text.  A text that the grammar matches is a whole
charter here, so that a compiler accepts it.  A text that the grammar does
not match has one fault of syntax, and a compiler refuses it and names
``CHA-1``.

The vectors have the form of ``vectors/charter_refusals.json``: the text
under ``charter``, the ``answer``, and for a refusal every rule that is
broken under ``breaks``.

``vectors/charter_syntax.json`` holds the vectors for an implementation in
another language.  Write it with
``python tests/wire/test_charter_syntax.py --write``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from charter.ail import CharterError, Charters, parse_charter

VECTORS_PATH = Path(__file__).parent / "vectors" / "charter_syntax.json"

SMALL = "protocol P { roles { a: Agent; b: Agent; } bindings { id: String @key; v: String; } messages { a -> b.M { out id; out v; } } }"


def _typed(written: str, declarations: str = "") -> str:
    """The small protocol with *written* as the type of ``v``."""
    assert SMALL.count("v: String;") == 1
    return declarations + SMALL.replace("v: String;", f"v: {written};")


def _changed(old: str, new: str) -> str:
    assert SMALL.count(old) == 1, old
    return SMALL.replace(old, new)


COMPOSED = """\
protocol Give {
  roles { giver: Agent; taker: Agent; }
  bindings { id: String @key; gift: String; }
  messages { giver -> taker.Hand { out id; out gift; } }
}
protocol Use {
  roles { holder: Agent; user: Agent; }
  bindings { id: String @key @external; gift: String @external; used: String; }
  messages { holder -> user.Pass { in id; in gift; } user -> holder.Done { in id; out used; } }
}
protocol Both {
  include Give as give;
  include Use as use;
  aliases {
    middle: give . taker | use.holder;
    id: give.id | use . id;
    gift: give.gift | use.gift;
  }
}
"""

# Texts that the grammar matches.  Each is a whole charter, so a compiler
# accepts it.  The name says which part of Appendix B the text is for.
ACCEPTED: list[tuple[str, str]] = [
    ("B.4: the empty text has no declaration", ""),
    # Until 2026-11-27 the parser accepted the empty text and refused these two.
    ("B.2: white space and no declaration", " \t\r\n"),
    ("B.2: comments and no declaration", "// one\n/* two */\n"),
    ("B.4: a protocol on one line", SMALL),
    ("B.4: declarations and no protocol", 'type T = String;\nkind K;\nannotation n;\nroleType R\nroleType S extends R { a: 1; }\n'),
    ("B.2: white space and comments before, between and after the tokens",
     "\t// a line comment\r\n/* a block\n   comment */ protocol /* here */ P\n{\n  roles { a : Agent ; b: Agent; } // after a token\n"
     "  bindings { id: String @key; v: String; }\n  messages { a -> b . M { out id; out v; } }\n}\n/* the end */ // and this\n"),
    ("B.3: a name can be the same word as a keyword",
     "protocol protocol { roles { in: Agent; roles: Agent; } bindings { type: String @key; out: String; } "
     "messages { in -> roles.messages { out type; out out; } } }"),
    ("B.3: a doc comment before each declaration and before a message",
     "/// a type\ntype T = String;\n/// a kind\nkind K;\n/// an annotation\nannotation n;\n/// a role type\nroleType R\n"
     "/// a protocol\n/// in two lines\nprotocol P {\n  roles { a: R; b: Agent; }\n  bindings { id: T @key; v: Ref<K> @n; }\n"
     "  messages {\n    /// Send it.\n    a -> b.M { out id; out v; }\n  }\n}\n"),
    ("B.3: four slashes begin a doc comment", "//// not a line comment\n" + SMALL),
    ("B.4: a role type with a base and an entry of each literal",
     'roleType Base\nroleType R extends Base { whole: 3; negative: -2.5; text: "x (y)"; yes: true; word: north; }\n'
     + _changed("a: Agent;", "a: R;")),
    ("B.3: an annotation with no argument, with one, and with white space before each part",
     _typed('String @n @ n2 ({"p": ")", "q": ["(x)", 1]}) @role (a)', "annotation n;\nannotation n2;\n")),
    ("B.4: the items of a protocol in any order, and one sort twice",
     "protocol P { messages { a -> b.M { out id; out v; } } bindings { id: String @key; } roles { a: Agent; } "
     "bindings { v: String; } roles { b: Agent; } }"),
    ("B.4: include, aliases and dotted names with white space", COMPOSED),
    ("B.5: optional, list, and both", _typed("String[]?[]")),
    ("B.5: an enumeration, and one in parentheses as the item of a list", _typed('("a" | "b")[]')),
    ("B.5: an optional enumeration without parentheses", _typed('"a" | "b"?')),
    ("B.5: a struct in a struct, a reference with a dotted name", _typed("{ a: { b: Integer; }[]; c: Ref<K>?; }", "kind K;\n")),
    ("B.5: a decimal with digits, and white space inside a reference", _typed("{ d: Decimal ( 12 , 2 ); r: Ref < K >; }", "kind K;\n")),
    ("B.5: a declared type used by its name", _typed("T", "type T = String?;\n")),
    ("B.3: a string with every escape of JSON", _typed('"a\\"b\\\\c\\/d\\b\\f\\n\\r\\t\\u00e9" | "é ✓"')),
]

# Texts that the grammar does not match: one fault of syntax each.
REFUSED: list[tuple[str, str]] = [
    ("B.3: a doc comment before a binding", _changed("id: String @key;", "/// d\n id: String @key;")),
    ("B.3: a doc comment before a role", _changed("a: Agent;", "/// d\n a: Agent;")),
    ("B.3: a doc comment before an item", _changed("roles {", "/// d\n roles {")),
    ("B.3: a doc comment after the last declaration", SMALL + "\n/// d\n"),
    ("B.3: white space inside []", _typed("String[ ]")),
    ("B.3: white space inside ->", _changed("a -> b.M", "a - > b.M")),
    ("B.2: a no-break space is not white space", _changed("roles {", "roles {")),
    ("B.2: a block comment that does not end", SMALL + " /* x"),
    ("B.2: a block comment inside a block comment", "/* a /* b */ c */ " + SMALL),
    ("B.3: a string with a line break", _typed('"a\nb"')),
    ("B.3: a string with an escape that JSON does not have", _typed('"a\\qb"')),
    ("B.3: a string that does not end", _typed('"a')),
    ("B.3: a number with no digit before the point", "roleType R { a: .5; }\n" + SMALL),
    ("B.3: a number with an exponent", "roleType R { a: 1e3; }\n" + SMALL),
    ("B.3: a name that begins with a digit", _changed("a: Agent;", "9a: Agent;")),
    ("B.3: a name that begins with _", _changed("a: Agent;", "_a: Agent;")),
    ("B.3: a keyword followed by a letter", "protocols P { }"),
    ("B.3: an adornment followed by letters", _changed("out id;", "output id;")),
    ("B.3: an argument whose parentheses are not in pairs", _typed("String @n((a)", "annotation n;\n")),
    ("B.4: a role type declaration with a semicolon", "roleType R;\n" + SMALL),
    ("B.4: a parameter with no semicolon", _changed("out id;", "out id")),
    ("B.4: text after the last declaration", SMALL + " extra"),
    ("B.4: a message with no receiver", _changed("a -> b.M", "a -> M")),
    ("B.4: an item that is not one", _changed("messages {", "keys { K(id); } messages {")),
    # Until 2026-11-30 a protocol had the item ``align``, a second way to say what ``aliases`` says.
    ("B.4: an align item", COMPOSED.replace("  aliases {", "  align { give.giver == use.user; }\n  aliases {")),
    ("B.5: a reference with no name", _typed("Ref<>")),
    ("B.5: decimal digits with no comma", _typed("Decimal(12 2)")),
    ("B.5: a struct field with no semicolon", _typed("{ a: String }")),
    ("B.5: an enumeration that ends with a bar", _typed('"a" |')),
]


def build_vectors() -> dict[str, Any]:
    vectors: list[dict[str, Any]] = []
    for name, text in ACCEPTED:
        vectors.append({"name": name, "charter": text, "answer": "accepted"})
    for name, text in REFUSED:
        vectors.append({"name": name, "charter": text, "answer": "refused", "breaks": ["CHA-1"]})
    return {
        "description": (
            "Texts for Appendix B of the specification, the grammar of a charter. A text with the answer 'accepted' is a "
            "whole charter that the grammar matches. A text with the answer 'refused' has one fault of syntax; a compiler "
            "refuses it and names CHA-1."
        ),
        "vectors": vectors,
    }


def test_the_vectors_file_is_what_the_cases_build() -> None:
    assert json.loads(VECTORS_PATH.read_text(encoding="utf-8")) == build_vectors()


@pytest.mark.parametrize(("name", "text"), ACCEPTED, ids=[n for n, _ in ACCEPTED])
def test_a_text_that_the_grammar_matches_is_accepted(name: str, text: str) -> None:
    parse_charter(text)
    assert Charters().check(text) == {"charter": "accepted"}


@pytest.mark.parametrize(("name", "text"), REFUSED, ids=[n for n, _ in REFUSED])
def test_a_text_with_a_fault_of_syntax_is_refused_by_the_rule_of_the_charter(name: str, text: str) -> None:
    with pytest.raises(CharterError) as refused:
        parse_charter(text)
    assert refused.value.rules == ["CHA-1"]
    assert refused.value.span is not None
    assert Charters().check(text) == {"charter": "refused", "rules": ["CHA-1"]}


def test_the_empty_text_compiles_to_no_protocol() -> None:
    assert Charters().compile("") == {}
    assert Charters().compile("// only a comment\n") == {}


def test_the_language_package_loads_nothing_but_the_standard_library() -> None:
    """The parser is written by hand from Appendix B, so the package needs no
    library.  Asked of a new interpreter: after the language package is
    loaded, no module comes from outside the standard library and this
    project."""
    import subprocess

    root = Path(__file__).parents[2]
    script = (
        "import sys; import charter.ail; "
        "print(sorted(name for name, module in sys.modules.items() "
        "if 'site-packages' in (getattr(module, '__file__', None) or '')))"
    )
    done = subprocess.run(
        [sys.executable, "-B", "-c", script], capture_output=True, text=True, timeout=60,
        env={"PYTHONPATH": str(root / "src")},
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "[]"


def test_an_argument_is_the_text_between_its_parentheses() -> None:
    """B.3: a parenthesis inside a quoted part does not count, and the
    parentheses of the argument itself are not part of it."""
    [text] = [t for n, t in ACCEPTED if n.startswith("B.3: an annotation with no argument")]
    head = Charters().documents(text)["P"]["head"]
    assert head["annotations"] == {"v": {"n": None, "n2": {"p": ")", "q": ["(x)", 1]}}}


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_charter_syntax.py --write")
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {VECTORS_PATH}")
