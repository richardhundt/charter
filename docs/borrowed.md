# Upstream Provenance and Change Log

This document records the code originally copied from the upstream Charter platform prototype (commit `0e5660f7`, copied on 2026-11-24 as commit `c286486`), the cuts and modifications applied to it, and the verification counts recorded after each step. Per Principle 10, borrowed code was copied rather than imported and trimmed to what **Agent Interaction Language** and the `charter` engine require.

**Historical naming note:** Early rows below occurred before the 2026-11-26 namespace reorganization, when this repository used the temporary package name `spall` (`src/spall/`, `spall.protocol/1`, `spall-reference/0.1`). On 2026-11-26, the codebase moved to the `charter` namespace (`charter.model`, `charter.document`, `charter.engine`, `charter.verifier`, `charter.ail`, `charter.adapters`, `charter.driver`), with protocol form `charter.protocol/1` and verifier name `charter-reference/0.1` (see the naming table in [founding.md](founding.md)).

## Initial Copy (Commit `c286486`, 2026-11-24)

| Local Path (at Copy) | Upstream Path (at `0e5660f7`) | Scope |
|---|---|---|
| `src/spall/` | `packages/charter-wire/src/charter/wire/` | Entire package: 29 files, 10,354 lines |
| `tests/wire/*.py` | `tests/wire/*.py` | 25 of 27 test files |
| `tests/wire/vectors/`, `protocols/`, `fixtures/` | Same paths | 21 vector files, 11 protocols, 3 fixtures |
| `tests/conformance/fixtures/*.charter` | Same path | 12 charter fixtures |
| `tests/bspl/protocols/` | Same path | 13 protocol fixtures |
| `specs/bounded-dev.bspl.yaml` | Same path | 1 protocol fixture |
| `docs/theory/key_shapes_proofs.md` | Same path | Key-shape proofs referenced by tests |
| `experiments/history_lookups.py` | `experiments/key_shapes/` | Helper imported by experiment scripts |

Omitted: `tests/wire/test_package_wire.py` (upstream packaging test) and `tests/wire/test_check_decoder.py` (upstream script test). Test paths mirrored upstream so fixtures resolved without modifying test logic.

### Mechanical Adaptations at Copy Time

- Renamed `charter.wire` references to `spall` in imports, docstring cross-references, and vector description strings (regenerated alongside generators; no vector values changed).
- Updated test source-path checks from `packages/charter-wire/src/charter/wire/` to `src/spall/`.
- Adjusted experiment script imports, repository-root depth (`parents[2]` → `parents[1]`), and `experiments/key_shapes` paths.
- Residual docstring references to upstream decision records, `R-…` rule numbers, and issues remained for incremental cleanup; references to the upstream Rust twin (`charter_wire::…`) were removed on 2026-11-30.

### Dependencies

The initial copy brought four runtime dependencies (`pydantic`, `parsita` pulling in `returns`, `jsonschema`, `pyyaml`) plus `pytest` for tests. Across all 18 installed packages in `_venv`, every license was MIT, BSD (including `returns`, BSD-3-Clause), Apache-2.0-or-BSD, or PSF (no GPL).

| Original Dependency | Original Usage | Status |
|---|---|---|
| `pyyaml` | `loader.py` | Removed with YAML protocol support (2026-11-24) |
| `pydantic` | `models.py`, `integrity.py`, `loader.py`, `charter/compiler.py` | Removed; replaced by stdlib dataclasses (2026-11-24) |
| `jsonschema` | `schema.py` | Removed from runtime; direct type checking added (2026-11-25); kept for test validation only |
| `parsita` | `charter/grammar.py` | Removed; replaced by hand-written Appendix B parser (2026-11-27) |

The `charter` runtime package has zero third-party dependencies.

### Baseline Verification (2026-11-24)

Verified twice—under the upstream Python 3.13 environment and in a clean local `_venv` with no upstream package installed—producing identical results:
- Clean imports with no upstream modules loaded.
- 3,222 tests passed (6 slow tests skipped) in ~3.5 minutes.
- All 12 experiment scripts passed (4 byte-identical to upstream; 8 with matching counts).

