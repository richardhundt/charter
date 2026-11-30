"""The verdict, its place in the head, and the loader.

Decided on 2026-11-25 (``docs/founding.md``, "The language").  A verdict is
one record about one protocol: which protocol, which verifier with what
budget, whether safety is shown and by what, and whether completion is
proved, refuted or not established.  It travels in the head of the protocol
document, in a list.  The loader refuses a document with no verdict that
shows its protocol safe, and does not look at completion.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from flint.ail import Charters
from flint.document import load, ProtocolDocument
from flint.engine import Engine
from flint.model.models import RuleBroken
from flint.model.protocol import Protocol
from flint.document.verdict import check_verdict
from flint.verifier.verdict import VERIFIER, forbidden_receipts, verdict

ROOT = Path(__file__).parents[2]
BUDGET = 3_000


def _one(source: str) -> Protocol:
    (protocol,) = Charters().compile(source).values()
    return protocol


REVIEW = _one("""protocol Review {
  roles { author: Agent; reviewer: Agent; }
  bindings { id: String @key @external; spec: String @external; r: String @key; code: String; verdict: String; }
  messages {
    author -> reviewer.Submit { in id; in spec; out r; out code; }
    reviewer -> author.Review { in id; in r; in code; out verdict; }
  }
}""")
EITHER_OPENS = _one("""protocol EitherOpens {
  roles { buyer: Agent; seller: Agent; }
  bindings { id: String @key; price: String; deal: String; }
  messages {
    buyer  -> seller.Bid  { out id; out price; }
    seller -> buyer.Ask   { out id; out price; }
    buyer  -> seller.Take { in id; in price; out deal; }
    seller -> buyer.Sell  { in id; in price; out deal; }
  }
}""")
MIXED_PAIRS = _one("""protocol MixedPairs {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; p: String; pa: String @nilable; pb: String @nilable; q: String; }
  messages {
    a -> b.Open { out id; }
    a -> b.Pa   { in id; out p; out pa; }
    b -> a.Pb   { in id; out p; out pb; }
    a -> c.Qa   { in id; in pa; out q; }
    b -> c.Qb   { in id; in pb; out q; }
  }
}""")
RETRY_CROSS = _one("""protocol RetryCross {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key; r: String @key; p: String @nilable; q: String @nilable; g: String; }
  messages {
    a -> b.Open   { out t; }
    a -> b.Start  { in t; out r; }
    a -> b.E      { in t; in r; out p; nil q; }
    b -> a.F      { in t; in r; out q; nil p; }
    a -> c.Win    { in t; in r; in p; in q; }
    c -> a.Finish { in t; out g; }
  }
}""")
RELAY = _one("""protocol Relay {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; p: String; q: String; r: String; }
  messages {
    a -> b.A { in id; out p; }
    b -> a.B { in id; in p; out q; }
    a -> b.C { in id; in q; out r; }
  }
}""")


# -- what a verdict says ----------------------------------------------------------------------


def test_a_verdict_names_its_protocol_its_verifier_and_what_it_found() -> None:
    assert verdict(REVIEW, max_states=BUDGET) == {
        "protocol": REVIEW.content_hash,
        "verifier": VERIFIER,
        "budget": BUDGET,
        "safe": {"shown": True, "by": ["transfer", "mutual visibility", "exposed pairs"]},
        "completes": {"verdict": "proved", "by": ["one round"]},
    }


def test_completion_is_decided_on_one_record_also_when_the_protocol_is_not_safe_under_lost() -> None:
    """``EitherOpens`` is not safe under LoST; mutual visibility shows it
    safe on one line.  Until 2026-11-30 the verdict on completion was carried
    over from LoST, so there was none here.  It is decided on one record
    now (:mod:`flint.verifier.completion`)."""
    record = verdict(EITHER_OPENS, max_states=BUDGET)
    assert record["safe"] == {"shown": True, "by": ["mutual visibility", "exposed pairs"]}
    assert record["completes"] == {"verdict": "proved", "by": ["one level"]}


def test_a_verdict_that_does_not_show_safety_says_what_was_found() -> None:
    record = verdict(MIXED_PAIRS, max_states=BUDGET)
    assert record["safe"]["shown"] is False
    assert record["safe"]["exposed"] == [["Qa", "Qb", "q"]]
    assert isinstance(record["safe"]["under_lost"], str) and record["safe"]["under_lost"]
    assert record["completes"] == {"verdict": "proved", "by": ["one level"]}    # decided whether or not safety is shown
    assert sorted(record["safe"]) == ["exposed", "shown", "under_lost"]


# -- completion: decided on one record; and what is left of the conditions under LoST ------------


def test_the_text_condition_names_what_a_role_receives_that_its_own_message_forbids() -> None:
    assert forbidden_receipts(REVIEW) == [("Submit", "code", "Review"), ("Submit", "r", "Review")]
    assert forbidden_receipts(REVIEW, nil_only=True) == []
    assert forbidden_receipts(RETRY_CROSS, nil_only=True) == [("E", "q", "F"), ("F", "p", "E")]
    assert forbidden_receipts(RELAY) == [("A", "p", "B"), ("B", "q", "C")] and forbidden_receipts(RELAY, nil_only=True) == []


def test_a_protocol_with_one_level_of_keys_is_decided_by_its_sets_of_messages() -> None:
    """``Relay`` has one key and it is external: each message is sent at
    most once, and each set of sent messages leads to a done one."""
    assert verdict(RELAY, max_states=BUDGET)["completes"] == {"verdict": "proved", "by": ["one level"]}


def _reaches_done(protocol: Protocol, seed: dict[str, Any], transactions: list[dict[str, Any]], cap: int = 2_000) -> bool:
    """Whether some line of *protocol* built from *transactions* is done."""
    start = Engine(protocol).initial_record(seed)
    seen = {json.dumps(start, sort_keys=True)}
    queue = [start]
    while queue:
        record = queue.pop()
        if Engine(protocol).done(record):
            return True
        for transaction in transactions:
            result = Engine(protocol).step(record, transaction)
            if result["outcome"]["outcome"] != "accepted":
                continue
            after = result["record"]
            key = json.dumps({"seed": after["seed"], "slots": sorted(json.dumps(s, sort_keys=True) for s in after["slots"])})
            assert after["protocol"] == protocol.content_hash
            if key not in seen:
                assert len(seen) < cap
                seen.add(key)
                queue.append(after)
    return False


def test_a_protocol_that_completes_under_lost_and_never_on_one_line_is_refuted() -> None:
    """``RetryCross``: safe and complete under LoST, where ``E`` and ``F`` of
    one round can cross.  On one line whichever is sent first blocks the
    other, so ``Win`` never has both and no line is done.  The verdict says
    ``refuted``, with the shortest run to a record from which no done record
    is reached: the first record, so the run has no message."""
    found = verdict(RETRY_CROSS, max_states=BUDGET)
    assert found["safe"]["shown"] is True and "transfer" in found["safe"]["by"]
    assert found["completes"] == {"verdict": "refuted", "by": ["rounds"], "seed": {}, "run": []}

    H = RETRY_CROSS.content_hash

    def tx(message: str, r: str | None = None, **out: str) -> dict[str, Any]:
        """A transaction of a round: the task ``t`` and the round ``r`` read."""
        return {"protocol": H, "message": message, "keys": {"t": "T"} if r is None else {"t": "T", "r": r}, "out": out}

    # Open mints the task and Start mints the round: a minted key is under ``out``.
    palette = [{"protocol": H, "message": "Open", "keys": {}, "out": {"t": "T"}}, tx("Finish", g="G")]
    for r in ("1", "2"):
        start = {"protocol": H, "message": "Start", "keys": {"t": "T"}, "out": {"r": r}}
        palette += [start, tx("E", r, p="P"), tx("F", r, q="Q"), tx("Win", r)]
    # the palette is live: a round can be opened and E or F sent in it, so the walk below is not empty
    record = Engine(RETRY_CROSS).initial_record({})
    for transaction in (palette[0], palette[2], palette[3]):
        result = Engine(RETRY_CROSS).step(record, transaction)
        assert result["outcome"]["outcome"] == "accepted", transaction
        record = result["record"]
    assert Engine(RETRY_CROSS).step(record, palette[4])["outcome"]["outcome"] == "refused"      # F after E, same round
    assert not _reaches_done(RETRY_CROSS, {}, palette)
    # the walk can find done where there is one
    assert _reaches_done(REVIEW, {"id": "I", "spec": "S"}, [
        {"protocol": REVIEW.content_hash, "message": "Submit", "keys": {"id": "I"}, "out": {"r": "1", "code": "c"}},
        {"protocol": REVIEW.content_hash, "message": "Review", "keys": {"id": "I", "r": "1"}, "out": {"verdict": "v"}},
    ])


# -- the head ------------------------------------------------------------------------------------


def test_a_verdict_travels_in_the_head_and_changes_no_hash() -> None:
    record = verdict(REVIEW, max_states=BUDGET)
    without, with_one = ProtocolDocument(REVIEW).to_json(), ProtocolDocument(REVIEW, {"verdicts": [record]}).to_json()
    assert "verdicts" not in without["head"]
    assert with_one["head"]["verdicts"] == [record]
    assert with_one["body"] == without["body"] and with_one["head"]["hash"] == without["head"]["hash"]
    read = ProtocolDocument.from_json(json.loads(json.dumps(with_one)))
    assert read.protocol.content_hash == REVIEW.content_hash and read.head()["verdicts"] == [record]
    assert "verdicts" not in ProtocolDocument.from_json(without).head()


@pytest.mark.parametrize(("change", "rule", "sentence"), [
    (lambda v: v.update(protocol="sha256:" + "0" * 64), "DOC-17", "the head: a verdict is about 'sha256:0000"),
    (lambda v: v.pop("safe"), "VER-1", "the head: a verdict: 'safe' is missing"),
    (lambda v: v.update(signature="x"), "VER-1", "the head: a verdict: 'signature' is not one of its members"),
    (lambda v: v.update(verifier=7), "VER-2", "the head: a verdict names its protocol and its verifier, each a string"),
    (lambda v: v.update(budget="many"), "VER-3", "the head: a verdict's budget is a whole number"),
    (lambda v: v.update(safe={"shown": "yes"}), "VER-4", "the head: a verdict's 'safe' is an object whose 'shown' is true or false"),
    (lambda v: v.update(safe={"shown": True}), "VER-4", "the head: a verdict that shows a protocol safe names the checks that show it"),
    (lambda v: v.update(completes={"verdict": "probably"}), "VER-5",
     "the head: a verdict's 'completes' says 'proved', 'refuted' or 'not established'"),
], ids=["about another protocol", "a member missing", "a member it does not have", "a verifier that is no string",
        "a budget that is no number", "shown that is no boolean", "shown with no check named", "a completion outside the three"])
def test_a_verdict_that_does_not_fit_is_refused_by_the_reader_and_the_writer(change: Any, rule: str, sentence: str) -> None:
    record = verdict(REVIEW, max_states=BUDGET)
    change(record)
    document = ProtocolDocument(REVIEW).to_json()
    document["head"]["verdicts"] = [record]
    with pytest.raises(RuleBroken) as refused:
        ProtocolDocument.from_json(document)
    assert refused.value.rules == [rule]
    assert sentence in str(refused.value)
    with pytest.raises(RuleBroken) as refused:
        ProtocolDocument(REVIEW, {"verdicts": [record]}).to_json()
    assert refused.value.rules == [rule]


def test_what_is_not_a_verdict() -> None:
    with pytest.raises(RuleBroken, match="a verdict is an object, not a string") as refused:
        check_verdict("safe")
    assert refused.value.rules == ["VER-1"]
    check_verdict(verdict(REVIEW, max_states=BUDGET))


# -- the loader ----------------------------------------------------------------------------------


def test_the_loader_takes_a_protocol_a_verdict_shows_safe() -> None:
    document = ProtocolDocument(REVIEW, {"verdicts": [verdict(REVIEW, max_states=BUDGET)]}).to_json()
    assert load(json.loads(json.dumps(document))).content_hash == REVIEW.content_hash


def test_the_loader_refuses_a_protocol_with_no_verdict() -> None:
    with pytest.raises(ValueError, match=r"protocol 'Review' \(sha256:[0-9a-f]{64}\) is not shown safe: its document holds no verdict"):
        load(ProtocolDocument(REVIEW).to_json())


def test_the_loader_refuses_a_protocol_no_verdict_shows_safe() -> None:
    document = ProtocolDocument(MIXED_PAIRS, {"verdicts": [verdict(MIXED_PAIRS, max_states=BUDGET)]}).to_json()
    with pytest.raises(ValueError, match="is not shown safe: its document holds 1 verdict\\(s\\), none showing it safe"):
        load(document)


def test_one_verdict_that_shows_safety_is_enough_and_completion_is_not_looked_at() -> None:
    shown = verdict(REVIEW, max_states=BUDGET)
    not_shown = {**shown, "verifier": "another/1", "safe": {"shown": False}}
    refuted = {**shown, "verifier": "a-third/1", "completes": {"verdict": "refuted"}}
    assert load(ProtocolDocument(REVIEW, {"verdicts": [not_shown, refuted]}).to_json()).name == "Review"
    assert load(ProtocolDocument(EITHER_OPENS, {"verdicts": [verdict(EITHER_OPENS, max_states=BUDGET)]}).to_json()).name == "EitherOpens"


# -- every fixture through the verifier and the loader -------------------------------------------


def _corpus() -> list[tuple[str, Protocol]]:
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
            found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    return found


CORPUS = _corpus()


@pytest.mark.parametrize(("where", "protocol"), CORPUS, ids=[w for w, _ in CORPUS])
def test_a_fixture_loads_exactly_when_its_verdict_shows_it_safe(where: str, protocol: Protocol) -> None:
    record = verdict(protocol, max_states=BUDGET)
    check_verdict(record)
    assert record["protocol"] == protocol.content_hash
    document = json.loads(json.dumps(ProtocolDocument(protocol, {"verdicts": [record]}).to_json()))
    if record["safe"]["shown"]:
        assert load(document).content_hash == protocol.content_hash
    else:
        with pytest.raises(ValueError, match="is not shown safe"):
            load(document)


def test_what_the_fixtures_come_to() -> None:
    """The count behind the note in ``docs/founding.md``: how many fixtures
    are shown safe, and what the verdict on completion is for those.  There
    were 49 fixtures until 2026-11-29; the four that broke key integrity are
    refused charters since (``MSG-8``), and none of them was shown safe.
    Until 2026-11-30 completion was proved for 36 of the 44 and refuted for
    none; it is decided on one record now, for each of them."""
    records = [verdict(protocol, max_states=BUDGET) for _, protocol in CORPUS]
    shown = [r for r in records if r["safe"]["shown"]]
    words = [r["completes"]["verdict"] for r in shown]
    assert (len(records), len(shown)) == (45, 44)
    assert (words.count("proved"), words.count("refuted"), words.count("not established")) == (39, 5, 0)


def test_a_budget_is_a_whole_number_however_it_is_written() -> None:
    """A number is a double: ``3000``, ``3000.0`` and ``3e3`` are one whole
    number.  Before 2026-11-28 a document handed in as data with the budget
    written ``3000.0`` was refused.  It is held in the one form of a whole
    number."""
    document = ProtocolDocument(REVIEW, {"verdicts": [verdict(REVIEW, max_states=BUDGET)]}).to_json()
    for written in (3000, 3000.0, 3e3):
        document["head"]["verdicts"][0]["budget"] = written
        read = ProtocolDocument.from_json(document)
        assert read.verdicts[0]["budget"] == 3000 and type(read.verdicts[0]["budget"]) is int
    for written in (3000.5, True, "3000", None, -1, -3000.0):
        document["head"]["verdicts"][0]["budget"] = written
        with pytest.raises(RuleBroken, match="the head: a verdict's budget is a whole number"):
            ProtocolDocument.from_json(document)
