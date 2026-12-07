"""Key integrity as section 5.5 of the specification reads, on each fixture.

Each protocol has key integrity, which is the rule ``MSG-8`` of section 5.5.
``Reading55`` is the two conditions written out as the text reads, from the
body of a protocol document, with nothing of the model's own check.  It is
held to the model on each charter fixture, and to the loader's vectors.

These two tests were in ``tests/verdict/test_section_8_safety.py`` until
2026-12-01, beside tests of sections 8.3 and 8.4 as they were for one record
of a whole enactment.  That file went with the one-record checks of the
verifier; ``tests/verdict/test_peer_verdict.py`` holds what a verdict says
now.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from charter.ail import Charters
from charter.document import ProtocolDocument
from charter.model.protocol import Protocol

ROOT = Path(__file__).parents[2]


class Reading55:
    """Key integrity (section 5.5), read from the body of a protocol
    document."""

    body: dict[str, Any]
    keys: set[str]
    external: set[str]

    def __init__(self, body: dict[str, Any]) -> None:
        self.body = body
        self.keys = {p["name"] for p in body["parameters"] if p["key"]}
        self.external = {p["name"] for p in body["parameters"] if p["is"] == "in"}

    def keys_of(self, message: dict[str, Any]) -> set[str]:
        """Section 5.5: the keys among the inputs and the outputs of the message."""
        return {name for name in message["in"] + message["out"] if name in self.keys}

    def has_key_integrity(self) -> bool:
        """Section 5.5: the two conditions, for each non-key that is not external."""
        for parameter in self.body["parameters"]:
            name = parameter["name"]
            if name in self.keys or name in self.external:
                continue
            if not self._has_one_home(name) or not self._each_message_has_the_home(name):
                return False
        return True

    def _homes(self, name: str) -> list[set[str]]:
        return [self.keys_of(m) for m in self.body["messages"] if name in m["out"]]

    def _has_one_home(self, name: str) -> bool:
        """Condition 1: all the messages that have the parameter as an output have the same keys."""
        homes = self._homes(name)
        return all(home == homes[0] for home in homes)

    def _each_message_has_the_home(self, name: str) -> bool:
        """Condition 2: each message that has the parameter in its list has the home among its keys."""
        homes = self._homes(name)
        if not homes:
            return True     # no message has the parameter as an output: it has no home
        mentions = [m for m in self.body["messages"] if name in m["in"] + m["out"] + m["nil"]]
        return all(homes[0] <= self.keys_of(m) for m in mentions)


def _protocols() -> list[tuple[str, Protocol]]:
    """Every charter fixture."""
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
            found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    return found


PROTOCOLS = _protocols()
IDS = [where for where, _ in PROTOCOLS]


def _body(protocol: Protocol) -> dict[str, Any]:
    return ProtocolDocument(protocol).to_json()["body"]


def test_the_reading_is_made_on_each_fixture() -> None:
    assert len(PROTOCOLS) == 45


@pytest.mark.parametrize(("where", "protocol"), PROTOCOLS, ids=IDS)
def test_each_protocol_has_key_integrity_as_section_5_5_reads(where: str, protocol: Protocol) -> None:
    """MSG-8: the model makes no protocol without key integrity."""
    assert Reading55(_body(protocol)).has_key_integrity(), where


def test_key_integrity_as_section_5_5_reads_is_what_the_loader_vectors_say() -> None:
    """For each loader vector whose body has the form of one: the body has
    no key integrity, as the text reads, exactly when the vector lists
    ``MSG-8`` among the rules that the document breaks."""
    vectors = json.loads((ROOT / "tests/wire/vectors/refusals.json").read_text(encoding="utf-8"))["vectors"]
    read = 0
    without = []
    for vector in vectors:
        document = vector.get("document")
        if not isinstance(document, dict) or not isinstance(document.get("body"), dict):
            continue
        try:
            holds = Reading55(document["body"]).has_key_integrity()
        except (KeyError, TypeError):
            continue        # a body of a wrong form: section 7 refuses it, and section 5 is not asked
        read += 1
        listed = "MSG-8" in vector.get("breaks", [])
        assert holds is (not listed), vector["name"]
        if not holds:
            without.append(vector["name"])
    assert read >= 55 and len(without) == 4
