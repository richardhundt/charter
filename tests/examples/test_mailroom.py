"""The mailroom, ported from a fixture of the platform: a role filled by a rule, as a pure function.

``examples/mailroom`` holds the charter, the protocol document built from it
with its verdict, and a mapper for each of the three roles.  The policy role,
a rule set on the platform, is a pure function of the message templates it is
shown.  These tests hold the folder to the tools and run both mails through
the driver.
"""

from __future__ import annotations

import difflib
import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

import flint.ail
import flint.document
import flint.driver
import flint.engine
import flint.model.models
from flint.driver import hop, run

ROOT = Path(__file__).parents[2]
FOLDER = ROOT / "examples" / "mailroom"
FIXTURE = ROOT / "tests" / "conformance" / "fixtures" / "mail.charter"


def _script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"mailroom_{name}", FOLDER / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = _script("build")
room = _script("mappers")


@pytest.fixture(scope="module")
def protocol() -> flint.model.models.Protocol:
    return flint.document.load(json.loads((FOLDER / "mail.protocol.json").read_text(encoding="utf-8")))


def _sent(results: list[dict]) -> list[str]:
    return [r["outcome"]["message"]["message"] if r["outcome"]["outcome"] == "accepted" else r["outcome"]["outcome"] for r in results]


def test_the_charter_is_flints_fixture_with_what_the_policy_reads_declared():
    theirs = FIXTURE.read_text().splitlines()
    ours = (FOLDER / "mail.charter").read_text().splitlines()
    # the comment ahead of the protocol is rewritten to say what is true here; the rest differs by two lines
    start = lambda lines: next(n for n, line in enumerate(lines) if line.startswith("protocol Mail"))  # noqa: E731
    changes = [line for line in difflib.ndiff(theirs[start(theirs):], ours[start(ours):]) if line[:1] in "+-"]
    assert changes == ["+       in subject;", "+       in subject;"]
    text = (FOLDER / "mail.charter").read_text()
    assert "sorter -> policy.File {\n      in mailId;\n      in subject;\n      out folder;" in text
    assert "policy -> sorter.Flag {\n      in mailId;\n      in folder;\n      in subject;\n      out urgent;" in text


def test_the_document_is_what_the_tools_produce_today_and_says_safe_and_completes():
    assert (FOLDER / "mail.protocol.json").read_text(encoding="utf-8") == build.text(build.build())
    document = json.loads((FOLDER / "mail.protocol.json").read_text(encoding="utf-8"))
    (record,) = document["head"]["verdicts"]
    assert record["safe"] == {"shown": True, "by": ["transfer", "mutual visibility", "exposed pairs"]}
    assert record["completes"] == {"verdict": "proved", "by": "transfer"}


def test_a_mail_filed_under_its_subject_is_flagged_and_the_line_is_done(protocol):
    results = list(run(room.mappers(protocol, "M-1"), flint.engine.initial_record(protocol, {}), limit=10))
    assert _sent(results) == ["Arrive", "File", "Flag"]
    assert results[-1]["outcome"]["message"] == {
        "message": "Flag", "keys": {"mailId": "M-1"},
        "in": {"folder": "invoices", "subject": "invoices"}, "out": {"urgent": True},
    }
    assert flint.engine.done(protocol, results[-1]["record"])


def test_for_any_other_mail_the_policy_makes_no_move_and_the_line_stops_not_done(protocol):
    results = list(run(room.mappers(protocol, "M-2"), flint.engine.initial_record(protocol, {}), limit=10))
    assert _sent(results) == ["Arrive", "File"]
    record = results[-1]["record"]
    assert not flint.engine.done(protocol, record)
    # the policy role may still send: the protocol is not stuck, the role declined
    [template] = flint.engine.enabled(protocol, record, "policy")
    assert template["message"] == "Flag"
    assert hop(room.mappers(protocol, "M-2"), record) is None
    # another policy, one that settles every mail, finishes the same line
    settle = lambda templates: flint.engine.fill(templates[0], {"urgent": templates[0]["in"]["folder"] == templates[0]["in"]["subject"]})  # noqa: E731
    after = hop([(protocol, "policy", settle)], record)
    assert after["outcome"]["message"]["out"] == {"urgent": False}
    assert flint.engine.done(protocol, after["record"])


def test_the_policy_is_shown_the_folder_and_the_subject_and_never_the_sender(protocol):
    mappers = room.mappers(protocol, "M-1")
    record = flint.engine.initial_record(protocol, {})
    for _ in range(2):                                    # Arrive, File
        record = hop(mappers, record)["record"]
    assert flint.engine.enabled(protocol, record, "policy") == [{
        "protocol": protocol.content_hash, "message": "Flag", "keys": {"mailId": "M-1"},
        "in": {"folder": "invoices", "subject": "invoices"}, "supply": ["urgent"],
    }]
    assert "ada@example.org" not in json.dumps(flint.engine.enabled(protocol, record, "policy"))
    # the sorter, who received Arrive, was shown the subject when filing
    first = hop(mappers, flint.engine.initial_record(protocol, {}))["record"]
    [filing] = flint.engine.enabled(protocol, first, "sorter")
    assert filing["in"] == {"subject": "invoices"}


def test_with_flints_fixture_as_it_is_the_policy_is_shown_only_the_folder():
    """The platform's fixture, where the policy role is told the mail's id and its
    folder and nothing else: the template has no subject, so the rule cannot
    be a function of it."""
    fixture = flint.ail.compile_charter(FIXTURE.read_text())["Mail"]
    record = flint.engine.initial_record(fixture, {})
    [arrive] = flint.engine.enabled(fixture, record, "mailer")
    record = flint.engine.step(fixture, record, flint.engine.fill(arrive, {"mailId": "M-1", "sender": "ada@example.org", "subject": "invoices"}))["record"]
    [filing] = flint.engine.enabled(fixture, record, "sorter")
    assert filing["in"] == {}
    record = flint.engine.step(fixture, record, flint.engine.fill(filing, {"folder": "invoices"}))["record"]
    [template] = flint.engine.enabled(fixture, record, "policy")
    assert template["in"] == {"folder": "invoices"}
    with pytest.raises(KeyError, match="subject"):
        room.policy([template])


def test_the_script_runs_both_mails(capsys):
    assert room.main() == 0
    assert capsys.readouterr().out.splitlines() == [
        "M-1: Arrive, File, Flag; done: True",
        "M-2: Arrive, File; done: False",
    ]
