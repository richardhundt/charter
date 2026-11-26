"""Content identity of protocols (spec v0.3 appendix C).

The vectors in ``vectors/content_hash.json`` are the conformance target for
every other implementation of the canonical form (the Rust engine first).
Regenerate them after a deliberate change of the form with::

    python tests/bspl/test_identity.py --write

and review the diff: a changed hash for an unchanged protocol is a
compatibility break, which is why ``FORM`` carries a version.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

from flint.ail import compile_charter
from flint.model.identity import (
    FORM,
    canonical_bytes,
    canonical_form,
    canonical_json,
    content_hash,
)
from flint.ail import load_protocol_file
from flint.document import protocol_from_body

PROTOCOLS_DIR = Path(__file__).parent / "protocols"
VECTORS_PATH = Path(__file__).parent / "vectors" / "content_hash.json"

REFUND = (PROTOCOLS_DIR / "refund.charter").read_text()
CANONICAL = (PROTOCOLS_DIR / "canonical.charter").read_text()
COMPOSITION = (PROTOCOLS_DIR / "composition.charter").read_text()
REFS = (PROTOCOLS_DIR / "refs.charter").read_text()

REVIEW = """\
roleType User
protocol Review {
  roles {
    requester: Agent;
    reviewer: User;
  }

  bindings {
    reviewId: UUID @key;
    subject: String;
    approved: Boolean;
  }

  messages {
    requester -> reviewer.Request {
      out reviewId;
      out subject;
    }

    reviewer -> requester.Decision {
      in reviewId;
      out approved;
    }
  }
}
"""


def _review(source: str = REVIEW):
    return compile_charter(source)["Review"]


# ── The form ─────────────────────────────────────────────────────────


def test_canonical_form_is_the_semantic_core_sorted():
    form = canonical_form(_review())
    assert form == {
        "form": FORM,
        "name": "Review",
        "roles": [
            {"name": "requester", "type": "Agent"},
            {"name": "reviewer", "type": "User"},
        ],
        "parameters": [
            {"name": "approved", "is": "out", "key": False, "type": {"kind": "scalar", "name": "Boolean"}},
            {"name": "reviewId", "is": "out", "key": True, "type": {"kind": "scalar", "name": "UUID"}},
            {"name": "subject", "is": "out", "key": False, "type": {"kind": "scalar", "name": "String"}},
        ],
        "messages": [
            {"name": "Decision", "sender": "reviewer", "receiver": "requester",
             "in": ["reviewId"], "out": ["approved"], "nil": []},
            {"name": "Request", "sender": "requester", "receiver": "reviewer",
             "in": [], "out": ["reviewId", "subject"], "nil": []},
        ],
        "roleTypes": [{"name": "User", "extends": "Agent"}],
    }


def test_hash_is_sha256_of_the_canonical_bytes():
    protocol = _review()
    digest = hashlib.sha256(canonical_bytes(protocol)).hexdigest()
    assert content_hash(protocol) == f"sha256:{digest}"


def test_canonical_json_is_rfc8785_shaped():
    assert canonical_json({"b": 1, "a": [True, None, "é\n"]}) == b'{"a":[true,null,"\xc3\xa9\\n"],"b":1}'
    with pytest.raises(TypeError, match="floats"):
        canonical_json({"x": 1.5})
    with pytest.raises(TypeError, match="members must be strings"):
        canonical_json({1: "x"})


# ── What does not change the identity ────────────────────────────────


def test_doc_comments_and_layout_do_not_change_the_hash():
    documented = REVIEW.replace(
        "    requester -> reviewer.Request {",
        "    /// Ask for a review of the subject.\n    requester -> reviewer.Request {",
    )
    squeezed = "\n".join(line.strip() for line in REVIEW.splitlines() if line.strip())
    assert content_hash(_review(documented)) == content_hash(_review())
    assert content_hash(_review(squeezed)) == content_hash(_review())
    # The instruction is in the compiled protocol, just not in its identity.
    assert _review(documented).messages[0].instruction == "Ask for a review of the subject."


def test_declaration_order_does_not_change_the_hash():
    reordered = """\
