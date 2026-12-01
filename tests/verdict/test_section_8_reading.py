"""The specification's section 8, first pass, read literally, gives what the reference gives.

``Reading8`` is the text of sections 8.1 and 8.2 of ``docs/specification.md``
written out as it reads: the rules of the form of a verdict (VER-1 to
VER-5), when a verdict shows a protocol safe, and the table of the answers
of a loader.  It uses nothing of ``flint.document.verdict``.

Compared with the reference: the answer of the loader for a document whose
verdict is changed in one way, as the one verdict of the head and as a
second verdict after a safe one.
"""

from __future__ import annotations

import ast
import copy
import json
import re
from pathlib import Path
from typing import Any

from flint.ail import Charters
from flint.document import ProtocolDocument, check
from flint.verifier.verdict import verdict

ROOT = Path(__file__).parents[2]
SPECIFICATION = ROOT / "docs" / "specification.md"


class Reading8:
    """Sections 8.1 and 8.2, read literally."""

    # -- 8.1 ------------------------------------------------------------------
    @staticmethod
    def verdict_rules(value: Any) -> set[str]:
        """The rules VER-1 to VER-5 that *value* breaks.  A member that is
        not there breaks VER-1, and the rule about that member has nothing
        to say."""
        if not isinstance(value, dict):
            return {"VER-1"}
        broken: set[str] = set()
        if set(value) != {"protocol", "verifier", "budget", "safe", "completes"}:
            broken.add("VER-1")
        if "protocol" in value and not isinstance(value["protocol"], str):
            broken.add("VER-2")
        if "verifier" in value and not isinstance(value["verifier"], str):
            broken.add("VER-2")
        if "budget" in value and not (Reading8.has_no_fraction(value["budget"]) and value["budget"] >= 0):
            broken.add("VER-3")
        if "safe" in value and not Reading8.safe_is_as_ver_4_says(value["safe"]):
            broken.add("VER-4")
        if "completes" in value:
            completes = value["completes"]
            if not isinstance(completes, dict) or "verdict" not in completes:
                broken.add("VER-5")
            elif not any(completes["verdict"] == word and isinstance(completes["verdict"], str) for word in ("proved", "refuted", "not established")):
                broken.add("VER-5")
            elif completes["verdict"] == "proved" and not Reading8.by_is_a_list_of_one_or_more_strings(completes):
                broken.add("VER-5")
        return broken

    @staticmethod
    def by_is_a_list_of_one_or_more_strings(member: dict[str, Any]) -> bool:
        if "by" not in member or not isinstance(member["by"], list) or len(member["by"]) == 0:
            return False
        return all(isinstance(name, str) for name in member["by"])

    @staticmethod
    def has_no_fraction(value: Any) -> bool:
        """A number that has no fraction.  ``true`` and ``false`` are not
        numbers (section 6.3)."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        if value != value or value in (float("inf"), float("-inf")):
            return False
        return value == int(value)

    @staticmethod
    def safe_is_as_ver_4_says(safe: Any) -> bool:
        if not isinstance(safe, dict) or "shown" not in safe:
            return False
        if safe["shown"] is not True and safe["shown"] is not False:
            return False
        if safe["shown"] is True:
            if "by" not in safe or not isinstance(safe["by"], list) or len(safe["by"]) == 0:
                return False
            if not all(isinstance(name, str) for name in safe["by"]):
                return False
        return True

    # -- 8.2 ------------------------------------------------------------------
    @staticmethod
    def shows_safe(value: dict[str, Any], hash_of_the_protocol: str) -> bool:
        return value["protocol"] == hash_of_the_protocol and value["safe"]["shown"] is True

    def answers(self, verdicts: list[Any], hash_of_the_body: str) -> list[dict[str, Any]]:
        """The answers that the text lets a loader give for a document that
        breaks no rule but in its list of verdicts.  A refusal names one or
        more rules that the document breaks (CONF-7); the reference names
        one, so each answer here names one."""
        broken: set[str] = set()
        for value in verdicts:
            broken |= self.verdict_rules(value)
        # DOC-17: each verdict is about the body.
        for value in verdicts:
            if isinstance(value, dict) and isinstance(value.get("protocol"), str) and value["protocol"] != hash_of_the_body:
                broken.add("DOC-17")
        # CONF-4: no safe verdict.  Only a value that has the form of a
        # verdict is a verdict.
        well_formed = [value for value in verdicts if self.verdict_rules(value) == set()]
        if not any(self.shows_safe(value, hash_of_the_body) for value in well_formed):
            broken.add("CONF-4")
        if broken == set():
            return [{"document": "accepted"}]
        return [{"document": "refused", "rules": [rule]} for rule in sorted(broken)]


READING = Reading8()

CHARTER = """\
protocol Desk {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; p: String; }
  messages { a -> b.Open { out id; out p; } }
}
"""


def _good() -> dict[str, Any]:
    [document] = Charters().documents(CHARTER).values()
    read = ProtocolDocument.from_json(document)
    return json.loads(json.dumps(read.with_verdict(verdict(read.protocol, max_states=3000)).to_json()))


GOOD = _good()
HASH = GOOD["head"]["hash"]
VERDICT = GOOD["head"]["verdicts"][0]

OTHER_VALUES: list[Any] = [
    None, True, False, 0, 1, -5, 2.5, 3000.0, "x", "proved", "refuted", "not established", HASH, "sha256:" + "0" * 64,
    [], ["x"], [1], ["x", 1], {}, {"shown": True}, {"shown": False}, {"shown": 1}, {"shown": "true"}, {"shown": None},
    {"shown": True, "by": []}, {"shown": True, "by": "x"}, {"shown": True, "by": ["x"], "more": 1}, {"shown": False, "by": 7},
    {"by": ["x"]}, {"verdict": "proved"}, {"verdict": "refuted", "line": ["Open"]}, {"verdict": "probably"}, {"verdict": 1},
    {"verdict": ["proved"]}, {"by": "transfer"},
    {"verdict": "proved", "by": ["x"]}, {"verdict": "proved", "by": []}, {"verdict": "proved", "by": "transfer"},
    {"verdict": "proved", "by": ["x", 1]}, {"verdict": "refuted", "by": 7}, {"verdict": "not established", "by": []},
]
"""What each member of the verdict, and each member of ``safe`` and of
``completes``, is changed to, one at a time."""


def _changed_verdicts() -> list[tuple[str, Any]]:
    changed: list[tuple[str, Any]] = [("as it is", copy.deepcopy(VERDICT))]
    for other in OTHER_VALUES:
        changed.append((f"the verdict = {json.dumps(other)}", copy.deepcopy(other)))
    for member in VERDICT:
        for other in OTHER_VALUES:
            value = copy.deepcopy(VERDICT)
            value[member] = copy.deepcopy(other)
            changed.append((f"{member} = {json.dumps(other)}", value))
        value = copy.deepcopy(VERDICT)
        del value[member]
        changed.append((f"{member} left out", value))
    for inner in ("safe", "completes"):
        for member in ("shown", "by", "verdict", "more"):
            for other in OTHER_VALUES:
                value = copy.deepcopy(VERDICT)
                value[inner][member] = copy.deepcopy(other)
                changed.append((f"{inner}.{member} = {json.dumps(other)}", value))
            if member in VERDICT[inner]:
                value = copy.deepcopy(VERDICT)
                del value[inner][member]
                changed.append((f"{inner}.{member} left out", value))
    value = copy.deepcopy(VERDICT)
    value["signature"] = "x"
    changed.append(("a member more", value))
    return changed


CHANGED = _changed_verdicts()


def _document(verdicts: list[Any]) -> dict[str, Any]:
    document = copy.deepcopy(GOOD)
    document["head"]["verdicts"] = verdicts
    return document


def test_the_answer_of_the_loader_is_one_that_the_text_gives() -> None:
    """Each changed verdict, as the one verdict of the head and as a second
    verdict after the safe one.  The reference accepts exactly when the
    text says that no rule is broken, and the rule that it names is one
    that the text says is broken."""
    assert len(CHANGED) >= 500
    named: dict[str, int] = {}
    for what, changed in CHANGED:
        for verdicts in ([changed], [copy.deepcopy(VERDICT), changed]):
            answer = check(_document(verdicts))
            assert answer in READING.answers(verdicts, HASH), (what, len(verdicts), answer, READING.answers(verdicts, HASH))
            for rule in answer.get("rules", ["accepted"]):
                named[rule] = named.get(rule, 0) + 1
    for rule in ("VER-1", "VER-2", "VER-3", "VER-4", "VER-5", "DOC-17", "CONF-4", "accepted"):
        assert named.get(rule, 0) >= 3, (rule, named)
    assert set(named) == {"VER-1", "VER-2", "VER-3", "VER-4", "VER-5", "DOC-17", "CONF-4", "accepted"}


def test_the_four_rows_of_the_table_of_the_loader() -> None:
    not_shown = {**copy.deepcopy(VERDICT), "safe": {"shown": False}}
    assert check(_document([])) == {"document": "refused", "rules": ["CONF-4"]}
    assert check(_document([not_shown])) == {"document": "refused", "rules": ["CONF-4"]}
    assert check(_document([not_shown, copy.deepcopy(VERDICT), not_shown])) == {"document": "accepted"}
    no_form = {**copy.deepcopy(VERDICT), "budget": 2.5}
    assert check(_document([copy.deepcopy(VERDICT), no_form])) == {"document": "refused", "rules": ["VER-3"]}
    for verdicts in ([], [not_shown], [not_shown, copy.deepcopy(VERDICT), not_shown], [copy.deepcopy(VERDICT), no_form]):
        assert check(_document(verdicts)) in READING.answers(verdicts, HASH)


def test_a_budget_less_than_zero_is_refused_and_a_budget_of_zero_is_accepted() -> None:
    """Richard, 2026-11-29, of a negative budget: "That should be refused,
    it makes no sense."  Zero is for a verifier that makes no search."""
    for budget, rules in ((-5, {"VER-3"}), (-1, {"VER-3"}), (-0.5, {"VER-3"}), (0, set()), (0.0, set()), (1, set())):
        changed = {**copy.deepcopy(VERDICT), "budget": budget}
        assert READING.verdict_rules(changed) == rules, budget
        expected = {"document": "refused", "rules": ["VER-3"]} if rules else {"document": "accepted"}
        assert check(_document([changed])) == expected, budget


