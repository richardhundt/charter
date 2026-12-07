"""Every protocol has its hash from the moment it is built.

Decided on 2026-11-28 (Richard: "Yes, at build").  The content hash is a
plain member of a protocol.  The one step that builds a protocol works it
out, after it has put the lists in order and checked the rules
(:mod:`charter.model.protocol`).  Nothing works it out later and nothing
hands one in, so a protocol with a hash that is not its own cannot be
written.

Before this, a protocol worked its hash out the first time it was asked,
which could be during a call of the engine, and kept it inside a value that
was otherwise fixed.  The model's module of parts and its module of the
canonical form read each other for it.
"""

from __future__ import annotations

import ast
import hashlib
from dataclasses import fields, replace
from functools import cached_property
from pathlib import Path

import pytest

from charter.ail import Charters
from charter.document import ProtocolDocument
from charter.engine import Engine
from charter.model.identity import canonical_json, hash_of
from charter.model.models import (
    Adornment,
    EnumType,
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    RoleDefinition,
    RuleBroken,
)
from charter.model.protocol import Protocol

ROOT = Path(__file__).parents[2]
MODEL = ROOT / "src" / "charter" / "model"

SMALL = """\
protocol Small {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; word: String; answer: "yes" | "no"; }
  messages {
    a -> b.Ask { out id; out word; }
    b -> a.Tell { in id; in word; out answer; }
  }
}
"""

BUILT_FROM = ["name", "roles", "parameters", "messages", "kinds", "role_types"]


def _small() -> Protocol:
    return Charters().compile(SMALL)["Small"]


def _parts(protocol: Protocol) -> dict:
    return {name: getattr(protocol, name) for name in BUILT_FROM}


def test_the_hash_is_a_plain_member_that_is_there_when_the_protocol_is_built() -> None:
    protocol = _small()
    # Nothing has asked for the hash yet: it is among the members already.
    assert list(vars(protocol)) == [*BUILT_FROM, "content_hash"]
    assert [f.name for f in fields(protocol)] == [*BUILT_FROM, "content_hash"]
    assert isinstance(vars(protocol)["content_hash"], str)


def test_the_hash_is_sha256_of_the_canonical_json_of_the_canonical_form() -> None:
    protocol = _small()
    written = canonical_json(protocol.to_body())
    assert written == canonical_json(protocol.to_body())
    assert protocol.content_hash == "sha256:" + hashlib.sha256(written).hexdigest()
    assert protocol.content_hash == hash_of(written)
    assert len(protocol.content_hash) == len("sha256:") + 64


def test_a_protocol_built_from_its_parts_has_the_hash_of_the_compiled_one() -> None:
    compiled = _small()
    by_hand = Protocol(**_parts(compiled))
    assert by_hand.content_hash == compiled.content_hash
    assert by_hand == compiled
    read = ProtocolDocument.from_json(ProtocolDocument(compiled).to_json())
    assert read.protocol.content_hash == compiled.content_hash == read.head()["hash"]


def test_a_hash_is_not_handed_in() -> None:
    """A protocol with a hash that is not its own cannot be written: the
    step that builds a protocol takes the parts and no hash."""
    protocol = _small()
    with pytest.raises(TypeError, match="content_hash"):
        Protocol(**_parts(protocol), content_hash=protocol.content_hash)  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="content_hash"):
        replace(protocol, content_hash="sha256:" + "0" * 64)
    # Nothing in the source sets a member after the constructor has:
    # tests/wire/test_constructors.py holds that.


def test_a_changed_protocol_is_built_again_and_has_its_own_hash() -> None:
    protocol = _small()
    same = replace(protocol, roles=list(reversed(protocol.roles)))
    assert same.content_hash == protocol.content_hash
    renamed = replace(protocol, name="Other")
    assert renamed.content_hash != protocol.content_hash
    assert renamed.content_hash == hash_of(canonical_json(renamed.to_body()))
    wider = replace(protocol, parameters=[
        replace(p, type=EnumType(values=["yes", "no", "later"])) if p.name == "answer" else p for p in protocol.parameters
    ])
    assert wider.content_hash not in (protocol.content_hash, renamed.content_hash)
    assert wider != protocol


