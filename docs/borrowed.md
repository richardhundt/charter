# Borrowed from Flint

Copied on 2026-11-24 from the Flint platform checkout (`/Users/richard/Projects/flint-platform`) at commit `0e5660f7`. Principle 10: borrowed code is copied, never imported, and cut down to what the language needs. **Nothing is cut yet.** This note says what was copied, what was changed in the copies, and how the copy was checked.

## What was copied

| Here | From, in the Flint checkout | What |
|---|---|---|
| `src/spall/` | `packages/flint-wire/src/flint/wire/` | the whole package: 29 files, 10,354 lines |
| `tests/wire/*.py` | `tests/wire/*.py` | 25 of its 27 test files |
| `tests/wire/vectors/`, `tests/wire/protocols/`, `tests/wire/fixtures/` | the same paths | 21 vector files, 11 protocols, 3 fixtures |
| `tests/conformance/fixtures/*.charter` | the same path | 12 charter files the tests read |
| `tests/bspl/protocols/` | the same path | 13 protocol files the tests and scripts read |
| `specs/bounded-dev.bspl.yaml` | the same path | one protocol a test reads |
| `docs/theory/key_shapes_proofs.md` | the same path | the proofs for key shapes; a test reads it |
| `experiments/history_lookups.py` | `experiments/key_shapes/` | a script another script imports |

