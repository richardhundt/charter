# Borrowed from Flint

**Names changed on 2026-11-26.** In this note "Flint" means the platform that the code was copied from, and "Spall" and `src/spall/…` mean what is now Flint, under `src/flint/…`. The table of old and new names is at the head of `founding.md`. The text below is left as it was written; the last rows of the tables use the new names.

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

Three of the four are gone since: `pyyaml` with the YAML form, `pydantic`, and `jsonschema` (see "What has been cut"). `parsita`, for the charter grammar, was the last; it is gone since 2026-11-27, when the parser was written by hand from Appendix B of the specification. The package now needs nothing but the standard library. `jsonschema` is a dependency of the tests only.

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
| The scalar `Text` | The name, from the model's list of scalars; six uses in two charters (`types.charter`, `bounded-dev.charter`) and sixteen in the charters written inside `vectors/rounds.json` now say `String`. | Richard, 2026-11-24: "Yes, drop Text". It validated exactly as `String` does, gave another hash and did not compose with `String`. | Nothing: `String` is the one name. A charter or a document that names `Text` is refused as naming an unknown type (three tests: the charter, the model, the document). |
| The string that names an enactment | `enactment_id.py` (the id `Purchase:ID=order-123` written over the entry keys, and its reader), its nine tests and its vector; the error `MissingKey`, which only it raised. | Richard, 2026-11-24: the string form is out of the specification. One state document is one enactment, and the engine never looks one up by name. | Nothing. `entry_keys` in `history.py` stays: it defines what one enactment is. |
| A vector nothing read | `tests/wire/vectors/transaction_ids.json`: Flint's vector for transaction ids and the signed envelope, read there by the control plane and here by no test. | A defect of the borrow, found on 2026-11-24. Its charter source was edited twice here (role types, references) and the hash recorded in it was never updated; no test noticed. Signing is an adapter's job. | Nothing. |
| The dependency `pydantic` | The 14 model classes as its models, their validators, the reading of a parameter's type by its adapter, and the dependency with the three packages it pulls in (6.4 MB installed, one a compiled extension). Its serialization was never used by the source. | Richard, 2026-11-24: "Yeah, remove it." Its default conversion of values made the body reader accept `"key": 1`, `"key": "yes"` and `"private": "no"` with the same hash, so two implementations could disagree on whether a document is valid. | Frozen dataclasses of the standard library, each checking the type of every field with no conversion; the rules of a protocol in `Protocol` as before; `_type` in `document.py` reads a parameter's type by its kind, each kind with exactly its members. A refusal is a `ValueError`. `tests/support.py` goes between the classes and plain dicts for the tests that change one member of a well-formed protocol. |
| The dependency `jsonschema` | In `schema.py`: the validator built from each published schema, and acceptance of a message's values through it, with the validator's own words in a refusal. | Richard, 2026-11-25: remove it, on the condition that no JSON Schema validator is written in its place. It brought a second compiled extension. | `type_refusal`: a value checked against its declared type directly, one case for each kind of type, saying the place in the value and the reason in this package's words. The schemas are still published. `tests/support.py` keeps a JSON Schema validator for the tests, which hold each published schema to the check on every value they try. |
| Extension blocks in a charter | In the grammar: the `constraints { … }` and `project … { … }` blocks, which were kept as raw text. In the syntax tree: `ExtensionBlock`. In the compiler: the flag `allow_extensions` and the error `UnsupportedExtension`. About 45 lines. | Richard, 2026-11-26: "Yes, leave both out" (Flint's constraints and graph projection are not part of the language). A flag that lets a block through is a mode. | Nothing. A charter that has such a block does not parse; a test holds that for each block. |
| Three structural checks of the borrowed verifier | In `verify.py`: `safety:key_completeness` (a key that no message binds `out`), `completeness:parameter_coverage` (a parameter that no message binds `out` or `nil`) and `completeness:private_production` (a private parameter that no message binds `out`): 70 lines. In the engine: the branch of 2026-11-25 for a value that no message produces. | Richard, 2026-11-26: "Yes, refuse both". The model now refuses a protocol with fewer than two roles or with no message (BSPL L₁), and a parameter that is not `@external` and that no message adorns `out` (BSPL §3.3), so none of the three checks can find anything and the engine is never handed such a protocol. | The model's two checks (`Protocol._check_rules`), and one check in the compiler for every binding that is not `@external`, with the error `UnproducedBinding` at the binding's place (it replaces the compiler's check for a private binding alone). |

Checked on 2026-11-24 with this repository's own `_venv`:

| After | Tests, without the six slow ones | The twelve scripts | Lines in `src/spall` |
|---|---|---|---|
| the copy | 3,222 passed | all pass | 10,354 |
| the first cut | 3,129 passed (93 went with the lookups) | same output | 9,806 |
| the second cut | 3,187 passed (58 new, for the document reader) | same output | 9,829 |
| role types and the form's name (a change, described below) | 3,216 passed (29 new, for the role-type rules) | same output | 9,880 |
| Flint's front-end tests brought in (described below) | 3,470 passed: 247 of them, and 7 more round trips of the document reader over the charters that came with them | same output | 9,880 |
| the third cut: the older `(type, format)` view | 3,454 passed (17 went with the view, 1 new for the refusal) | same output | 9,787 |
| references as URIs with declared kinds (a change, described below) | 3,416 passed | same output | 9,524 |
| `Text` dropped | 3,416 passed (2 new for the refusal; the tests that run once for each scalar have one case fewer) | same output | 9,522 |
| the enactment id string cut, and the unread vector removed | 3,336 passed (80 went with the module's tests) | same output | 9,392 |
| the protocol document as a head and a body (a change, described below) | 3,373 passed (37 new) | same output | 9,552 |
| safety on one line added (not borrowed; described below) | 3,395 passed (22 new) | same output | 9,681 |
| the third check, exposed pairs, added (described below) | 3,498 passed (103 new) | same output | 9,783 |
| `pydantic` removed | 3,527 passed (29 new, for members of the wrong JSON type) | same output | 9,903 |
| `jsonschema` removed from the package; a value is checked against its type directly | 3,583 passed (55 new; one more since, for `StopAbove`) | same output | 9,964 |
| equality of values defined and used by the rules (a change, described below) | 3,638 passed (55 new) | same output | 10,034 |
| a string literal read as a JSON string | 3,665 passed (26 new for strings, 1 for `StarterFiles`) | the five run pass | 10,048 |
| the engine added: `decide`, `apply`, `step` (not borrowed; described below) | 3,746 passed (81 new) | two rerun, pass; nothing they read changed | 10,377 |
| the engine's two queries added: `enabled`, `done` | 3,749 passed (3 new tests; the walk now also compares both queries) | not rerun | 10,523 |
| the verdict, verdicts in the head, and the loader added | 3,818 passed (69 new) | not rerun | 10,725 |
| the returns desk ported as an example (no source changed) | 3,842 passed (24 new) | not rerun | 10,725 |
| a `Decimal(p, s)` is kept with exactly its declared places | 3,847 passed (5 new) | not rerun | 10,743 |
| the returns desk's amount declared `Decimal(12, 2)` (example files only) | the example's 25 tests pass (1 new); the full suite not rerun, no source or other test changed | not rerun | 10,743 |
| `enabled` carries the message schema; a transaction's `out` holds minted keys; `transaction_schema` added | 3,857 passed (9 new) | not rerun | 10,809 |
| the schema and the union moved out of the engine into `spall.adapters.schemas`; the engine names what to supply | 3,907 passed (50 more: the adapter's 52, the engine's two fewer) | not rerun | 10,871 |
| the returns desk's `Approve` and `Reject` declare what they read (example files only) | the example's 29 tests and the adapter's 52 pass; the full suite not rerun, no source or other test changed | not rerun | 10,871 |
| the forms name their protocol; message templates; `fill`; a mismatch is refused | 3,912 passed (5 more: three in the engine, two in the returns desk) | not rerun | 10,944 |
| a first driver, with five mappers for the returns desk | 3,931 passed (19 new) | not rerun | 11,083 |
| declared annotations passed through, and `@personal` | 3,965 passed (34 new) | not rerun | 11,293 |
| the mailroom example; the sealed-value experiment; the package's description corrected | 3,972 passed (7 new) | all rerun: the twelve as on 2026-11-24, the five later ones without error; the six slow tests pass | 11,300 |
| the fifth answer copied in with its four scripts; the engine no longer raises on a value no message produces | 3,973 passed (1 new) | the four new scripts and the sealed-value experiment run, without error | 11,302 |
| extension blocks cut; the model refuses fewer than two roles, no message, and a parameter that no message produces; three verifier checks and the engine's branch for such a value cut | 3,976 passed | all 25 rerun: the twelve as on 2026-11-24, the others without error, two of the proof reader's scripts changed in one place each; the six slow tests pass | 11,201 |
| renamed: the package `spall` is the namespace `flint` with seven packages (`model`, `document`, `engine`, `verifier`, `ail`, `adapters`, `driver`) and no module at the top; the form name is `flint.protocol/1` and the verifier's `flint-reference/0.1`, so every hash changed; the function that reads either a charter or a document moved to `flint.ail`, so `flint.document` imports nothing of the language | 3,976 passed (the full run gave 3,974 and two failures, both tests that read a module's import lines; restated, they pass) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,162 |
| thirteen defects of the portability review fixed and two in part (`docs/portability-review.md`): form checks in `apply` and `fill`; the model refuses repeated fields and values, a `nil` parameter and a number that JSON cannot write; the document reader checks names, refuses a member written as `null` and has a loader from text; the language front end reads a literal by its kind, gives every refusal a code and a place, and takes strict JSON as an annotation's argument; the driver checks its mappers at the call | 4,014 passed (38 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,265 |
| the wrong sentences of the portability review in the engine, the model and the document (30 of 32; `docs/portability-review.md`): plain loops and named functions; the canonical writers as algorithms; no reference to the platform; removed as uncalled: `flint.model.errors`, `JsonType`, `role_defs`, `visible_params`, `normalize_values`, `is_normalized_decimal`, `DECIMAL_PATTERN`, `is_content_hash`, `short_hash`, `canonical_timestamp`; `validate_out_values` and `accepts` moved to the tests' support module; `load_protocol_document` is `read_text` | 4,047 passed (39 new, 6 removed with what they tested) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,608 |
| a problem is data (Richard, 2026-11-26): `{"problem": kind, "at": place}` with five kinds and the place as a list of steps; the check of a value is `type_problem`; `malformed` and a refused seed (`InvalidSeed`) carry problems in this form; `describe_type` moved from the model to the language's printer; new: `flint.adapters.texts`, which writes a sentence for a problem | 4,095 passed (48 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,787 |
| every list in an answer of the engine in one stated order, by name (Richard, 2026-11-26): templates, `supply`, reasons, problems, collisions; the fields of a record in the value check; the `required` lists of the published schemas (`message_schemas.json`: eight lists reordered, nothing else changed) | 4,102 passed (7 new) | all 25 rerun without error, the twelve as on 2026-11-24, after one list of reasons was put in the new order in each of two of the proof reader's scripts; the six slow tests pass | 11,826 |
| the order of names is that of RFC 8785, by UTF-16 code units (Richard, 2026-11-26): `sorted_names` compares by code units, for the canonical form, canonical JSON and the engine's lists; no existing hash changed | 4,106 passed (4 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,844 |
| one protocol has one body (Richard, 2026-11-26): the document reader refuses a body that is not exactly the canonical form of the protocol it describes, with the first place where it differs; half of a surrogate pair is refused in words by the canonical writer | 4,115 passed (9 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,892 |
| what a name is (Richard, 2026-11-26; `PRO-4`): one or more parts joined by single dots, each a letter, then letters, digits and `_`; the model checks the name of a protocol, a role, a role type, a parameter, a message, a kind and a record field | 4,198 passed (83 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,935 |
| the engine says "record" where it said "state" (Richard, 2026-11-26): `initial_record`, the member `record` of `step`'s answer, the argument of each function, the refusal texts; "line" in its explanations is "record" or "enactment"; no rule and no form of a record changed | 4,198 passed (none new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,933 |
| the type that has fields is a struct (Richard, 2026-11-26; built into 2026-11-27): `StructType`, `StructField`, `"kind": "struct"` in the canonical form, so the hash of each protocol that has such a type changed | 4,198 passed (none new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,933 |
| an accepted outcome holds the completed message directly (Richard, 2026-11-27): `{"outcome": "accepted", "message": name, "keys", "in", "out"}`; `message` is a name in every form of the engine | 4,198 passed (none new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,936 |
| a type says which type it is under `type` (Richard, 2026-11-27): `{"type": "struct", "fields": [...]}` where it was `"kind"`; the hash of every protocol changed; a type with no `type` is refused, the earlier form included | 4,199 passed (1 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 11,938 |
| a refusal of a protocol document names a rule (Richard, 2026-11-27; `CONF-7`): the loader answers `{"document": "accepted"}` or `{"document": "refused", "rules": [...]}`; each check in the model, the document reader and the loader states its rule; a check whose section is not written names `CONF-1`; 36 vectors in `tests/wire/vectors/refusals.json` | 4,278 passed (79 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 12,019 |
| a compiler's refusal names rules in place of its codes (Richard, 2026-11-27; `CONF-8`, `CONF-9`): `{"charter": "refused", "rules": [...]}`; a fault in a protocol has the name the loader gives it; text that is not a charter names `CONF-8`; 36 vectors in `tests/wire/vectors/charter_refusals.json` | 4,355 passed (77 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 12,066 |
| every JSON number in a value is an IEEE 754 double (Richard, 2026-11-27; the number model of RFC 8785): read, checked, compared and held as one; canonical JSON writes any number; the float type that carried a mark and the host's decimal type as a value are gone; vectors in `tests/wire/vectors/numbers.json` | 4,420 passed (65 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 12,117 |
| a `Decimal` is always a string (Richard, 2026-11-27): a JSON number is refused for it, with or without declared digits; the published schema of a `Decimal` is a string with its pattern | 4,423 passed (3 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 12,081 |
| the `keys { }` block and `@fresh` are not part of the language (Richard, 2026-11-27): a charter with a `keys` block does not parse; `@fresh` is refused unless the charter declares it as its own annotation | 4,427 passed (4 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 12,064 |
| the form of a verdict lives with the protocol document (Richard, 2026-11-27): `flint.document.verdict`; the document reader and the loader load nothing of the verifier; no answer changed | 4,429 passed (2 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 12,105 |
| a protocol in the model is the body and nothing else (Richard, 2026-11-27): instructions, role type entries and passed-through annotations are in the head and checked by the document part; the compiler makes documents (`compile_documents`); every document written is the same as before, byte for byte | 4,429 passed (as many as before; tests replaced one for one) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 12,186 |
| the grammar is written down as Appendix B of the specification (Richard, 2026-11-27; step 1 of two): no source changed; 47 syntax vectors in `tests/wire/vectors/charter_syntax.json`, which the present parser passes | 4,479 passed (50 new) | not rerun: no source changed | 12,186 |
| the parser is written by hand from Appendix B (Richard, 2026-11-27; step 2 of two): one method for each production, no library; `parsita` is gone from the dependencies; the same syntax trees and places of refusal on 127 texts, the same 50 documents byte for byte | 4,482 passed (3 new) | all 25 rerun without error, the twelve as on 2026-11-24; the six slow tests pass | 12,355 |
| one protocol is held in one order, the order of names (Richard, 2026-11-27): the model sorts each list when a protocol is built; new `model/names.py`; the verifier's vectors recorded again in that order, no verdict word changed; `RelayRows` has a cap of 300,000 in its cases | 4,527 passed (46 new; one case moved to the slow tests) | all 25 rerun without error; four scripts now take a message or a key by name; eleven of the twelve as on 2026-11-24, `one_line_safety.py` prints one dictionary in another order; the seven slow tests pass | 12,405 |
| every protocol has its hash from the moment it is built (Richard, 2026-11-28; the review's M1): the class of a protocol, the step that builds one and the canonical form of a protocol are in the new `model/protocol.py`, above the parts and the canonical JSON; `content_hash` is a member filled by that step; the two lookups are the methods `parameter(name)` and `key_parameters()`; no hash, document or answer changed | 4,538 passed (11 new) | all 25 rerun without error, each with the output of the run before; the seven slow tests pass | 12,484 |
| a value of the model is made by its constructor, written out as plain steps (Richard, 2026-11-28; the review's M2): no hook after construction, no member replaced, in all 13 classes; the document reader checks the JSON kind of every member itself; a whole number written `12.0` in a body handed in as data is accepted as 12; no other answer changed | 4,791 passed (253 new) | all 25 rerun without error, each with the output of the run before; the seven slow tests pass | 12,601 |
| the compiler reworked for readability (Richard, 2026-11-28: "Yes, rework the compiler"): `match`/`case` in place of the `isinstance` ladders; the long functions split; `_compose` is the class `_Composition`; no nested function; the same answer, sentence and place on 729 charter texts | 4,791 passed (as many as before) | all 25 rerun without error, each with the output of the run before; the seven slow tests pass | 12,851 |
| the document part reworked for readability (Richard, 2026-11-28): `ProtocolDocument` holds a protocol and its head and reads, checks and writes the document; `Protocol.from_body` and `to_body`, and the same on each part; typed dictionaries for the body, the head, the document and a verdict; `document/__init__.py` re-exports only; the same result on 1,523 of 1,530 recorded calls, the other seven listed in `founding.md` | 4,791 passed (as many as before) | all 25 rerun without error, each with the output of the run before; the seven slow tests pass | 13,192 |
| the engine is the class `Engine`, made from a protocol, holding its rules; `Driver`, `Diagnostics` and `Schemas` are classes; typed dictionaries for every form of the engine and named errors (Richard, 2026-11-28); `engine/__init__.py` and `driver/__init__.py` re-export only; the same result on all 15,891 recorded calls of the engine | 4,791 passed (as many as before) | all 25 rerun without error, each with the output of the run before; the seven slow tests pass | 13,801 |
| the language package has `Charters`, made from the texts of a library, which holds one `Compiler(library)` (Richard, 2026-11-28); the seven functions of `ail/__init__.py` are gone and the file re-exports only; the same answer, sentence and place on 729 charter texts | 4,791 passed (as many as before) | all 25 rerun without error, each with the output of the run before; the seven slow tests pass | 13,853 |
| the rest of the model and the printer reworked for readability (Richard, 2026-11-28: "Complete the pass as best you can"): `match`/`case` in `schema.py`, `values.py`, `synthetic.py`; `integrity.py` split; `Printer` is a class; `Problem` and `JsonSchema` are typed; the same answers on the 50 protocols | 4,791 passed (as many as before) | all 25 rerun without error, each with the output of the run before; the seven slow tests pass | 14,022 |
| the verifier reworked for readability (Richard, 2026-11-28: "Complete the pass as best you can"): declared members in ten classes; `verdicts`, `rounds`, the series and the replay are classes; no nested function and no lambda left; the same result on 4,120 recorded calls of its public functions | 4,791 passed (as many as before) | all 25 rerun without error, each with the output of the run before; the seven slow tests pass | 14,525 |
| the model's members have the specification's words (Richard, 2026-11-28; the review's M24): `Adornment`, `external`, `adornment`, `type`; no document and no hash changed; the same answers on every recorded comparison | 4,791 passed (as many as before) | all 25 rerun without error, each with the output of the run before; the seven slow tests pass | 14,524 |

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

A role type's metadata (`roleType Reviewer { interactive: true; }`) was still parsed and dropped at this point, as in Flint; the head and body change below carries it.

**References** (Richard's decisions of 2026-11-24, in `founding.md`). In Flint a reference was an object `{uri, hash?}`; five kinds were built in (`Document`, `Blob`, `Transaction`, `Protocol`, `Entity`); a `tag:` URI had to begin with its kind's path segment and carry a hash; and only `tag:`, `http:` and `https:` were accepted. Here:

- A reference's value is a URI, a string, of any scheme. The schema is the scalar `URI`'s pattern with the annotation `x-ref` naming the kind. The engine never reads the kind from the value, never looks at the scheme or path, and never follows the URI. A caller that wants to pin what is addressed can put a hash in the URI.
- `K` in `Ref<K>` is a kind the charter declares with `kind K;`. None is built in, so a mistyped kind is refused.
- A pointer about which nothing is said is the scalar `URI`. There is no bare `Ref`.
- `refs.py` is gone (145 lines: the `tag:` grammar, the path segments, the resolver's reading of a reference), with the object schema and the built-in kinds in the model, the compiler and the schema.

What it changed in the tests: five charter fixtures and one vector file declare the kinds they name; the 50 cases about references in the message-schema vectors became 19, for the new rule; `tests/bspl/test_refs.py` was rewritten for it (47 tests); the vectors of schemas and of identities were regenerated by their own writers.

**The protocol document: a head and a body** (Richard's decision of 2026-11-24, in `founding.md`: "Yes, head and body"). In Flint the canonical form was only what the hash is taken of; a role type's body was parsed and dropped, and a message's instruction did not survive the document. Here:

- The document is `{"head": ..., "body": ...}`. The body is the canonical form, unchanged, so no hash changed. The head holds `hash` (required, the hash of the body), `roleTypes` (the body of each role type's declaration, by name) and `instructions` (each message's instruction, by name); the last two are left out when empty.
- `protocol_document` writes it. `protocol_from_document` reads it and refuses a head whose hash is not the body's, a head that names a role type or a message the body lacks, and any other member. `protocol_from_body` reads a body alone, which is what the earlier reader did under the other name.
- The compiler keeps a role type's body on the role type (`RoleTypeDefinition.metadata`) and refuses an entry written twice. The printer writes the body back, the entries in the order of their names. The canonical form leaves it out.
- Not there yet: verdicts in the head. Their form waits for how the specification states safety and completion.

What it changed in the tests: every test that handed the reader a canonical form now calls `protocol_from_body` (29 calls in seven files); the round trip over all charter fixtures also goes through the whole document as text and checks that instructions and role-type bodies come back; one printer test now expects the body it used to see dropped (`roleType RulesEngine extends Logic { deterministic: true; }`). New: 28 tests of the head and the body, and 9 of a role type's body.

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

**Equality of values** (Richard's decision of 2026-11-25, in `founding.md`: "we just make the equality sane"). Flint's rules compare values with Python's equality, under which `True == 1`; the proof reader's fourth answer shows the consequence (`JsonRead`). Here two values are equal when they are of the same JSON type and the same value (`same_value` in `src/spall/values.py`), and `history.py` uses that at every place it compared values: agreement, the insertion check, whether an instance is already held (so `Instance` has its own equality), initial knowledge given again, and the bindings of tasks and enactments. Nothing else in the rules changed. `tests/wire/test_value_equality.py` (55 tests) has the definition case by case and each rule held to it. One copied script, `slot_value_checks.py`, asserted Flint's behaviour in its last case and now asserts this one; `experiments/README.md` says so.

**String literals** (2026-11-25, in `founding.md`). The borrowed grammar read a quoted string through Python's `unicode_escape`; a letter outside ASCII was misread, in enumeration values and role-type bodies. The string token is now a JSON string and is read as one; the printer and the description of a type write letters outside ASCII as they are. `tests/bspl/test_string_literals.py` (26 tests). Flint has the same line.

**The normal form of a `Decimal(p, s)`** (Richard's decision of 2026-11-25, in `founding.md`: "Yes, keep the places"). Flint keeps a decimal with declared digits as the normalised string with trailing zeros dropped (its record 0030: `9.90` is kept as `9.9`). Here it is kept with exactly the declared places: `normalize_value` in `src/spall/schema.py` pads the normalised string through `with_places`. Acceptance, the pattern in the published schema and the plain `Decimal` are unchanged. The borrowed vector `tests/wire/vectors/decimal_digits.json` is changed to match (four of its six bound values, with four accepted cases and a list of other digits added), so it no longer agrees with Flint's copy; `tests/wire/test_decimal_digits.py` has five more tests, one of them through the engine.

**Annotations and `@personal`** (Richard's decisions of 2026-11-25, in `founding.md`, "The language"). Flint's compiler knew six annotations and refused any other, `@ui` among them (presentation being outside its language). Here a charter may declare annotations of its own (`annotation retention;`), which the compiler passes through with one JSON argument or none and reads nothing into; an annotation that is neither built in nor declared is still refused. `@personal` is a seventh built-in: a personal parameter is never a key. Changed in the copies: `charter/grammar.py` and `charter/ast.py` (the declaration), `charter/compiler.py` (declared annotations, `@personal`, and both through a composition), `models.py` (`personal` and `annotations` on a parameter, with their refusals), `identity.py` (`"personal": true` in the canonical form when it is), `document.py` (`annotations` in the head, `personal` in the body), `charter/printer.py`. No existing hash changes: a protocol without `@personal` has the canonical form it had. `tests/bspl/test_annotations.py` has 34 tests.

## Added here, not borrowed

**Safety on one line** (`src/spall/line_safety.py`, 2026-11-24; Richard's decisions and direction of that day, in `founding.md`, open point 2). The property is defined once: no second production in any run on one line. `line_safety(protocol, transfer, max_states=...)` says which implemented checks show it: `transfer`, when the borrowed verifier's verdict under LoST is safe; `mutual visibility`, when key integrity holds and every two producers of a parameter have one sender or send to each other; and `exposed pairs`, when the constraints cover the key shape and the borrowed pair solver, asked only about the pairs that are not mutually visible, finishes with no support that can be ordered. It lists those pairs. It is not wired into the borrowed report. For the third check the borrowed solver gained one optional argument, `only`, on `safety` and `series` in `constraints/safety.py`: which pairs to ask about; without it nothing changes. `tests/wire/test_line_safety.py` (125 tests) holds the checks to the property by walking every one-line run of twelve example protocols at a small palette, most of them the proof reader's, and of every charter fixture at one value; and holds the series the third check uses to the verifier's own verdict on every covered fixture.

**The engine** (`src/spall/engine.py`, 2026-11-25; the forms and Richard's decisions are in `founding.md`, "Direction"). `decide(protocol, state, transaction)` gives one of five outcomes, `apply(state, outcome)` appends the slot of an accepted message, `step` is the two together, and `initial_state` makes the first state from a seed. `enabled(protocol, state, role)` answers what a role may send now, and `done(protocol, state)` whether the enactment is done as of the state. It is written from the decided forms and LoST's rules, not copied: it imports the protocol model, the value check and the equality of values, and not the borrowed reference rules. `tests/engine/test_engine.py` (84 tests) holds all of it to those reference rules on every one-line run of every charter fixture at a small palette.

**The forms name their protocol; message templates; `fill`; the schemas adapter** (2026-11-25; Richard's decisions are in `founding.md`, "Direction"). A state is `{"protocol", "seed", "slots"}`, the record of one line, `protocol` being the content hash; `Protocol.content_hash` in the borrowed model is new and gives it. What `enabled` returns is a list of message templates, `{"protocol", "message", "keys", "in", "supply"}`, `supply` naming what to give; the engine writes no schema. A transaction is `{"protocol", "message", "keys", "out"}`: `keys` the keys the message reads and `out` everything it produces, the keys it mints included. `fill(template, values)` makes one. The engine refuses a state or a transaction that names another protocol. `src/spall/adapters/schemas.py` is the first adapter: `supply_schema(protocol, template)` gives the message schema the borrowed front end publishes (`message_schema` in `src/spall/schema.py`, unchanged, with its borrowed vectors), and `transaction_schema(protocol, templates)` gives one `anyOf` over the templates, each alternative the schema of that template's whole transaction with its protocol, message and keys as constants. Flint builds a similar union for its agents in its team layer (`_build_response_schema`, keyed by a `message_name` constant, unwrapped when there is one message); this one is written here, over the engine's own forms, and is not a copy. A first build, commit `71af6a2`, had the schemas inside the engine; they were moved out the same day (`6d2a494`). Tests: `tests/engine/test_engine.py` (91), `tests/adapters/test_schemas.py` (52), `tests/examples/test_returns_desk.py` (30).

**The verdict and the loader** (`src/spall/verdict.py`, and `load` in `src/spall/document.py`, 2026-11-25; decided in `founding.md`, "The language"). `verdict(protocol, max_states=...)` runs the borrowed verifier and the three checks of safety on one line and gives one record: the protocol's hash, the verifier and its budget, whether safety is shown and by what, and whether completion is proved, by transfer from LoST under the first answer's conditions, or not established. The head of the protocol document takes a list of verdicts. `load` refuses a document with no verdict showing its protocol safe. `tests/verdict/test_verdict.py` (69 tests) includes every charter fixture through the verifier and the loader. The borrowed `verify.report`, Flint's form of the report, is untouched and still refuses a protocol that is not live; nothing here uses it.

**The returns desk** (`examples/returns-desk/`, 2026-11-25; the first workflow of step 6 of the order of work). From Flint's `examples/returns-desk` at `0e5660f7`: `refund.charter` is copied, with `roleType User` and `roleType Service` added and, since Richard's "Yes, declare it" of the same day, `amount` declared `Decimal(12, 2)` where Flint has `Decimal` and, since his "Yes, declare them", `in item; in reason;` on `Approve` and on `Reject` (the fixture `tests/bspl/protocols/refund.charter` stays as Flint has it; a test holds the difference to those five lines), and the values of the first run are those of the scripted run in Flint's README; the requests of the other two runs are taken from Flint's two other customer emails. Not copied: the emails themselves, the provider, data store, ontology, team, pipeline and role files, and the model stub's script, all of which are the platform's. Written here: `build.py` (charter to protocol document with its verdict), `walk.py` (loads the document and replays the runs with the loader and the engine only), the three run files, whose answers were recorded from the engine and read against the charter, and `tests/examples/test_returns_desk.py` (29 tests), which holds the document to what the tools produce and every step of every run to the engine.

**A first driver** (`src/spall/driver.py`, 2026-11-25; Richard's words and what fell out are in `founding.md`, "Direction"). Written here, not borrowed: `hop`, `drive` and `run` hold a record, ask the engine what each registered mapper's role may send, call the mapper with those message templates, hand what it returns to `step`, and give back what `step` returns. It imports the engine's `enabled` and `step` and the protocol model, and nothing in the core imports it; a test holds both. `examples/returns-desk/mappers.py` has a mapper for each of the five roles and runs a return to its end. `tests/driver/test_driver.py` has 19 tests.

**The mailroom** (`examples/mailroom/`, 2026-11-25; the second workflow of step 6). From Flint's `tests/conformance/fixtures/mail.charter` at `0e5660f7`, which Spall already held as a fixture: `mail.charter` is that text with `in subject;` added to `File` and to `Flag`, and the comment ahead of the protocol rewritten to say what is true here. Flint's rule set (`mail-rules.yaml`: a mail filed under the folder its subject names is urgent) is not copied; it is written here as a mapper in `mappers.py`, with two mails made up for it. `tests/examples/test_mailroom.py` has 7 tests.

**Checks rerun on 2026-11-25, nothing changed by them.** The twelve experiment scripts, each compared with the output it gave on 2026-11-24: the same. The five later scripts: no error. The six tests marked slow, which the usual run leaves out: 6 passed in 99 seconds. `experiments/sealed_value_checks.py` is new (see `founding.md`, "Direction"). The package's one-line description in `src/spall/__init__.py`, which still read "Flint Wire", is corrected.

## Not borrowed yet

- The other theory notes the founding note lists (sibling bounds, verifying by constraints, the notes the answers link to).
- Flint's notes on the LoST and BSPL papers (`lost_paper.md`, `bspl.md`) are **not copied and will not be**. They read as the papers' text. Richard, 2026-11-24: "we won't be re-publishing them in any modified state. Originals might be okay, I'm not sure, but if uncertain then just leave it out and reference." So Spall cites the papers and quotes a sentence where a rule rests on one:
  - Munindar P. Singh, "Information-Driven Interaction-Oriented Programming: BSPL, the Blindingly Simple Protocol Language".
  - Munindar P. Singh, "LoST: Local State Transfer: An Architectural Style for the Distributed Enactment of Business Protocols".
  - Munindar P. Singh, "Semantics and Verification of Information-Based Protocols", AAMAS 2012.

  Titles and author are as Flint's notes give them. The venue and year of the first two are still to be confirmed against the papers. The proof reader's answers and some borrowed docstrings link to `lost_paper.md` and `bspl.md`; those links do not resolve here and are to become citations.
- Flint's specification draft, which the Spall specification will restrict.
- The Rust twin.
