"""One place checks the rules of a protocol: the model.

The compiler does not check a rule of the specification's section 5 a second
time (Richard, 2026-11-28).  The model refuses, and its refusal says which
role, role type, parameter or message it is about (``RuleBroken.subject``).
The compiler finds the line of that declaration in the charter, so an author
still gets the line of the fault.

The compiler names a rule of section 5 itself only where it must, to read
the charter at all: a role, a binding or a role type declared twice (its
tables are by name), and a role type that is unknown or extends itself (it
follows the chain).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from flint.ail import CharterError, Charters, Compiler, parse_charter
from flint.model.models import (
    Adornment,
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    RoleDefinition,
    RoleTypeDefinition,
    RuleBroken,
    Subject,
    SubjectKind,
)
from flint.model.protocol import Protocol

ROOT = Path(__file__).parents[2]

BASE = """protocol P {
  roles {
    a: Agent;
    b: Agent;
  }
  bindings {
    id: String @key;
    p: String;
  }
  messages {
    a -> b.Open { out id; out p; }
  }
}"""

OPEN = "a -> b.Open { out id; out p; }"

# What is broken, the rule, the text to change and what to change it to, and
# how the line of the refusal starts.
CASES = [
    ("a message declared twice", "PRO-3", OPEN, OPEN + "\n    a -> b.Open { in id; }", "a -> b.Open { in id; }"),
    ("a parameter twice in a message, one adornment", "MSG-2", "out id; out p;", "out id; out p; out p;", "a -> b.Open"),
    ("a parameter twice in a message, two adornments", "MSG-3", "out id; out p;", "out id; out p; in p;", "a -> b.Open"),
    ("a personal key", "PAR-5", "id: String @key;", "id: String @key @personal;", "id: String @key @personal;"),
    ("a private key", "PAR-2", "id: String @key;", "id: String @key @private;", "id: String @key @private;"),
    ("a nilable key", "PAR-3", "id: String @key;", "id: String @key @nilable;", "id: String @key @nilable;"),
    ("a nilable private parameter", "PAR-6", "p: String;", "p: String @nilable @private;", "p: String @nilable @private;"),
    ("a key of an optional type", "PAR-4", "id: String @key;", "id: String? @key;", "id: String? @key;"),
    ("an unknown sender", "MSG-1", "a -> b.Open", "c -> b.Open", "c -> b.Open"),
    ("an unknown receiver", "MSG-1", "a -> b.Open", "a -> c.Open", "a -> c.Open"),
    ("a sender that is the receiver", "MSG-1", "a -> b.Open", "a -> a.Open", "a -> a.Open"),
    ("an unknown binding in a message", "MSG-2", "out id; out p;", "out id; out p; out q;", "a -> b.Open"),
    ("a key adorned nil", "MSG-5", OPEN, OPEN + "\n    b -> a.Close { nil id; in p; }", "b -> a.Close"),
    ("an external parameter that a message produces", "MSG-6", "id: String @key;", "id: String @key @external;", "a -> b.Open"),
    ("a role mark that names no role", "PAR-8", "p: String;", "p: String @role(Nobody);", "p: String @role(Nobody);"),
    ("a parameter that no message produces", "MSG-7", "p: String;", "p: String;\n    q: String;", "q: String;"),
    ("no key", "PAR-1", "id: String @key;", "id: String;", "protocol P {"),
    ("a message without a key", "MSG-4", OPEN, "a -> b.Open { out id; }\n    b -> a.Tell { out p; }", "b -> a.Tell"),
    ("an external parameter and no external key", "PAR-7", "p: String;", "p: String;\n    e: String @external;", "e: String @external;"),
]


def _refusal(text: str) -> CharterError:
    with pytest.raises(CharterError) as refused:
        Charters().compile(text)
    return refused.value


@pytest.mark.parametrize(("what", "rule", "old", "new", "line_starts"), CASES, ids=[case[0] for case in CASES])
def test_the_compiler_gives_the_models_rule_at_the_line_of_the_declaration(
    what: str, rule: str, old: str, new: str, line_starts: str,
) -> None:
    assert BASE.count(old) == 1
    text = BASE.replace(old, new)
    refused = _refusal(text)
    assert refused.rules == [rule], what
    assert refused.span is not None
    line = refused.span.line_col(text)[0]
    assert text.splitlines()[line - 1].strip().startswith(line_starts), (what, line)


def test_the_base_charter_compiles() -> None:
    assert [m.name for m in Charters().compile(BASE)["P"].messages] == ["Open"]


def test_the_compiler_names_only_the_rules_that_it_needs_to_read_a_charter() -> None:
    """The source of the compiler writes the identifier of no other rule of
    section 5: each of those is the model's to check."""
    source = (ROOT / "src" / "flint" / "ail" / "compiler.py").read_text(encoding="utf-8")
    assert set(re.findall(r'"([A-Z]{3}-[0-9]+)"', source)) == {"PRO-3", "ROL-1", "ROL-2", "ROL-3"}