Left out: `tests/wire/test_package_wire.py` (it tests Flint's packaging) and `tests/wire/test_check_decoder.py` (it tests a Flint script).

The test paths mirror Flint's so that the tests find their files with no change to their logic.

## What was changed in the copies

Mechanical changes only:

- `flint.wire` became `spall`: in imports, in cross-references inside docstrings, and in the description strings of the vector files. The generators write those strings and a test compares them, so both had to change together. No value in any vector was changed.
- In the tests, the path `packages/flint-wire/src/flint/wire/` became `src/spall/`.
- In the experiment scripts: the imports, the repository root (`parents[2]` became `parents[1]`), and `experiments/key_shapes` became `experiments`.

No runtime string in the package mentioned Flint. What still does, to be dealt with when the code is cut: docstrings cite Flint's decision records, the rule numbers of Flint's specification (`R-…`) and its Rust twin (`flint_wire::…`).

## Dependencies the copy brings

`pydantic`, `parsita`, `jsonschema`, `pyyaml`, and `pytest` for the tests. By the metadata of the 18 packages installed in this repository's `_venv`, these and what they pull in are MIT, BSD, Apache-2.0-or-BSD, or PSF licensed; none is GPL. `parsita` pulls in `returns` (BSD-3-Clause). The versions installed are the ones Flint's environment had on the day of the copy.

| Dependency | Used by |
|---|---|
| `pydantic` | `models.py`, `integrity.py`, `loader.py`, `charter/compiler.py` |
| `parsita` | `charter/grammar.py` |
| `jsonschema` | `schema.py` |
| `pyyaml` | `loader.py` |

## How the copy was checked

On 2026-11-24, twice: first with Flint's Python 3.13 interpreter pointed at this repository's `src`, then with this repository's own `_venv`, in which no `flint` package exists. Both gave the same results:

- The package imports without loading any `flint` module.
- The copied tests, without the six marked slow: 3,222 passed, none failed, in about three and a half minutes. The six slow tests were not run.
- The twelve experiment scripts, one at a time: all pass, with the same output in both environments. Four give byte-identical output to their runs in the Flint checkout; the other eight give the same counts.

To repeat it, from the repository root, one run at a time:

```sh
_venv/bin/python -B -m pytest tests -q -m "not slow" -p no:cacheprovider
```

## What has been cut

The copy as it came is commit `c286486`. Each cut below is checked the same way as the copy: the tests without the slow ones, then the twelve experiment scripts.

| Cut | What went | Why | What replaced it |
|---|---|---|---|
| Flint's runtime lookups | In `history.py`, the index over a role's stored rows and the questions asked of it (`Rows`, `lookup_blockers`, `enabled_by_keys`, `named_candidate`, `select`, `is_stuck`, `view`, `refusal_words`): 455 lines. In `models.py`, the classes only they used: 93 lines. Their test, generator and vector file. | They serve Flint's runtime over a store. Nothing else in the package used them. Spall's engine works on a state of seed, values and slots. | Nothing. |
| The YAML form of a protocol | `loader.py` and the `pyyaml` dependency. Nine YAML fixtures, seven of them unused. | Richard, 2026-11-24: one syntax, the charter; the protocol stays as a JSON document, and that document is the canonical form. | `document.py`: `protocol_from_document` reads the canonical form of `identity.canonical_form` back into the model, the inverse of that function; `load_protocol_document` reads it from JSON text and refuses a member written twice. `tests/wire/test_document.py` checks it: every protocol in the copied charter files reads back to the same hash. |
| The older `(type, format)` view of a parameter's type | In `models.py`: the conversion of the keys `type` and `format` on input (`param_type_from_legacy`, a validator), the same pair as read-only properties (`ParameterDefinition.type`, `.format`, `lower_param_type`), and their tables: 80 lines. In the tests: the tests of that view, 17 of them. | It served callers that predate the declared type. The compiler and the document reader both give the model the declared type, and nothing in the package read the properties. | The parameter model now refuses a member it does not have, so a stray `type` fails instead of being read as `String`. Tests that spelled a type with the old keys spell the declared type. |

Checked on 2026-11-24 with this repository's own `_venv`:

| After | Tests, without the six slow ones | The twelve scripts | Lines in `src/spall` |
|---|---|---|---|
| the copy | 3,222 passed | all pass | 10,354 |
| the first cut | 3,129 passed (93 went with the lookups) | same output | 9,806 |
| the second cut | 3,187 passed (58 new, for the document reader) | same output | 9,829 |
| role types and the form's name (a change, described below) | 3,216 passed (29 new, for the role-type rules) | same output | 9,880 |
| Flint's front-end tests brought in (described below) | 3,470 passed: 247 of them, and 7 more round trips of the document reader over the charters that came with them | same output | 9,880 |
| the third cut: the older `(type, format)` view | 3,454 passed (17 went with the view, 1 new for the refusal) | same output | 9,787 |

What the YAML cut changed in the tests, with no expected result changed:

- The two YAML fixtures the tests used, `negotiation` and `bounded-dev`, are now charters, written by the borrowed printer and checked to compile to the same model and hash.
- Four tests handed the model a protocol as a YAML document, to check that the model itself refuses what the compiler refuses. They now hand it the canonical document. Where YAML refused a mapping key written twice, the document carries two entries of one name and the model refuses that, in the model's words.
- Two vector files were regenerated (`nilable.json`, `private_production.json`): their documents are now JSON objects in the canonical form and four case names changed from `loader-…` to `document-…`. Every expected result in them is the same as before. In `decimal_digits.json` the YAML template went and one member was renamed. In `report.json` two fixture paths changed.

## What has been changed, as distinct from cut

**Role types and the form's name** (Richard's decisions of 2026-11-24, in `founding.md`). In Flint a role's type was one of four built-in dispatch types, and a declared type compiled to its built-in base. Here:

- `Agent` is the one built-in role type and the top one. `User`, `Logic` and `Service` are not known to the compiler; a charter or a library declares them.
- `roleType Human` declares a type under `Agent`; `extends Agent` may be left out, and so may the body.
- A role's type is a name in the model (`RoleDefinition.type`), and the protocol lists the declared types its roles name, each with the type it extends (`Protocol.role_types`). The model checks they line up.
- The canonical form carries each role's type by name and lists those declared types as `roleTypes`, only when there are any. A declaration no role uses is not part of it.
- The form is `spall.protocol/1`. Every protocol hash therefore differs from Flint's.
- The compiler takes no list of role types.

