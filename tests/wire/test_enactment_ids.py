"""Enactment ids across implementations (issue 52, record 0033).

``vectors/enactment_ids.json`` is the conformance target for every other
implementation of :func:`spall.enactment_id.enactment_id_for` (the Rust
port first): for each case the protocol name, the entry keys' declared
types (as a charter spells them, over the vector's ``declarations``), the
key frame and the id it names, and for each refusal the entry keys, the
frame lacking one and the text of the :class:`~spall.errors.MissingKey`
refusal, and for each protocol its entry keys and the id of each frame
under them (record 0041: an ``@external`` key is an entry key).  Every id
also parses back to its frame's texts
(:func:`spall.enactment_id.parse_enactment_id`), which is what makes the
encoding injective: two frames with one id would parse to one frame.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spall import MissingKey, WireError, enactment_id_for, parse_enactment_id
from spall.charter import compile_charter
from spall.enactment_id import entry_key_types
from spall.history import entry_keys
from spall.identity import CanonicalFloat
from spall.models import ParamType
from spall.schema import normalize_values

VECTORS = json.loads((Path(__file__).parent / "vectors" / "enactment_ids.json").read_text())
CASES: list[dict[str, Any]] = VECTORS["cases"]
REFUSALS: list[dict[str, Any]] = VECTORS["refusals"]
PROTOCOLS: list[dict[str, Any]] = VECTORS["protocols"]


def declared(spelling: str) -> ParamType:
    """The type *spelling* declares, aliases resolved, as the compiler gives
    it a key over the vector's declarations."""
    source = f"""{VECTORS["declarations"]}
roleType User
protocol T {{
  roles {{ a: Agent; b: User; }}
  bindings {{ k: {spelling} @key; }}
  messages {{ a -> b.M {{ out k; }} }}
}}"""
    return compile_charter(source)["T"].param_defs["k"].datatype


def entry(types: dict[str, str]) -> dict[str, ParamType]:
    return {k: declared(t) for k, t in types.items()}


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_the_id_of_a_frame(case: dict[str, Any]) -> None:
    assert enactment_id_for(case["protocol"], entry(case["types"]), case["keys"]) == case["enactment_id"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_an_id_parses_back_to_its_frame(case: dict[str, Any]) -> None:
    """Each value as its text: a string type's value as it is, any other
    key as canonical JSON writes it (the case's ``texts``)."""
    assert parse_enactment_id(case["enactment_id"]) == (case["protocol"], case.get("texts", case["keys"]))


def test_two_frames_share_an_id_exactly_when_their_texts_are_one() -> None:
    ids = {(c["protocol"], c["enactment_id"]) for c in CASES}
    texts = {(c["protocol"], json.dumps(c.get("texts", c["keys"]), sort_keys=True)) for c in CASES}
    assert len(ids) == len(texts) < len(CASES)


@pytest.mark.parametrize("refusal", REFUSALS, ids=[r["name"] for r in REFUSALS])
def test_a_frame_lacking_an_entry_key_is_refused(refusal: dict[str, Any]) -> None:
    with pytest.raises(MissingKey) as refused:
        enactment_id_for(refusal["protocol"], entry(refusal["types"]), refusal["keys"])
    assert isinstance(refused.value, WireError)
    assert list(refused.value.missing) == refusal["missing"]
    assert str(refused.value) == refusal["error"]


@pytest.mark.parametrize("case", PROTOCOLS, ids=[c["name"] for c in PROTOCOLS])
def test_a_protocol_names_its_enactments_by_its_entry_keys(case: dict[str, Any]) -> None:
    """The ``@external`` keys are entry keys (R-4.7-3, record 0041): each
    binding of them is its own enactment; a key minted under one is not."""
    protocol = compile_charter(case["charter"])[case["protocol"]]
    assert sorted(entry_keys(protocol)) == case["entry_keys"]
    for frame in case["frames"]:
        keys = normalize_values(protocol, frame["keys"])
        assert enactment_id_for(protocol.name, entry_key_types(protocol), keys) == frame["enactment_id"]


SLOT = compile_charter("""
roleType User
protocol Slot {
  roles { a: Agent; b: User; }
  bindings { score: Float @key; v: String; }
  messages { a -> b.M { out score; out v; } }
}
""")["Slot"]


@pytest.mark.parametrize(("sent", "text"), [(2, "2"), (2.0, "2"), (CanonicalFloat(2.0), "2"), (2.5, "2.5")])
def test_a_float_key_after_the_pre_pass_is_written_as_its_number(sent: float, text: str) -> None:
    """A ``Float`` key sent as the JSON integer ``2``, as ``2.0`` or marked by
    the pre-pass has one id, the one the Rust plane gives it."""
    keys = normalize_values(SLOT, {"score": sent})
    assert enactment_id_for("Slot", entry({"score": "Float"}), keys) == f"Slot:score={text}"


def test_keys_beyond_the_entry_keys_are_not_in_the_id() -> None:
    assert enactment_id_for("Refund", entry({"returnId": "String"}), {"returnId": "R-1", "orderId": "O-1"}) == "Refund:returnId=R-1"


def test_a_value_that_is_no_string_under_a_string_type_is_refused() -> None:
    """The type decides the text, never the value: an ``Integer`` under a
    ``String`` key is no value of it, and is not written as a guess."""
    with pytest.raises(TypeError):
        enactment_id_for("Refund", entry({"returnId": "String"}), {"returnId": 7})


@pytest.mark.parametrize("text", ["Refund", "Refund:returnId", "Refund:a=b=c"])
def test_text_that_is_not_an_id_does_not_parse(text: str) -> None:
    with pytest.raises(ValueError):
        parse_enactment_id(text)