roleType User
protocol Review {
  roles {
    reviewer: User;
    requester: Agent;
  }

  bindings {
    approved: Boolean;
    subject: String;
    reviewId: UUID @key;
  }

  messages {
    reviewer -> requester.Decision {
      out approved;
      in reviewId;
    }

    requester -> reviewer.Request {
      out subject;
      out reviewId;
    }
  }
}
"""
    assert content_hash(_review(reordered)) == content_hash(_review())


def test_type_aliases_do_not_change_the_hash():
    aliased = "type ReviewId = UUID;\n\n" + REVIEW.replace("reviewId: UUID @key;", "reviewId: ReviewId @key;")
    assert content_hash(_review(aliased)) == content_hash(_review())


def test_a_narrower_role_type_is_another_protocol_and_its_body_is_metadata():
    """A role's declared type is part of the identity, so a type that narrows
    ``User`` gives another protocol.  A ``roleType`` body is metadata and is
    not part of it."""
    narrowed = REVIEW.replace("reviewer: User;", "reviewer: Approver;")
    bare = "roleType Approver extends User\n\n" + narrowed
    with_body = "roleType Approver extends User {\n  interactive: true;\n}\n\n" + narrowed
    assert content_hash(_review(bare)) != content_hash(_review())
    assert content_hash(_review(with_body)) == content_hash(_review(bare))


def test_a_printed_charter_has_the_identity_of_its_protocol():
    """A protocol printed to charter and compiled again has one identity."""
    from flint.ail import to_charter

    purchase = load_protocol_file(PROTOCOLS_DIR / "purchase.charter")
    [reprinted] = compile_charter(to_charter(purchase)).values()
    assert content_hash(reprinted) == content_hash(purchase)


# ── What does change it ──────────────────────────────────────────────


@pytest.mark.parametrize("edit", [
    pytest.param(("protocol Review {", "protocol Audit {"), id="protocol-name"),
    pytest.param(("reviewer: User;", "reviewer: Agent;"), id="role-type"),
    pytest.param(("subject: String;", "subject: URI;"), id="parameter-type"),
    pytest.param(("subject: String;", "subject: String?;"), id="optionality"),
    pytest.param(("subject: String;", "subject: String @role(requester);"), id="participant-role"),
    # a parameter comes with a message that produces it: one that no message produces is refused
    pytest.param(
        ("    approved: Boolean;\n  }\n\n  messages {\n    requester -> reviewer.Request {\n      out reviewId;\n",
         "    approved: Boolean;\n    note: String;\n  }\n\n  messages {\n    requester -> reviewer.Request {\n"
         "      out reviewId;\n      out note;\n"),
        id="added-parameter",
    ),
    pytest.param(("reviewer -> requester.Decision", "reviewer -> requester.Verdict"), id="message-name"),
    pytest.param(("      out subject;\n", "      out subject;\n      nil approved;\n"), id="added-nil"),
])
def test_semantic_edits_change_the_hash(edit: tuple[str, str]):
    old, new = edit
    assert old in REVIEW
    edited = REVIEW.replace(old, new)
    protocols = compile_charter(edited)
    [protocol] = protocols.values()
    assert content_hash(protocol) != content_hash(_review())


def test_adornment_swap_changes_the_hash():
    """``in`` and ``out`` of the same name are different protocols."""
    swapped = REVIEW.replace("      in reviewId;\n      out approved;", "      in reviewId;\n      in approved;")
    swapped = swapped.replace("      out subject;", "      out subject;\n      out approved;")
    [protocol] = compile_charter(swapped).values()
    assert content_hash(protocol) != content_hash(_review())


def test_composite_hashes_by_its_normalized_form():
    composite = compile_charter(COMPOSITION)["ReviewedCollection"]
    form = canonical_form(composite)
    assert any("." in m["name"] for m in form["messages"]), "namespaced names survive normalization"
    assert content_hash(composite) != content_hash(compile_charter(COMPOSITION)["Review"])


# ── Conformance vectors ──────────────────────────────────────────────


TRIAGE = """\
roleType User
type Decision = "approve" | "reject";