Standard test command used throughout this log:

```sh
_venv/bin/python -B -m pytest tests -q -m "not slow" -p no:cacheprovider
```

## Major Cuts from the Borrowed Codebase

| Cut | Removed | Rationale | Replacement |
|---|---|---|---|
| Upstream runtime lookups | `history.py` row index and query helpers (`Rows`, `lookup_blockers`, `enabled_by_keys`, `named_candidate`, `select`, `is_stuck`, `view`, `refusal_words`: 455 lines); 93 lines of helper classes in `models.py`; associated test, generator, and vector file. | Built for a database-backed runtime; unused by the pure engine. | None. |
| YAML protocol syntax | `loader.py`, `pyyaml`, 9 YAML fixtures (7 unused). | Single authoring syntax (charters); canonical JSON is the sole compiled protocol document format. | `document.py`: `protocol_from_document` (inverse of `canonical_form`) and `load_protocol_document` (strict JSON rejecting duplicate keys), verified via round-trip hash checks in `tests/wire/test_document.py`. |
| Legacy `(type, format)` parameter view | `param_type_from_legacy`, read-only `ParameterDefinition.type`/`.format`, `lower_param_type`, tables (80 lines), and 17 tests. | Supported pre-typed-model callers; unused by compiler and document reader. | Parameters reject unexpected members (stray `type` fails instead of defaulting to `String`). |
| `Text` scalar | `Text` from scalar list; updated 6 uses in `types.charter`/`bounded-dev.charter` and 16 in `vectors/rounds.json` to `String`. | Identical validation to `String`, different hash, incompatible under composition. | `String` is the sole text scalar; `Text` is rejected as an unknown type (3 tests). |
| Enactment ID string format | `enactment_id.py` (`Purchase:ID=order-123` formatter/parser), 9 tests, vector, and `MissingKey` error. | Out of scope for the specification; the engine operates directly on records without looking them up by string ID. | None (`entry_keys` retained to define enactments). |
| Unread vector file | `tests/wire/vectors/transaction_ids.json`. | Stale upstream control-plane vector for transaction signing; never read by any test. | None (signing belongs in adapters). |
| `pydantic` dependency | 14 Pydantic model classes, validators, type adapter, and 3 transitive packages (6.4 MB including compiled extension). | Serialization was unused; implicit coercion accepted `"key": 1`, `"key": "yes"`, and `"private": "no"` under the same hash. | Stdlib dataclasses with strict type checks and no coercion; `_type` in `document.py`; `tests/support.py` for dict mutation in tests. |
| `jsonschema` runtime dependency | Runtime schema validator in `schema.py` and validator-generated refusal strings. | Second compiled extension; direct type checking avoids re-implementing a JSON Schema validator. | Direct type checker (`type_refusal` → later `type_problem`). Published JSON Schemas remain and are cross-checked against `jsonschema` in tests. |
| Charter extension blocks | `constraints { … }` and `project … { … }` grammar rules, `ExtensionBlock` AST node, `allow_extensions` flag, `UnsupportedExtension` error (~45 lines). | Upstream platform extensions are outside the language; mode flags violate the single-language principle. | None; charters with extension blocks fail to parse. |
| Three redundant verifier checks | `safety:key_completeness`, `completeness:parameter_coverage`, `completeness:private_production` in `verify.py` (70 lines); engine branch for unproduced values. | Model now enforces ≥2 roles, ≥1 message (BSPL L₁), and that every non-external parameter is produced `out` by some message (BSPL §3.3). | `Protocol._check_rules` and compiler `UnproducedBinding` check. |
| LoST liveness verifier (temporarily cut 2026-11-30; restored 2026-12-01 for peer model) | `verifier/constraints/sets.py`, `histories.py`, `answers.py`, liveness half of `search.py` and `verify.py`, `forbidden_receipts`, 2 liveness bounds in `rounds.py`, 2 types in `runs.py`, 3 test files, 3 vector case sets (2,423 lines, 952 tests). Last present before cut at `d3a0d5e`; removed in `62e4247`. | Dead code under the single-record completion model; safety under LoST remained byte-identical across 602 protocols. | Temporarily replaced by `verifier/completion.py` (single-record); restored on 2026-12-01 when the project moved to the peer model. |
| Upstream platform report | `verifier/verify.py` (except safety text), `verifier/analysis.py`, `tests/bspl/test_verify.py`, 29 of 48 report vector cases (622 lines, 44 tests). Last present at `62e4247`. | Unused by `charter` verdicts. Dropped reporting unreachable messages (64 of 356 protocols), which is not a specification rule. | `verifier/safety_text.py` and `safety_text.json` (19 cases). |