def _subject(refused: pytest.ExceptionInfo[RuleBroken]) -> tuple[SubjectKind, str] | None:
    subject = refused.value.subject
    return None if subject is None else (subject.kind, subject.name)


def _protocol(**changes: object) -> Protocol:
    parts: dict[str, object] = {
        "name": "P",
        "roles": [RoleDefinition("a"), RoleDefinition("b")],
        "parameters": [ParameterDefinition("id", key=True), ParameterDefinition("p")],
        "messages": [MessageDefinition("Open", "a", "b", [MessageParameter("id", Adornment.OUT), MessageParameter("p", Adornment.OUT)])],
    }
    parts.update(changes)
    return Protocol(**parts)      # type: ignore[arg-type]


def test_a_refusal_of_one_parameter_names_it() -> None:
    with pytest.raises(RuleBroken) as refused:
        ParameterDefinition("id", key=True, private=True)
    assert refused.value.rules == ["PAR-2"] and _subject(refused) == (SubjectKind.PARAMETER, "id")


def test_a_refusal_of_one_message_names_it() -> None:
    with pytest.raises(RuleBroken) as refused:
        MessageDefinition("Open", "a", "a", [MessageParameter("id", Adornment.OUT)])
    assert refused.value.rules == ["MSG-1"] and _subject(refused) == (SubjectKind.MESSAGE, "Open")


def test_a_refusal_of_a_whole_protocol_names_the_declaration_that_breaks_the_rule() -> None:
    with pytest.raises(RuleBroken) as refused:
        _protocol(parameters=[ParameterDefinition("id", key=True), ParameterDefinition("p"), ParameterDefinition("q")])
    assert refused.value.rules == ["MSG-7"] and _subject(refused) == (SubjectKind.PARAMETER, "q")

    with pytest.raises(RuleBroken) as refused:
        _protocol(roles=[RoleDefinition("a"), RoleDefinition("b"), RoleDefinition("a")])
    assert refused.value.rules == ["PRO-3"] and _subject(refused) == (SubjectKind.ROLE, "a")

    with pytest.raises(RuleBroken) as refused:
        _protocol(roles=[RoleDefinition("a", type="Ghost"), RoleDefinition("b")])
    assert refused.value.rules == ["ROL-1"] and _subject(refused) == (SubjectKind.ROLE, "a")

    with pytest.raises(RuleBroken) as refused:
        _protocol(role_types=[RoleTypeDefinition("T", extends="T")])
    assert refused.value.rules == ["ROL-3"] and _subject(refused) == (SubjectKind.ROLE_TYPE, "T")

    with pytest.raises(RuleBroken) as refused:
        _protocol(messages=[MessageDefinition("Open", "a", "b", [MessageParameter("p", Adornment.OUT)])])
    assert refused.value.rules == ["MSG-4"] and _subject(refused) == (SubjectKind.MESSAGE, "Open")


def test_a_refusal_about_the_protocol_as_a_whole_names_nothing() -> None:
    with pytest.raises(RuleBroken) as refused:
        _protocol(parameters=[ParameterDefinition("id"), ParameterDefinition("p")])
    assert refused.value.rules == ["PAR-1"] and refused.value.subject is None

    with pytest.raises(RuleBroken) as refused:
        Protocol.from_body({"form": "flint.protocol/1"})
    assert refused.value.subject is None


def test_a_subject_is_a_kind_and_a_name() -> None:
    subject = Subject(SubjectKind.MESSAGE, "Open")
    assert (subject.kind, subject.name) == (SubjectKind.MESSAGE, "Open")
    assert [kind.value for kind in SubjectKind] == ["role", "role type", "parameter", "message"]


OTHER = """protocol Other {
  roles { x: Agent; y: Agent; }
  bindings { id: String @key @external; p: String; }
  messages { x -> y.Tell { in id; out p; } }
}
"""