def test_using_a_protocol_adds_nothing_to_it() -> None:
    """The engine reads the hash and works none out: a protocol has the same
    members after a call of the engine as before."""
    protocol = _small()
    before = dict(vars(protocol))
    record = Engine(protocol).initial_record({})
    templates = Engine(protocol).enabled(record, "a")
    assert record["protocol"] == protocol.content_hash
    assert [t["protocol"] for t in templates] == [protocol.content_hash]
    protocol.parameter("word")
    protocol.key_parameters()
    assert vars(protocol) == before
    assert list(vars(protocol)) == [*BUILT_FROM, "content_hash"]


def test_the_model_keeps_nothing_that_is_worked_out_on_first_use() -> None:
    for path in sorted(MODEL.glob("*.py")):
        assert "cached_property" not in path.read_text(encoding="utf-8"), path.name
        assert "lru_cache" not in path.read_text(encoding="utf-8"), path.name
    assert not [name for name, member in vars(Protocol).items() if isinstance(member, (cached_property, property))]


def test_what_has_no_hash_is_not_a_protocol() -> None:
    """A string that holds half of a surrogate pair has no canonical JSON.
    The step that builds a protocol refuses what holds one, and names the
    rule about such a string in the text of a document."""
    protocol = _small()
    broken = [
        replace(p, type=EnumType(values=["yes", "\ud800"])) if p.name == "answer" else p for p in protocol.parameters
    ]
    with pytest.raises(RuleBroken, match="half of a surrogate pair") as refused:
        replace(protocol, parameters=broken)
    assert refused.value.rules == ["DOC-4"]


def test_a_protocol_that_breaks_a_rule_is_refused_before_any_hash() -> None:
    with pytest.raises(RuleBroken) as refused:
        Protocol(
            name="NoKey",
            roles=[RoleDefinition("a"), RoleDefinition("b")],
            parameters=[ParameterDefinition(name="word")],
            messages=[MessageDefinition("Say", "a", "b", [MessageParameter("word", Adornment.OUT)])],
        )
    assert refused.value.rules == ["PAR-1"]


def _imports(path: Path) -> list[tuple[str, bool]]:
    """Each module that *path* imports, and whether the import is at the top
    of the file."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    at_top = {id(node) for node in tree.body}
    found: list[tuple[str, bool]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path.name} names what it imports in full"
            found.append((node.module or "", id(node) in at_top))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                found.append((alias.name, id(node) in at_top))
    return found


def test_the_parts_the_canonical_form_and_the_protocol_are_three_layers() -> None:
    """The protocol sits above the parts and above the canonical JSON, and
    neither of those reads it.  No module of the model imports inside a
    function, which is how two modules that read each other are written."""
    reads: dict[str, set[str]] = {}
    for path in sorted(MODEL.glob("*.py")):
        imports = _imports(path)
        assert all(at_top for _, at_top in imports), f"{path.name} imports inside a function"
        reads[path.stem] = {module.removeprefix("charter.model.") for module, _ in imports if module.startswith("charter.model.")}
        assert not [module for module, _ in imports if module.startswith("charter") and not module.startswith("charter.model.")]
    assert reads["names"] == set() and reads["values"] == set() and reads["body"] == set()
    assert reads["identity"] == {"names", "values"}
    assert reads["models"] == {"body", "names", "values"}
    assert reads["integrity"] == {"models", "names"}
    assert reads["protocol"] == {"body", "identity", "integrity", "models", "names", "values"}
    below = ("names", "values", "models", "identity", "integrity")
    assert all("protocol" not in read for name, read in reads.items() if name in below)