## Verification Log

| Change / Milestone | Test Suite (excl. slow) | Experiment Scripts & Slow Tests | Source Lines |
|---|---|---|---|
| Initial copy (`c286486`) | 3,222 passed | 12/12 pass | 10,354 |
| Cut runtime lookups | 3,129 passed (−93) | Same output | 9,806 |
| Cut YAML loader; add JSON document reader | 3,187 passed (+58) | Same output | 9,829 |
| Open role types (`Agent` top type) & form name | 3,216 passed (+29) | Same output | 9,880 |
| Import upstream `tests/bspl/` front-end suite | 3,470 passed (+247, +7 round trips) | Same output | 9,880 |
| Cut legacy `(type, format)` parameter view | 3,454 passed (−17, +1) | Same output | 9,787 |
| References flattened to URIs with declared kinds | 3,416 passed | Same output | 9,524 |
| Drop `Text` scalar | 3,416 passed (+2; −1 scalar per sweep) | Same output | 9,522 |
| Cut enactment ID strings and unread vector | 3,336 passed (−80) | Same output | 9,392 |
| Head-and-body protocol document format | 3,373 passed (+37) | Same output | 9,552 |
| Add single-line safety verifier (`line_safety.py`) | 3,395 passed (+22) | Same output | 9,681 |
| Add `exposed pairs` safety check | 3,498 passed (+103) | Same output | 9,783 |
| Remove `pydantic` dependency | 3,527 passed (+29) | Same output | 9,903 |
| Remove `jsonschema` from runtime; direct type checks | 3,583 passed (+55, +1 `StopAbove`) | Same output | 9,964 |
| Define explicit JSON value equality (`same_value`) | 3,638 passed (+55) | Same output | 10,034 |
| Parse charter string literals as RFC 8259 JSON strings | 3,665 passed (+27) | 5 run, pass | 10,048 |
| Add pure engine (`decide`, `apply`, `step`) | 3,746 passed (+81) | 2 rerun, pass | 10,377 |
| Add engine queries (`enabled`, `done`) | 3,749 passed (+3) | Not rerun | 10,523 |
| Add verdict format, head verdicts, and loader | 3,818 passed (+69) | Not rerun | 10,725 |
| Port returns-desk example | 3,842 passed (+24) | Not rerun | 10,725 |
| Preserve declared `Decimal(p, s)` trailing places | 3,847 passed (+5) | Not rerun | 10,743 |
| Returns desk `amount` changed to `Decimal(12, 2)` | 25 example tests pass (+1) | Not rerun (example only) | 10,743 |
| `out` holds minted keys; add `transaction_schema` | 3,857 passed (+9) | Not rerun | 10,809 |
| Move schemas out of engine into `adapters.schemas` | 3,907 passed (+52 adapter, −2 engine) | Not rerun | 10,871 |
| Returns desk `Approve`/`Reject` declare `in` reads | 29 example + 52 adapter tests pass | Not rerun (example only) | 10,871 |
| Forms carry `protocol` hash; message templates; `fill` | 3,912 passed (+5) | Not rerun | 10,944 |
| Add driver with 5 returns-desk mappers | 3,931 passed (+19) | Not rerun | 11,083 |
| Declared pass-through annotations and `@personal` | 3,965 passed (+34) | Not rerun | 11,293 |
| Mailroom example; sealed-value experiment | 3,972 passed (+7) | 17 scripts + 6 slow pass | 11,300 |
| Add 5th proof review scripts; fix unproduced-value lookup | 3,973 passed (+1) | 4 new + sealed scripts pass | 11,302 |
| Cut extension blocks; enforce BSPL L₁/§3.3 in model; cut 3 verifier checks | 3,976 passed | 25 scripts + 6 slow pass | 11,201 |
| Namespace reorganization (`spall` → `charter` packages; `charter.protocol/1`; `charter-reference/0.1`; decouple `document` from `ail`) | 3,976 passed (2 import-pin tests updated) | 25 scripts + 6 slow pass | 11,162 |
| Fix 13 portability defects + 2 partial ([portability-review.md](portability-review.md)) | 4,014 passed (+38) | 25 scripts + 6 slow pass | 11,265 |
| Resolve 30 of 32 core clarity findings; cut unused helpers; `load_protocol_document` → `read_text` | 4,047 passed (+39, −6) | 25 scripts + 6 slow pass | 11,608 |
| Structured problem data `{"problem", "at"}` (`type_problem`); add `charter.adapters.texts` | 4,095 passed (+48) | 25 scripts + 6 slow pass | 11,787 |
| Deterministic name ordering for engine lists and schema `required` lists | 4,102 passed (+7) | 25 scripts (2 reason lists reordered) + 6 slow pass | 11,826 |
| RFC 8785 UTF-16 code-unit sorting (`sorted_names`) | 4,106 passed (+4) | 25 scripts + 6 slow pass | 11,844 |
| Strict canonical body check; reject lone surrogates in canonical writer | 4,115 passed (+9) | 25 scripts + 6 slow pass | 11,892 |
| Protocol identifier grammar (`PRO-4`) | 4,198 passed (+83) | 25 scripts + 6 slow pass | 11,935 |
| Rename `state` → `record` across engine | 4,198 passed | 25 scripts + 6 slow pass | 11,933 |
| Rename composite value type to `struct` (`StructType`, `StructField`) | 4,198 passed | 25 scripts + 6 slow pass | 11,933 |
| Flatten `accepted` outcome (`message`, `keys`, `in`, `out`) | 4,198 passed | 25 scripts + 6 slow pass | 11,936 |
| Rename type discriminator key `kind` → `type` | 4,199 passed (+1) | 25 scripts + 6 slow pass | 11,938 |
| Structured loader refusals naming rules (`CONF-7`; 36 vectors in `refusals.json`) | 4,278 passed (+79) | 25 scripts + 6 slow pass | 12,019 |
| Structured compiler refusals naming rules (`CONF-8`, `CONF-9`; 36 vectors in `charter_refusals.json`) | 4,355 passed (+77) | 25 scripts + 6 slow pass | 12,066 |
| IEEE 754 double number model (`numbers.json`); remove `CanonicalFloat` | 4,420 passed (+65) | 25 scripts + 6 slow pass | 12,117 |
| `Decimal` always encoded as JSON string | 4,423 passed (+3) | 25 scripts + 6 slow pass | 12,081 |
| Remove `keys { }` blocks and built-in `@fresh` | 4,427 passed (+4) | 25 scripts + 6 slow pass | 12,064 |
| Move verdict schema to `charter.document.verdict` | 4,429 passed (+2) | 25 scripts + 6 slow pass | 12,105 |
| Restrict `Protocol` model to hashed body (`compile_documents`) | 4,429 passed | 25 scripts + 6 slow pass | 12,186 |
| Write Appendix B charter grammar + 47 syntax vectors (`charter_syntax.json`) | 4,479 passed (+50) | Not rerun (no source change) | 12,186 |
| Hand-written Appendix B parser; remove `parsita` dependency | 4,482 passed (+3) | 25 scripts + 6 slow pass | 12,355 |
| Canonical internal `Protocol` name ordering (`model/names.py`); `RelayRows` cap 300,000 | 4,527 passed (+46, 1 moved to slow) | 25 scripts + 7 slow pass | 12,405 |
| Eager `content_hash` in `model/protocol.py` (M1) | 4,538 passed (+11) | 25 scripts + 7 slow pass | 12,484 |
| Explicit constructors across all 13 model classes (M2); full reader JSON kind checks | 4,791 passed (+253) | 25 scripts + 7 slow pass | 12,601 |
| Compiler readability pass (`match`/`case`, `_Composition`, no nested functions) | 4,791 passed | 25 scripts + 7 slow pass | 12,851 |
| Document readability pass (`ProtocolDocument`, `from_body`/`to_body`, TypedDicts, clean `__init__.py`) | 4,791 passed | 25 scripts + 7 slow pass | 13,192 |
| Class-based `Engine`, `Driver`, `Diagnostics`, `Schemas`, typed engine forms & errors | 4,791 passed | 25 scripts + 7 slow pass | 13,801 |
| Add `Charters` class holding `Compiler(library)`; clean `ail/__init__.py` | 4,791 passed | 25 scripts + 7 slow pass | 13,853 |
| Model and printer readability pass (`match`/`case`, `Printer`, typed `Problem`/`JsonSchema`) | 4,791 passed | 25 scripts + 7 slow pass | 14,022 |
| Verifier readability pass (declared fields, `_Verdicts`/`_KeyTree`/`_Series`/`_Replay`, no lambdas/closures) | 4,791 passed | 25 scripts + 7 slow pass | 14,525 |
| Specification field names in model (M24: `Adornment`, `external`, `adornment`, `type`) | 4,791 passed | 25 scripts + 7 slow pass | 14,524 |
| Rename AST type nodes to `*Expr` (A10) | 4,791 passed | 25 scripts + 7 slow pass | 14,539 |
| `Scalar` enum and constructor validation (M8) | 4,791 passed | 25 scripts + 7 slow pass | 14,516 |
| Single `KeyIntegrity` implementation in `charter.model.integrity` (E6) | 4,800 passed (+9) | 25 scripts + 7 slow pass | 14,521 |
| Move `synthetic.py`, `Violation`, `Severity` out of `charter.model` (M13) | 4,800 passed | 25 scripts + 7 slow pass | 14,546 |
| Split `charter.model.schema` into `patterns`, `check`, `normal_form`, `adapters.json_schema` (M9) | 4,800 passed | 25 scripts + 7 slow pass | 14,578 |
| Remove 15 duplicated Section 5 checks from compiler (`RuleBroken.subject`, A9) | 4,828 passed (+28) | 25 scripts + 7 slow pass | 14,612 |
| Document text rules: reject duplicate keys, `NaN`/`Infinity`, lone surrogates in head, deep recursion (D3; +7 vectors) | 4,838 passed (+10) | 25 scripts + 7 slow pass | 14,671 |
| Exact document nesting depth limit of 64 (+2 vectors) | 4,843 passed (+5) | 25 scripts + 7 slow pass | 14,719 |
| Flatten `conflict` collision to `{parameter, message, keys}` (E3) | 4,843 passed | 25 scripts + 7 slow pass | 14,717 |
| Per-message `MessageRules` in engine (E5) | 4,843 passed | 25 scripts + 7 slow pass | 14,722 |
| One check per Section 5 rule named by rule ID in spec order (M22) | 4,845 passed (+2) | 25 scripts + 7 slow pass | 14,802 |
| Fix `3000.0` budget handling and included-protocol error line attribution; refresh `README.md` | 4,848 passed (+3) | 25 scripts + 7 slow pass | 14,838 |
| Spec Section 9 pass 1 (`REC-1`–`REC-10`, forms); structured record refusals | 4,865 passed (+17) | 25 scripts + 7 slow pass | 14,914 |
| Spec Section 9 pass 2 (knowledge, templates, done); literal-reading test on 52 protocols; `TPL-1` | 4,868 passed (+3) | 25 scripts + 7 slow pass | 14,936 |
| Engine vectors (`engine.json`, 51 vectors for 37 rules) and Spec Section 10 | 4,924 passed (+56) | 25 scripts + 7 slow pass | 14,936 |
| Spec Section 6 + literal-reading test; `TYP-1`–`TYP-5` named by loader and compiler | 4,947 passed (+23) | 25 scripts + 7 slow pass | 14,964 |
| Spec Section 7 (`DOC-1`–`DOC-17`) + literal-reading test | 4,976 passed (+29) | 25 scripts + 7 slow pass | 14,964 |
| Loader names `DOC-1`–`DOC-17` rules (+16 vectors, `DOC-18`) | 5,012 passed (+36) | 25 scripts + 7 slow pass | 15,122 |
| Spec Section 8 pass 1 (`VER-1`–`VER-6`, refuse negative budget, +12 vectors) | 5,040 passed (+28) | 25 scripts + 7 slow pass | 15,153 |
| Spec Section 8 pass 2 (8.3–8.4, `SAF-1`) + engine-walk tests | 5,258 passed (+218) | 25 scripts + 7 slow pass | 15,153 |
| Promote key integrity to model rule `MSG-8` (+4 vectors) | 5,211 passed (−47) | 25 scripts + 7 slow pass | 15,072 |
| Remove duplicate `_homes` in `verifier/rounds.py` | 5,212 passed (+1) | 29 scripts + 7 slow pass | 15,051 |
| Integrate 6th proof review (`safe_and_completes_proofs.md`, `section8_*.py`) | 5,212 passed | 29 scripts + 7 slow pass | 15,051 |
| Add single-record `OUT-11` (`already minted`), `Protocol.entry_keys()`, 7th proof review (`mint_once_proofs.md`) | 5,230 passed (+18) | 34 scripts + 7 slow pass | 15,070 |
| Require `by` list on `completes: proved` (`VER-5`; +2 vectors) | 5,234 passed (+4) | 34 scripts + 7 slow pass | 15,079 |
| Add `REC-11` (external keys match seed); simplify engine `done` (+2 vectors, 63 total) | 5,238 passed (+4) | 34 scripts + 7 slow pass | 15,094 |
| Widen `REC-11` to all entry keys (+1 vector, 64 total) | 5,240 passed (+2) | 34 scripts + 7 slow pass | 15,104 |
| Simplify `DON-1` for single task (`TwoOpenings`, +2 vectors, 66 total) | 5,242 passed (+2) | 34 scripts + 7 slow pass | 15,094 |
| Clarify verdict responsibility in Spec Sections 3.2 and 8.2 (text only) | 5,242 passed | Not rerun | 15,094 |
| Document helper opening path under `OUT-11` (`Quotes`, `QuotesItemAtOpening`) | 5,244 passed (+2) | Not rerun | 15,094 |
| Write Appendix A (BSPL/LoST departures) + conformance test | 5,248 passed (+4) | Not rerun | 15,094 |
| Single-record completion Stage A (`completion.py`, `domain.py`) | 5,413 passed (+165) | 34 scripts + 7 slow pass | 15,800 |
| Single-record completion Stage B (`round messages`, `chosen round`) + `proofs-and-code.md` | 5,469 passed (+56) | 34 scripts + 7 slow pass | 15,974 |
| Reword Principle 7; add rationale column to Appendix A (text only) | 604 spec-reading tests pass | 34 scripts + 7 slow pass | 15,094 |
| Remove LoST liveness verifier (`62e4247`, archived at `d3a0d5e`) | 4,520 passed (−949) | 17 active scripts + 4 slow pass (17 moved to `at_d3a0d5e/`) | 13,551 |
| Cut borrowed platform report (`verify.py`, `analysis.py` → `safety_text.py`) | 4,476 passed (−44) | 17 scripts + 4 slow pass | 12,929 |
| Remove Rust-twin comments across source, tests, and 7 vector descriptions | 4,476 passed | Not rerun | 12,918 |
| Spec Sections 14–15 (`CHA-1`–`CHA-24`, `CMP-1`–`CMP-8`); single-text charter; remove `align` and libraries | 4,572 passed (+96) | 17 scripts + 4 slow pass | 12,762 |
| Peer-model engine & Section 9 rewrite (`in` in slots, `REC-12`–`REC-14`, `OUT-10` value conflict, `OUT-11` removed, `receive` / `RCV-1`–`RCV-6` / `OUT-12`, 87 vectors) | 4,582 passed | Not rerun (26 scripts single-record) | 12,959 |
| Peer-model verdicts & Sections 8.3–8.4 rewrite (`transfer` only; restore 2,448-line LoST liveness search; first-record check) | 5,631 passed | Not rerun | 15,408 |
| Remove unused single-record verifier (`completion.py`, `line_safety.py`, `only` param; keep `domain.py`) | 5,277 passed | `round_mint_solver/check.py` runs at `70a14b7` | 14,472 |
| Enforce `MSG-9` in model, loader, compiler, Spec 5.5 & Appendix A | 5,238 passed | `peer_completion/check.py` passes; `peer_records`/`enactment_key` run at `057eeaf` | 14,490 |
| Rewrite Appendix A for peer model (6 new A.3 rows; text only) | 510 spec-reading tests pass | Not rerun | 14,490 |
| Update `README.md` and `PRINCIPLES.md` (2, 3, 9, 11) for peer model | README example verified | Not rerun | 14,490 |
| Prune unreachable `MSG-9`-forbidden branches in `verifier/rounds.py` (`MiddleKeyLeftOut`) | 5,280 passed (+42; verified on 225 written + 17,501 random protocols) | Not rerun | 14,479 |
| Compact cell-based records (`REC-15`–`REC-22`, `engine/cells.py`, 96 engine vectors) | 5,308 passed | `experiments/compact_record/` runs at `6a4b29e` | 14,723 |