What it changed in the copied tests: every charter that named `User`, `Logic` or `Service` now declares it with a bare `roleType` line (22 charter files, 5 test files, 4 hand-kept vector files); protocol hashes were regenerated or recomputed; and five expected error positions moved down one line because of the added line. `tests/wire/test_role_types.py` holds the new rules.

Not changed: a role type's metadata (`roleType Reviewer { interactive: true; }`) is still parsed and dropped, as in Flint.

## Flint's tests of the front end: missed in the copy, then brought in

The founding note's list of what to borrow named `tests/wire` and the fixture protocols. Flint also has `tests/bspl/`: eleven test files, about 3,000 lines, for the charter grammar, compiler and printer, the canonical form, the model, parameter types, references, the schema and the verifier's structural checks. They were not part of the copy. That was found on 2026-11-24, after the two cuts and the role-type change had been made without them.

- **Baseline.** Against the uncut copy (`c286486`, in a scratch worktree, with Flint's interpreter because they need YAML): all 288 pass.
- **Brought in the same day**, from Flint `0e5660f7`, into `tests/bspl/`, and adapted to the tree as it is: ten of the eleven files, with their vector file. 247 tests pass.

What the adaptation changed:

| Change | Why |
|---|---|
| The seven YAML fixtures these tests load are charters again, printed by the uncut code from the YAML and checked there to be the same protocol | one syntax |
| `refund.bspl.yaml` is not converted: `refund.charter` is the same protocol with doc comments, and the tests use it | one syntax |
| Roles built directly in tests are `Agent`, where the type played no part | the four built-ins went |
| Tests of role types now expect a declared type to keep its name, and a narrower type to be another protocol | the role-type decision; in Flint a declared type hashed as its built-in base |
| Two tests that fed the model a YAML document feed it the canonical document | the document is the canonical form |
| Charters written inline declare `User`, `Logic` and `Service` where they name them | the four built-ins went |
| `vectors/content_hash.json` regenerated | the form's name and the role types changed every hash |

What was left out, 41 tests in all:

- `test_loader.py`, the YAML loader's own test. Its three tests of rules of the model (a message without a key, a key adorned `nil`, a message whose only key is `out`) are covered by `tests/wire/test_protocol_rules.py` and by every protocol that opens with `out` on its key.
- The test that parsed every charter example in Flint's specification document, which is not borrowed.
- The round trip of each YAML fixture through the printer. The round trip of every charter fixture stays, and now includes the converted ones.
- The tests of `RoleBindings`, cut with the runtime lookups, and the test that compared the YAML and charter forms of `Refund`.

One thing these tests showed was still in the code with nothing reaching it but a direct call: the model accepted the older `type` and `format` keys for a parameter and converted them. The YAML form was the only way a protocol arrived with those keys. It is the third cut, in the table above.

## Not borrowed yet

- The other theory notes the founding note lists (sibling bounds, verifying by constraints, the notes the answers link to).
- Flint's notes on the LoST and BSPL papers (`lost_paper.md`, `bspl.md`) are **not copied and will not be**. They read as the papers' text. Richard, 2026-11-24: "we won't be re-publishing them in any modified state. Originals might be okay, I'm not sure, but if uncertain then just leave it out and reference." So Spall cites the papers and quotes a sentence where a rule rests on one:
  - Munindar P. Singh, "Information-Driven Interaction-Oriented Programming: BSPL, the Blindingly Simple Protocol Language".
  - Munindar P. Singh, "LoST: Local State Transfer: An Architectural Style for the Distributed Enactment of Business Protocols".
  - Munindar P. Singh, "Semantics and Verification of Information-Based Protocols", AAMAS 2012.

  Titles and author are as Flint's notes give them. The venue and year of the first two are still to be confirmed against the papers. The proof reader's answers and some borrowed docstrings link to `lost_paper.md` and `bspl.md`; those links do not resolve here and are to become citations.
- Flint's specification draft, which the Spall specification will restrict.
- The Rust twin.
