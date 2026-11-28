"""The document reader checks the JSON kind of every member itself.

Part of the decision of 2026-11-28 (Richard: "Yes, constructors"; the
review's M2).  Before the reader makes a value of the model, it checks that
each member of the body is of the JSON kind the form gives it: a string,
``true`` or ``false``, a whole number, a list, an object.  A member of
another kind is refused by the reader, in the words of JSON, and names
``CONF-1``.

Before this, the reader checked some members and handed the others to the
model unchecked.  Measured on the protocol below, each of the 145 members of
its body changed to a wrong kind, one at a time: the reader refused 86 and
the model 59.  All 145 named ``CONF-1`` then, as now.  The model's sentence
wrote the member as the host writes it (``not 7``, ``not 'yes'``).  A reader
in a language with static types cannot hand an unchecked member to its model
at all.
"""

from __future__ import annotations

import copy
import traceback
from pathlib import Path
from typing import Any

import pytest

from flint.ail import compile_documents
from flint.document import check, protocol_document, protocol_from_body
from flint.model.models import RuleBroken

CHARTER = """\
kind Zebra;
roleType Worker
roleType Boss extends Worker
protocol Tangle {
  roles { zed: Agent; amy: Boss; bob: Worker; }
  bindings {
    task: String @key @external;
    row: String @key;
    note: String @external;
    box: { w: Ref<Zebra>; d: Decimal(12, 2); }[];
    level: "low" | "high";
    answer: String? @role(amy);
    extra: String @nilable;
    secret: String @private;
    who: String @personal;
  }
  messages {
    zed -> amy.Start { in task; in note; out row; out level; out box; out secret; out who; nil extra; }
    amy -> zed.Answer { out answer; in task; in row; nil extra; in level; }
    amy -> bob.Add { in task; in row; out extra; }
  }
}
"""

BODY = compile_documents(CHARTER)["Tangle"]["body"]

KIND_WORDS = ("null", "a boolean", "a number", "a string", "a list", "an object")


def _places(value: Any, at: tuple = ()) -> list[tuple[tuple, Any]]:
    """Every member of *value*, at every depth, with its place."""
    found = [(at, value)] if at != () else []
    if isinstance(value, dict):
        for name, member in value.items():
            found.extend(_places(member, at + (name,)))
    elif isinstance(value, list):
        for position, member in enumerate(value):
            found.extend(_places(member, at + (position,)))
    return found


def _of_a_wrong_kind(value: Any) -> Any:
    if isinstance(value, bool):
        return "yes"
    if isinstance(value, str):
        return 7
    if isinstance(value, (int, float)):
        return "2"
    if isinstance(value, list):
        return {}
    return []


def _changed(at: tuple, value: Any) -> dict[str, Any]:
    body = copy.deepcopy(BODY)
    node = body
    for step in at[:-1]:
        node = node[step]
    node[at[-1]] = value
    return body


PLACES = _places(BODY)


def test_the_body_has_the_members_that_were_measured() -> None:
    protocol_from_body(BODY)
    assert len(PLACES) == 145


def _files_of(refusal: BaseException) -> set[str]:
    """The files of every step that led to *refusal*, and to what it was
    raised from."""
    files: set[str] = set()
    at: BaseException | None = refusal
    while at is not None:
        for frame in traceback.extract_tb(at.__traceback__):
            files.add(Path(frame.filename).as_posix())
        at = at.__cause__
    return files


@pytest.mark.parametrize(("at", "value"), PLACES, ids=[".".join(str(step) for step in at) for at, _ in PLACES])
def test_a_member_of_a_wrong_kind_is_refused_by_the_reader(at: tuple, value: Any) -> None:
    wrong = _of_a_wrong_kind(value)
    with pytest.raises(RuleBroken) as refused:
        protocol_from_body(_changed(at, wrong))
    assert refused.value.rules == ["CONF-1"]
    files = _files_of(refused.value)
    assert not [f for f in files if f.endswith(("/flint/model/models.py", "/flint/model/protocol.py"))], (
        "the model was handed a member of a wrong kind"
    )
    assert [f for f in files if f.endswith("/flint/document/__init__.py")]
    sentence = str(refused.value)
    # The reader names the kind in the words of JSON, or says that a member
    # is missing or unknown when an object stands where a list was.
    assert sentence.endswith(tuple(f"not {kind}" for kind in KIND_WORDS)), sentence
    assert repr(wrong) not in sentence or isinstance(wrong, int), sentence


def _with_digits(precision: Any, scale: Any) -> dict[str, Any]:
    body = copy.deepcopy(BODY)
    [box] = [p for p in body["parameters"] if p["name"] == "box"]
    [d] = [f for f in box["type"]["item"]["fields"] if f["name"] == "d"]
    assert d["type"] == {"type": "scalar", "name": "Decimal", "precision": 12, "scale": 2}
    d["type"]["precision"] = precision
    d["type"]["scale"] = scale
    return body


def test_a_whole_number_is_a_json_number_with_no_fraction() -> None:
    """Every JSON number is a double, so ``12.0`` is the whole number 12 and
    the body that writes it is the same body.  Before, the model asked for
    the host's integer and a body handed in with ``12.0`` was refused."""
    plain = protocol_from_body(BODY)
    as_floats = protocol_from_body(_with_digits(12.0, 2.0))
    assert as_floats == plain and as_floats.content_hash == plain.content_hash
    document = protocol_document(plain)
    [box] = [p for p in document["body"]["parameters"] if p["name"] == "box"]
    box["type"]["item"]["fields"][0]["type"]["precision"] = 12.0
    # The form is accepted: what is left to refuse is that no verdict shows it safe.
    assert check(document) == {"document": "refused", "rules": ["CONF-4"]}


@pytest.mark.parametrize(("precision", "scale", "words"), [
    (12.5, 2, "a whole number is expected, and this number is not one"),
    (12, 0.5, "a whole number is expected, and this number is not one"),
    ("12", 2, "a whole number is expected, not a string"),
    (True, 2, "a whole number is expected, not a boolean"),
    (12, [2], "a whole number is expected, not a list"),
    (float("inf"), 2, "a whole number is expected, and this number is not one"),
])
def test_what_is_not_a_whole_number_is_refused(precision: Any, scale: Any, words: str) -> None:
    with pytest.raises(RuleBroken, match=words) as refused:
        protocol_from_body(_with_digits(precision, scale))
    assert refused.value.rules == ["CONF-1"]


def test_a_whole_number_out_of_range_is_still_refused_by_the_rule_of_the_digits() -> None:
    with pytest.raises(RuleBroken, match="the precision is at most 38") as refused:
        protocol_from_body(_with_digits(1e30, 2))
    assert refused.value.rules == ["CONF-1"]