### YAML Removal Test Adjustments

- Converted `negotiation` and `bounded-dev` YAML fixtures to `.charter` files via the printer and verified identical models and hashes.
- Updated 4 model-rejection tests from YAML inputs to canonical JSON documents (duplicate entries rejected directly by the model).
- Regenerated `nilable.json` and `private_production.json` (JSON bodies; 4 case names `loader-…` → `document-…`; expected results unchanged), updated `decimal_digits.json` and 2 fixture paths in `report.json`.

## Semantic Changes Beyond Cuts

**Open Role Types and Form Name (2026-11-24):** Replaced upstream's four hardcoded dispatch types (`Agent`, `User`, `Logic`, `Service`) with a single built-in top type `Agent`. `roleType Human` implicitly extends `Agent` (body optional). `RoleDefinition.type` preserves the declared name, and `Protocol.role_types` records used subtype declarations in the canonical body (`roleTypes`). Renamed the canonical form to `spall.protocol/1` (later `charter.protocol/1`). Updated 22 charters, 5 test files, and 4 vector files; added `tests/wire/test_role_types.py`.

**Flattened URI References (2026-11-24):** Replaced upstream `{uri, hash?}` objects, five built-in kinds (`Document`, `Blob`, `Transaction`, `Protocol`, `Entity`), scheme allowlists (`tag:`, `http:`, `https:`), and path-segment rules (`refs.py`, 145 lines) with plain URI strings of any scheme carrying `x-ref` schema annotations. Kinds in `Ref<K>` must be declared (`kind K;`); bare `Ref` is removed in favor of `URI`. Rewrote `tests/bspl/test_refs.py` (47 tests) and reduced message-schema reference vectors from 50 to 19.