def test_a_loader_does_not_read_what_the_verifier_adds_or_the_completion() -> None:
    """A loader accepts the document whatever ``completes`` says.  It reads
    ``completes`` for its form only: ``proved`` names its checks in ``by``
    (VER-5; Richard, 2026-11-30: "Yes, require it"), and the other two words
    need no ``by``."""
    for word in ("proved", "refuted", "not established"):
        completes = {"verdict": word, "more": [1, {"x": None}]}
        if word == "proved":
            completes["by"] = ["a name that no verifier has"]
        changed = {**copy.deepcopy(VERDICT), "completes": completes}
        assert READING.verdict_rules(changed) == set()
        assert check(_document([changed])) == {"document": "accepted"}
    for by in (None, [], "transfer", ["transfer", 1]):
        completes = {"verdict": "proved"} if by is None else {"verdict": "proved", "by": by}
        changed = {**copy.deepcopy(VERDICT), "completes": completes}
        assert READING.verdict_rules(changed) == {"VER-5"}, by
        assert check(_document([changed])) == {"document": "refused", "rules": ["VER-5"]}, by
    changed = copy.deepcopy(VERDICT)
    changed["safe"]["found"] = {"pairs": [["a", "b"]]}
    changed["safe"]["by"] = ["a name that no verifier has"]
    assert READING.verdict_rules(changed) == set()
    assert check(_document([changed])) == {"document": "accepted"}