def _refusal_of_one(text: str, name: str) -> CharterError:
    """The refusal of the protocol *name* of the charter *text*, compiled
    alone."""
    with pytest.raises(CharterError) as refused:
        Compiler([]).compile_one(parse_charter(text), name, text)
    return refused.value


def test_an_included_protocol_is_held_to_every_rule_of_the_model() -> None:
    """The model checks each protocol that the compiler flattens, an
    included one too.  ``Frag`` never produces ``p``; ``Other`` does, and
    the whole would be a protocol.  ``Frag`` is not one, so the whole is
    refused."""
    text = """protocol Frag {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; p: String; }
  messages { a -> b.Open { out id; } }
}
""" + OTHER + """protocol Whole {
  include Frag as f;
  include Other as o;
  aliases { a: f.a | o.x; b: f.b | o.y; id: f.id | o.id; p: f.p | o.p; }
}"""
    assert _refusal_of_one(text, "Whole").rules == ["MSG-7"]


def test_an_included_protocol_without_a_message_is_refused() -> None:
    """Before 2026-11-28 the compiler held an included protocol to its own
    copies of the rules and not to the rest: a protocol with no message
    (PRO-2) could be included.  Now an included protocol is held to every
    rule."""
    text = """protocol Decl {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; }
}
""" + OTHER + """protocol Whole {
  include Decl as d;
  include Other as o;
  aliases { a: d.a | o.x; b: d.b | o.y; id: d.id | o.id; }
}"""
    assert _refusal_of_one(text, "Whole").rules == ["PRO-2"]


# -- the line of a part that an included protocol declares ---------------------------------------------

LIB = """// A library charter.
// Its protocol is a protocol on its own.

protocol Lib {
  roles { a: Agent; b: Agent; }
  bindings {
    id: String @key @external;
    e: String @external;
    p: String;
  }
  messages {
    a -> b.Use { in id; in e; out p; }
  }
}
"""

MAKER = """protocol Maker {
  roles { x: Agent; y: Agent; }
  bindings { id: String @key; }
  messages { x -> y.Make { out id; } }
}
"""

# ``id`` is made by ``Maker`` in the whole, so the whole has no external
# key, and ``l.e`` is external: PAR-7, about a parameter that ``Lib`` declares.
NO_EXTERNAL_KEY_IN_THE_WHOLE = """protocol Whole {
  include Maker as m;
  include Lib as l;
  aliases { a: l.a | m.x; b: l.b | m.y; id: l.id | m.id; }
}"""

# The two roles of ``Lib`` are one role in the whole, so ``l.Use`` is sent by
# its own receiver: MSG-1, about a message that ``Lib`` declares.
ONE_ROLE_SENDS_TO_ITSELF = """protocol Whole {
  include Lib as l;
  roles { other: Agent; }
  aliases { one: l.a | l.b; }
}"""


def _line_of(refused: CharterError) -> str:
    """The line of the text that the refusal says its place is in."""
    assert refused.span is not None and refused.source is not None
    return refused.source.splitlines()[refused.span.line_col(refused.source)[0] - 1].strip()


@pytest.mark.parametrize(("whole", "rule", "declared_at"), [
    (NO_EXTERNAL_KEY_IN_THE_WHOLE, "PAR-7", "e: String @external;"),
    (ONE_ROLE_SENDS_TO_ITSELF, "MSG-1", "a -> b.Use { in id; in e; out p; }"),
], ids=["a parameter", "a message"])
def test_a_part_of_an_included_protocol_is_placed_in_the_text_that_is_compiled(whole: str, rule: str, declared_at: str) -> None:
    """A refusal about a part that an included protocol declares.  When the
    included protocol is in the text that is compiled, the place is the
    declaration.  When it is in a library, the declaration is in another
    text, and the place is the ``include`` that brings it in.  Before
    2026-11-28 the place of the library's declaration was read against the
    text that was compiled, which gave a line that had nothing to do with
    it."""
    same_text = LIB + MAKER + whole
    with pytest.raises(CharterError) as refused:
        Compiler([]).compile_one(parse_charter(same_text), "Whole", same_text)
    assert refused.value.rules == [rule]
    assert refused.value.source == same_text and _line_of(refused.value) == declared_at

    charter = MAKER + whole
    with pytest.raises(CharterError) as refused:
        Compiler([parse_charter(LIB)]).compile_one(parse_charter(charter), "Whole", charter)
    assert refused.value.rules == [rule]
    assert refused.value.source == charter and _line_of(refused.value) == "include Lib as l;"
