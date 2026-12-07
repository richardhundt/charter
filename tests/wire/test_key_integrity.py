"""Key integrity is a rule of the model: ``MSG-8`` (the specification's section 5.5; LoST III-C).

Messages that share a non-key parameter share its key: each non-key has one
home, and each message that mentions it has the home among its keys.  The
model refuses a protocol that breaks this.  So the compiler refuses the
charter and the loader refuses the document (Richard, 2026-11-29: "Yes,
build it").

Before that day the rule had no check in the model.  The reference verifier
listed the violations in its report and gave no safe verdict, and the engine
refused to be made for such a protocol.  A loader accepted the document when
its verdict said "safe".  Now there is one check, in one place, and nothing
checks key integrity a second time: the last test of this file holds that.

The charters that break the rule were fixture files until that day
(``two-producers``, ``reader-without-home``, ``nil-without-home`` and
``peekb``).  They are here as texts, because a fixture file is a charter
that compiles.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from charter.ail import CharterError, Charters
from charter.engine import Engine
from charter.model.models import Adornment, MessageDefinition, MessageParameter, ParameterDefinition, RoleDefinition, RuleBroken
from charter.model.models import SubjectKind
from charter.model.protocol import Protocol

ROOT = Path(__file__).parents[2]

TWO_PRODUCERS = """\
protocol TwoProducers {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; x: String; done: String; }
  messages {
    a -> b.Open { out id; }
    a -> b.Top { in id; out x; }
    b -> a.Sub { in id; out r; out x; }
    a -> b.Use { in id; in x; out done; }
  }
}
"""
"""Two homes: ``Top`` produces ``x`` under the task, ``Sub`` under a round of it."""

READER_WITHOUT_HOME = """\
protocol ReaderWithoutHome {
  roles { lead: Agent; reviewer: Agent; }
  bindings { taskId: String @key; round: String @key; verdict: String; summary: String; }
  messages {
    lead -> reviewer.Open { out taskId; }
    lead -> reviewer.Decide { in taskId; out round; out verdict; }
    reviewer -> lead.Report { in taskId; in verdict; out summary; }
  }
}
"""
"""``Decide`` produces ``verdict`` in a round, and ``Report`` reads it without the key of the round."""

NIL_WITHOUT_HOME = """\
protocol NilWithoutHome {
  roles { lead: Agent; reviewer: Agent; }
  bindings { taskId: String @key; round: String @key; verdict: String; closed: String; }
  messages {
    lead -> reviewer.Open { out taskId; }
    lead -> reviewer.Decide { in taskId; out round; out verdict; }
    reviewer -> lead.Close { in taskId; nil verdict; out closed; }
  }
}
"""
"""``Close`` adorns ``verdict`` with ``nil`` without the key of the round."""

PEEK_B = """\
protocol PeekB {
  roles { r: Agent; s: Agent; }
  bindings { a: String @key; b: String @key; v: String; w: String; }
  messages {
    r -> s.Open { out a; out b; out v; }
    s -> r.PeekB { in b; in v; out w; }
  }
}
"""
"""``Open`` produces ``v`` under ``a`` and ``b``, and ``PeekB`` reads it with ``b`` alone."""

LOST_HOME = """\
protocol LostHome {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; r: String @key; q: String; p: String; }
  messages {
    a -> b.Mint { in id; out r; out q; }
    b -> a.Use  { in id; in q; out p; }
  }
}
"""
"""The proof reader's example (``docs/theory/one_line_safety_proofs.md``,
section 1): no two messages produce the same parameter, and without key
integrity one sequence of messages still holds a second production of
``p``."""

# Each case: the charter, the sentence of the refusal, and the line of the
# charter that the refusal points at (the declaration of the message, or of
# the parameter that has two homes).
REFUSED = [
    ("two homes", TWO_PRODUCERS,
     "Parameter 'x' is bound out under more than one key: by 'Sub' under ['id', 'r'] and by 'Top' under ['id']", 3),
    ("a reader without the home", READER_WITHOUT_HOME,
     "Message 'Report' mentions 'verdict' (in) carrying the keys ['taskId'], not its home ['round', 'taskId'], "
     "the keys 'Decide' binds it under", 7),
    ("a nil without the home", NIL_WITHOUT_HOME,
     "Message 'Close' mentions 'verdict' (nil) carrying the keys ['taskId'], not its home ['round', 'taskId'], "
     "the keys 'Decide' binds it under", 7),
    ("a reader with one key of the home", PEEK_B,
     "Message 'PeekB' mentions 'v' (in) carrying the keys ['b'], not its home ['a', 'b'], the keys 'Open' binds it under", 6),
    ("the example of the proof", LOST_HOME,
     "Message 'Use' mentions 'q' (in) carrying the keys ['id'], not its home ['id', 'r'], the keys 'Mint' binds it under", 6),
]


@pytest.mark.parametrize(("charter", "sentence", "line"), [case[1:] for case in REFUSED], ids=[case[0] for case in REFUSED])
def test_a_charter_that_breaks_key_integrity_is_refused_with_msg_8(charter: str, sentence: str, line: int) -> None:
    with pytest.raises(CharterError) as refused:
        Charters().compile(charter)
    assert refused.value.rules == ["MSG-8"]
    assert refused.value.message == sentence
    assert refused.value.span is not None
    assert charter[:refused.value.span.start].count("\n") + 1 == line


def _parameters() -> list[ParameterDefinition]:
    return [
        ParameterDefinition(name="id", key=True),
        ParameterDefinition(name="r", key=True),
        ParameterDefinition(name="x"),
    ]


def test_the_model_refuses_it_whoever_makes_the_protocol() -> None:
    """Not only the compiler: a protocol made from its parts is refused too,
    and the refusal says which part breaks the rule."""
    open_ = MessageDefinition("Open", "a", "b", [MessageParameter("id", Adornment.OUT)])
    top = MessageDefinition("Top", "a", "b", [MessageParameter("id", Adornment.IN), MessageParameter("x", Adornment.OUT)])
    sub = MessageDefinition("Sub", "b", "a", [
        MessageParameter("id", Adornment.IN), MessageParameter("r", Adornment.OUT), MessageParameter("x", Adornment.OUT),
    ])
    read = MessageDefinition("Read", "b", "a", [MessageParameter("id", Adornment.IN), MessageParameter("x", Adornment.IN)])
    roles = [RoleDefinition("a"), RoleDefinition("b")]

    with pytest.raises(RuleBroken) as two_homes:
        Protocol(name="P", roles=roles, parameters=_parameters(), messages=[open_, top, sub])
    assert two_homes.value.rules == ["MSG-8"]
    assert (two_homes.value.subject.kind, two_homes.value.subject.name) == (SubjectKind.PARAMETER, "x")

    with pytest.raises(RuleBroken) as without_home:
        Protocol(name="P", roles=roles, parameters=_parameters(), messages=[open_, sub, read])
    assert without_home.value.rules == ["MSG-8"]
    assert (without_home.value.subject.kind, without_home.value.subject.name) == (SubjectKind.MESSAGE, "Read")


def test_a_message_can_have_more_keys_than_the_home() -> None:
    """The permissive reading: ``brief`` belongs to the task and ``verdict``
    to a round, and a message of a round reads ``brief``.  Each list of keys
    is by name."""
    source = (ROOT / "tests/wire/protocols/reader-with-home.charter").read_text()
    protocol = Charters().compile(source)["ReaderWithHome"]
    integrity = protocol.key_integrity()
    assert integrity.violations == []
    assert integrity.homes == {"brief": ["taskId"], "verdict": ["round", "taskId"]}
    assert integrity.places == integrity.homes


def test_the_place_of_an_external_parameter_is_the_keys_every_mention_carries() -> None:
    """No message produces an external non-key, so it has no home.  ``Open``
    carries ``id``, ``Round`` carries ``id`` and ``r``: the place is ``id``.
    An external non-key that no message mentions has an empty place."""
    [protocol] = Charters().compile("""protocol Given {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key @external; r: String @key; given: String @external; unused: String @external; q: String; p: String; }
      messages { a -> b.Open { in id; in given; out q; } b -> a.Round { in id; in given; out r; out p; } }
    }""").values()
    integrity = protocol.key_integrity()
    assert integrity.violations == []
    assert integrity.homes == {"p": ["id", "r"], "q": ["id"]}
    assert integrity.places == {"given": ["id"], "p": ["id", "r"], "q": ["id"], "unused": []}


def test_the_engine_reads_the_home_from_the_model_and_has_no_place() -> None:
    """The engine asks under the keys of the home.  It has no place of an
    external parameter: such a parameter is bound, because the seed has its
    value and each slot is of the seed's enactment (``REC-11``)."""
    source = (ROOT / "tests/wire/protocols/reader-with-home.charter").read_text()
    protocol = Charters().compile(source)["ReaderWithHome"]
    rules = Engine(protocol).rules
    assert rules.home == protocol.key_integrity().homes and not hasattr(rules, "place")


def test_key_integrity_is_worked_out_and_checked_in_one_place() -> None:
    """One check of the rule, in the model.  No other module of the source
    makes a ``KeyIntegrity``, and none reads its violations: the engine asks
    the protocol for the home, and the verifier for the home and the place.  Two places
    that check one rule can come to differ (Richard, 2026-11-29)."""
    made: list[str] = []
    read: list[str] = []
    for path in sorted((ROOT / "src" / "charter").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "KeyIntegrity":
                made.append(path.name)
            if isinstance(node, ast.Attribute) and node.attr == "violations" and path.name != "integrity.py":
                read.append(path.name)
    assert made == ["protocol.py"]
    assert read == ["protocol.py"]