**Head-and-Body Protocol Documents (2026-11-24):** Split protocol documents into `{"head": ..., "body": ...}`. Only `body` (the canonical form) is hashed; `head` carries `hash` (required), plus optional `roleTypes` metadata, `instructions`, `annotations`, and `verdicts`. Added 28 document tests and 9 role-type body tests.

**Front-End Test Import (`tests/bspl/`, 2026-11-24):** Imported 10 of 11 files (~3,000 lines) from upstream `tests/bspl/` at `0e5660f7` (288/288 passing against uncut `c286486`; 247 passing after adaptation). Omitted 41 tests covering the removed YAML loader (`test_loader.py`), upstream spec examples, YAML printer round trips, `RoleBindings`, and YAML-vs-charter comparisons. Exposed the unused legacy `(type, format)` parameter view (cut #3).

**Explicit JSON Value Equality (2026-11-25):** Replaced Python equality (where `True == 1`, causing `JsonRead` in the 4th proof review) with `same_value` in `values.py` across `history.py` and `Instance` equality. Added 55 tests in `tests/wire/test_value_equality.py`.

**RFC 8259 String Literals (2026-11-25):** Replaced Python `unicode_escape` parsing (which corrupted non-ASCII strings in enums and role-type bodies) with strict RFC 8259 JSON string parsing and unescaped UTF-8 printing. Added 26 tests in `tests/bspl/test_string_literals.py`.

**`Decimal(p, s)` Normal Form (2026-11-25):** Departed from upstream record 0030 (`9.90` → `9.9`) to preserve exact declared scale `s` (`with_places`), while plain `Decimal` continues dropping trailing zeros. Updated `tests/wire/vectors/decimal_digits.json` and added 5 tests in `tests/wire/test_decimal_digits.py`.

**Declared Pass-Through Annotations and `@personal` (2026-11-25):** Added user-declared pass-through annotations (`annotation retention;`) stored in the document head outside the hash, plus built-in `@personal` (part of the hashed body; forbidden on keys). Added 34 tests in `tests/bspl/test_annotations.py`.

## New Components Written in This Repository

- **Single-line safety (`line_safety.py`, 2026-11-24; archived 2026-12-01):** Implemented `transfer`, `mutual visibility`, and `exposed pairs` (adding an optional `only` parameter to `constraints/safety.py`), tested in `tests/wire/test_line_safety.py` (125 tests). Removed on 2026-12-01 upon adopting the peer model.
- **Pure engine (`engine.py`, 2026-11-25; updated for peers and cells 2026-12-01):** Written from scratch over the model, type checker, and value equality without importing verifier reference rules; cross-checked against `history.py` in `tests/engine/test_engine.py`.
- **Protocol-scoped forms, message templates, `fill`, and schemas adapter (2026-11-25):** Added `protocol` hash headers to records, templates, and transactions; moved `supply_schema` and `transaction_schema` (`anyOf` union) out of the engine (`71af6a2`) into `adapters/schemas.py` (`6d2a494`). Tests: `test_engine.py` (91), `test_schemas.py` (52), `test_returns_desk.py` (30).
- **Verdicts and loader (`verdict.py`, `document/loader.py`, 2026-11-25):** Structured verification verdicts in document heads and `load` requiring a safe verdict (`tests/verdict/test_verdict.py`, 69 tests).
- **Returns desk example (`examples/returns-desk/`, 2026-11-25):** Adapted `refund.charter` (declaring `User`/`Service`, `Decimal(12, 2)` for `amount`, and `in item; in reason;` on `Approve`/`Reject`) with `build.py`, `walk.py`, 3 recorded runs, and `tests/examples/test_returns_desk.py` (29 tests).
- **Driver (`driver/`, 2026-11-25):** Stateless `hop`, `drive`, and `run` orchestrating role-scoped mappers (`tests/driver/test_driver.py`, 19 tests; `examples/returns-desk/mappers.py`).
- **Mailroom example (`examples/mailroom/`, 2026-11-25):** Adapted from `mail.charter` with `in subject;` on `File`/`Flag`, pure policy mapper in `mappers.py`, and `tests/examples/test_mailroom.py` (7 tests).
- **2026-11-25 full check:** All 6 slow tests passed in 99 seconds; added `experiments/sealed_value_checks.py`.

## Intentionally Omitted from Upstream

- Additional upstream theory notes (sibling bounds, constraint verification proofs, cross-referenced notes).
- Upstream paper transcriptions (`lost_paper.md`, `bspl.md`): intentionally not copied to avoid republishing modified paper text. Citations reference the published papers directly:
  - Munindar P. Singh, "Information-Driven Interaction-Oriented Programming: BSPL, the Blindingly Simple Protocol Language," *AAMAS 2011*, pp. 491–498.
  - Munindar P. Singh, "LoST: Local State Transfer: An Architectural Style for the Distributed Enactment of Business Protocols," *ICWS 2011*, pp. 57–64.
  - Munindar P. Singh, "Semantics and Verification of Information-Based Protocols," *AAMAS 2012*.
  *(Note: Legacy links to `lost_paper.md` and `bspl.md` inside archived theory answers and borrowed docstrings do not resolve in this repository and should be replaced with paper citations.)*
- Upstream specification draft (`agent-protocol-language-spec-v0.4-draft.md`).
- Upstream Rust implementation (`crates/charter-wire/`).