def test_the_example_of_the_text_is_a_verdict() -> None:
    text = SPECIFICATION.read_text(encoding="utf-8")
    section = text[text.index("### 8.1 The verdict"):text.index("### 8.2 The loader")]
    [example] = re.findall(r"```json\n(.*?)```", section, flags=re.DOTALL)
    assert READING.verdict_rules(json.loads(example)) == set()


def test_every_verdict_that_the_reference_verifier_makes_is_a_verdict_as_the_text_says() -> None:
    made = 0
    for folder in ("tests", "examples", "specs"):
        for path in sorted((ROOT / folder).rglob("*.charter")):
            try:
                documents = Charters().documents(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            for document in documents.values():
                protocol = ProtocolDocument.from_json(document).protocol
                record = json.loads(json.dumps(verdict(protocol, max_states=300)))
                assert READING.verdict_rules(record) == set(), path
                assert record["protocol"] == protocol.content_hash
                made += 1
    assert made >= 45


def test_each_rule_of_section_8_1_has_one_check_named_by_its_identifier() -> None:
    """``VER-3`` is checked by ``_check_ver_3`` and by no other function,
    as for the rules of sections 5 and 6.  ``VER-6`` says that a loader
    refuses what breaks one of the others, and has no check of its own.
    Section 8.4 had the property ``SAF-1`` until 2026-12-01; the property of
    safe protocols is now ``UNI-2`` of section 9."""
    text = SPECIFICATION.read_text(encoding="utf-8")
    section = text[text.index("## 8. Safety, completion, the verdict and the loader"):text.index("## 9. The engine")]
    written = set(re.findall(r"^\*\*([A-Z]+-[0-9]+)\.\*\*", section, flags=re.MULTILINE))
    assert written == {"VER-1", "VER-2", "VER-3", "VER-4", "VER-5", "VER-6"}
    assert "The property of safe protocols is `UNI-2` of section 9. It is a property (section 1.5). It is not a rule." in section
    tree = ast.parse((ROOT / "src" / "flint" / "document" / "verdict.py").read_text(encoding="utf-8"))
    raised: set[tuple[str, str]] = set()
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef):
            continue
        for node in ast.walk(function):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "RuleBroken":
                rule = node.args[0]
                assert isinstance(rule, ast.Constant), function.name
                raised.add((function.name, rule.value))
    assert raised == {(f"_check_ver_{n}", f"VER-{n}") for n in range(1, 6)}
    [check_verdict] = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "check_verdict"]
    called = [node.func.id for node in ast.walk(check_verdict) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)]
    assert called == ["_check_ver_1", "_check_ver_2", "_check_ver_3", "_check_ver_4", "_check_ver_5"]