protocol Triage {
  roles {
    nurse: User;
    doctor: User;
  }

  bindings {
    caseId: UUID @key;
    priority: "low" | "normal" | "high";
    decision: Decision;
    note: ("short" | "long")?;
  }

  messages {
    nurse -> doctor.Present {
      out caseId;
      out priority;
    }

    doctor -> nurse.Decide {
      in caseId;
      out decision;
      out note;
    }
  }
}
"""


QUOTE = """\
protocol Quote {
  roles {
    buyer: Agent;
    seller: Agent;
  }

  bindings {
    quoteId: String @key;
    item: String;
    outcome: String;
    price: Decimal @private;
    refusal: String @private;
  }

  messages {
    buyer -> seller.Ask {
      out quoteId;
      out item;
    }

    seller -> buyer.Offer {
      in quoteId;
      out outcome;
      out price;
      nil refusal;
    }

    seller -> buyer.Decline {
      in quoteId;
      out outcome;
      out refusal;
      nil price;
    }
  }
}
"""


def _vector_sources() -> list[tuple[str, str, str]]:
    """``(vector id, charter source, protocol name)`` for every vector."""
    vectors: list[tuple[str, str, str]] = []
    for name in compile_charter(CANONICAL):
        vectors.append((f"canonical:{name}", CANONICAL, name))
    vectors.append(("refund:Refund", REFUND, "Refund"))
    for name in compile_charter(COMPOSITION):
        vectors.append((f"composition:{name}", COMPOSITION, name))
    vectors.append(("enum:Triage", TRIAGE, "Triage"))
    vectors.append(("refs:Submission", REFS, "Submission"))
    vectors.append(("private:Quote", QUOTE, "Quote"))
    return vectors


def test_private_is_in_the_form_only_when_set():
    """Appendix C: a parameter carries ``"private": true`` only when it is
    private, so a protocol without private parameters keeps its hash."""
    form = canonical_form(compile_charter(QUOTE)["Quote"])
    private = {p["name"]: p.get("private") for p in form["parameters"]}
    assert private == {"quoteId": None, "item": None, "outcome": None, "price": True, "refusal": True}
    public = QUOTE.replace(" @private", "")
    assert content_hash(compile_charter(public)["Quote"]) != content_hash(compile_charter(QUOTE)["Quote"])


def test_private_false_is_left_out_of_a_body_and_never_written():
    """One protocol has one body (decided on 2026-11-26): a mark that is
    false is left out, and a body that writes ``private: false`` is not the
    canonical form, so it is not read."""
    document = canonical_form(compile_charter(QUOTE)["Quote"])
    absent = protocol_from_body(document)
    assert absent.param_defs["item"].private is False
    assert all("private" not in p for p in document["parameters"] if p["name"] == "item")
    spelled = {
        **document,
        "parameters": [{**p, "private": False} if p["name"] == "item" else p for p in document["parameters"]],
    }
    with pytest.raises(ValueError, match="'parameters\\[\\d+\\].private' is written, and the canonical form leaves it out"):
        protocol_from_body(spelled)


def test_enumeration_order_is_part_of_the_identity():
    """Spec 6.9: the value list is declared meaning, so reordering it is a different protocol."""
    reordered = TRIAGE.replace('"low" | "normal" | "high"', '"high" | "normal" | "low"')
    assert content_hash(compile_charter(reordered)["Triage"]) != content_hash(compile_charter(TRIAGE)["Triage"])
    form = canonical_form(compile_charter(TRIAGE)["Triage"])
    priority = next(p for p in form["parameters"] if p["name"] == "priority")
    assert priority["type"] == {"kind": "enum", "values": ["low", "normal", "high"]}


def test_reference_types_are_canonical_by_what_they_refer_to():
    """Appendix C: ``Ref<K>`` is ``{"kind":"ref","of":K}``, built-in or declared kind alike."""
    form = canonical_form(compile_charter(REFS)["Submission"])
    types = {p["name"]: p["type"] for p in form["parameters"]}
    assert types["manuscript"] == {"kind": "ref", "of": "Document"}
    assert types["assignee"] == {"kind": "ref", "of": "Reviewer"}
    assert types["report"] == {"kind": "optional", "inner": {"kind": "ref", "of": "Document"}}
    relabelled = REFS.replace("kind Reviewer;", "kind Referee;").replace(
        "assignee: Ref<Reviewer>;", "assignee: Ref<Referee>;",
    )
    assert content_hash(compile_charter(relabelled)["Submission"]) != content_hash(compile_charter(REFS)["Submission"])


def test_declared_kinds_are_part_of_the_identity():
    """Appendix C: the protocol document lists its declared kinds, sorted, and
    only when it has any, so a protocol without them hashes as before."""
    submission = compile_charter(REFS)["Submission"]
    assert canonical_form(submission)["kinds"] == ["Document", "Reviewer"]
    assert "kinds" not in canonical_form(_review())
    # A declaration the protocol does not use is not part of it.
    padded = "kind Unused;\n" + REFS
    assert content_hash(compile_charter(padded)["Submission"]) == content_hash(submission)
    # Two kinds in either declaration order are one identity.
    two = REFS.replace("kind Reviewer;", "kind Reviewer;\nkind Editor;").replace(
        "report: Ref<Document>?;", "report: Ref<Document>?;\n    editor: Ref<Editor>?;",
    ).replace("out report;", "out report;\n      out editor;")
    swapped = two.replace("kind Reviewer;\nkind Editor;", "kind Editor;\nkind Reviewer;")
    assert canonical_form(compile_charter(two)["Submission"])["kinds"] == ["Document", "Editor", "Reviewer"]
    assert content_hash(compile_charter(two)["Submission"]) == content_hash(compile_charter(swapped)["Submission"])


def build_vectors() -> dict:
    entries = []
    for vector_id, source, name in _vector_sources():
        protocol = compile_charter(source)[name]
        entries.append({
            "id": vector_id,
            "source": source,
            "protocol": name,
            "canonical": canonical_bytes(protocol).decode("utf-8"),
            "hash": content_hash(protocol),
        })
    return {"form": FORM, "vectors": entries}


def test_vectors_match():
    """The checked-in vectors are what this implementation produces.

    A failure here means the canonical form changed.  If that was the
    intent, bump ``FORM`` and regenerate; if not, the change is a bug.
    """
    recorded = json.loads(VECTORS_PATH.read_text())
    assert recorded["form"] == FORM
    assert recorded == build_vectors()


def test_vectors_verify_from_their_canonical_text():
    """A foreign implementation needs only ``canonical`` to check ``hash``."""
    for entry in json.loads(VECTORS_PATH.read_text())["vectors"]:
        digest = hashlib.sha256(entry["canonical"].encode("utf-8")).hexdigest()
        assert entry["hash"] == f"sha256:{digest}", entry["id"]
        # and the canonical text is itself in canonical form
        assert canonical_json(json.loads(entry["canonical"])).decode() == entry["canonical"], entry["id"]


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/bspl/test_identity.py --write")
    VECTORS_PATH.parent.mkdir(exist_ok=True)
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {VECTORS_PATH}")


# -- the writers of canonical JSON, each as its own algorithm ---------------------------------------------


def test_a_string_is_written_with_the_escapes_of_rfc_8785_and_no_other():
    """Section 3.2.2.2: ``"`` and ``\\`` after a ``\\``; five two-character
    escapes; every other character below U+0020 as ``\\u00xx`` in lower case;
    everything else as it is."""
    from flint.model.identity import string_text

    assert string_text('a"b\\c') == '"a\\"b\\\\c"'
    assert string_text("\b\t\n\f\r") == '"\\b\\t\\n\\f\\r"'
    assert string_text("\x00\x0b\x1f") == '"\\u0000\\u000b\\u001f"'
    assert string_text("/ \x7f   é \U0001F600") == '"/ \x7f   é \U0001F600"'
    for code in range(0x20):
        assert string_text(chr(code)) == json.dumps(chr(code)), code


def test_half_of_a_surrogate_pair_is_not_written():
    with pytest.raises(ValueError):
        canonical_json("\ud800")


@pytest.mark.parametrize(("value", "digits", "point"), [
    (1500.0, "15", 4), (1.5, "15", 1), (0.001, "1", -2), (1e22, "1", 23), (1.5e-07, "15", -6),
    (123456789.0, "123456789", 9), (5e-324, "5", -323), (0.1, "1", 0),
])
def test_the_shortest_digits_of_a_double(value, digits, point):
    from flint.model.identity import shortest_digits

    assert shortest_digits(value) == (digits, point)


@pytest.mark.parametrize(("value", "normal"), [
    ("2026-11-04T09:30:00Z", "2026-11-04T09:30:00.000000Z"),
    ("2026-11-04T09:30:00.25+00:00", "2026-11-04T09:30:00.250000Z"),
    ("2026-11-04T09:30:00.1234560000Z", "2026-11-04T09:30:00.123456Z"),
    ("2026-11-04T00:30:00+01:00", "2026-11-03T23:30:00.000000Z"),
    ("2026-11-04T23:30:00-01:00", "2026-11-05T00:30:00.000000Z"),
    ("2024-03-01T00:30:00+01:00", "2024-02-29T23:30:00.000000Z"),
    ("2023-03-01T00:30:00+01:00", "2023-02-28T23:30:00.000000Z"),
    ("1900-03-01T00:00:00+00:01", "1900-02-28T23:59:00.000000Z"),
    ("2000-03-01T00:00:00+00:01", "2000-02-29T23:59:00.000000Z"),
    ("2026-12-31T23:59:59-00:01", "2027-01-01T00:00:59.000000Z"),
    ("2027-01-01T00:00:00+00:01", "2026-12-31T23:59:00.000000Z"),
    ("0002-01-01T00:00:00+23:59", "0001-12-31T00:01:00.000000Z"),
    ("9998-12-31T23:59:59-23:59", "9999-01-01T23:58:59.000000Z"),
], ids=["no fraction", "a short fraction", "zeros past the sixth digit", "back over midnight", "on over midnight",
        "back into a leap day", "back into February of a common year", "1900 is no leap year", "2000 is a leap year",
        "on over the end of a year", "back over the start of a year", "the first year", "the last year"])
def test_a_datetime_is_written_in_utc_by_the_stated_steps(value, normal):
    from flint.model.identity import normalize_datetime

    assert normalize_datetime(value) == normal


@pytest.mark.parametrize(("value", "normal"), [
    ("007.50", "7.5"), ("-0.0", "0"), ("000", "0"), ("-00.0100", "-0.01"), ("10", "10"), ("100.00", "100"),
    (9.99, "9.99"), (1e22, "10000000000000000000000"), (1e-7, "0.0000001"), (-0.0, "0"), (-12, "-12"), (2.5e-3, "0.0025"),
])
def test_a_decimal_is_normalised_as_text(value, normal):
    from flint.model.identity import normalize_decimal

    assert normalize_decimal(value) == normal


# -- the one order of names: by UTF-16 code units, as RFC 8785 has it (section 3.2.3) ---------------------

PRIVATE = ""          # one code unit, E000
ASTRAL = "\U00010000"       # two code units, D800 DC00: before E000 by code unit, after it by code point


def test_names_are_ordered_by_utf_16_code_units():
    from flint.model.identity import code_units, sorted_names

    assert sorted([PRIVATE, ASTRAL]) == [PRIVATE, ASTRAL]                  # Python's own order, by code point
    assert sorted_names([PRIVATE, ASTRAL]) == [ASTRAL, PRIVATE]            # the order of names
    assert code_units(ASTRAL) == b"\xd8\x00\xdc\x00" and code_units(PRIVATE) == b"\xe0\x00"
    plain = ["id", "Item", "größe", "naïve", "数量", "z", "_x", "Ω", "item2", "", "it", "item"]
    assert sorted_names(plain) == sorted(plain)                            # the two orders agree on such names
    assert sorted_names(["ab", "a", ""]) == ["", "a", "ab"]                # the shorter first
    assert sorted_names(["\ud800", "", "퟿"]) == ["퟿", "\ud800", ""]   # half a pair has a place


def test_canonical_json_sorts_the_members_of_an_object_as_rfc_8785_does():
    """The example of RFC 8785, section 3.2.3: the names sort by code unit,
    so the one with a character above U+FFFF comes before U+FB33."""
    document = {"€": "Euro Sign", "\r": "Carriage Return", "דּ": "Hebrew Letter Dalet With Dagesh", "1": "One",
                "\U0001F600": "Emoji: Grinning Face", "\u0080": "Control", "ö": "Latin Small Letter O With Diaeresis"}
    written = json.loads(canonical_json(document))
    assert list(written) == ["\r", "1", "\u0080", "ö", "€", "\U0001F600", "דּ"]
    assert canonical_json({PRIVATE: 1, ASTRAL: 2}) == '{"\U00010000":2,"":1}'.encode("utf-8")


def test_the_canonical_form_lists_names_in_that_order():
    body = {
        "form": FORM, "name": "P",
        "roles": [{"name": "a", "type": "Agent"}, {"name": "b", "type": "Agent"}],
        "parameters": [
            {"name": "id", "is": "out", "key": True, "type": {"kind": "scalar", "name": "String"}},
            {"name": ASTRAL, "is": "out", "key": False, "type": {"kind": "scalar", "name": "String"}},
            {"name": PRIVATE, "is": "out", "key": False, "type": {"kind": "scalar", "name": "String"}},
        ],
        "messages": [{"name": "M", "sender": "a", "receiver": "b", "in": [], "out": ["id", ASTRAL, PRIVATE], "nil": []}],
    }
    protocol = protocol_from_body(body)
    assert canonical_form(protocol) == body
    # the order of code points, which Python's own sort gives, is not the canonical form
    body["parameters"][1], body["parameters"][2] = body["parameters"][2], body["parameters"][1]
    with pytest.raises(ValueError, match="the body is not the canonical form of protocol 'P': it differs at 'parameters\\[1\\].name'"):
        protocol_from_body(body)


def test_a_name_with_half_a_surrogate_pair_is_refused_in_words():
    """It used to fail with an encoding error of Python's when the hash was
    taken.  Now the canonical writer refuses it, and so the reader does."""
    with pytest.raises(ValueError, match="a string that holds half of a surrogate pair has no canonical JSON"):
        canonical_json({"name": "\ud800"})
    string = {"kind": "scalar", "name": "String"}
    body = {
        "form": FORM, "name": "P", "roles": [{"name": "a", "type": "Agent"}, {"name": "b", "type": "Agent"}],
        "parameters": [{"name": "id", "is": "out", "key": True, "type": string}, {"name": "\ud800", "is": "out", "key": False, "type": string}],
        "messages": [{"name": "M", "sender": "a", "receiver": "b", "in": [], "out": ["id", "\ud800"], "nil": []}],
    }
    with pytest.raises(ValueError, match="half of a surrogate pair") as refused:
        content_hash(protocol_from_body(body))
    assert not isinstance(refused.value, UnicodeError)
