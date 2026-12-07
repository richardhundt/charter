# Portability Review of `charter`

Audit of the `charter` reference implementation at commit `6f98acb` (2026-11-26), covering `charter.engine`, `charter.model`, and `charter.document` line by line; `charter.ail`, `charter.adapters`, and `charter.driver` thoroughly; and `charter.verifier` by sample. Findings are classified as **defect**, **clarity** (behavior is correct, but code or documentation expresses it poorly for porters), or **design choice**.

Eight high-impact claims were verified immediately by targeted scripts: E1 (one hash producing two `supply` orderings), E2 (Python `repr` embedded in problem strings), M3 (`inf` accepted as `Float`), M5 (code-point vs. UTF-16 sort divergence), D5 (`null` precision/scale accepted under the same hash), E11 (`apply` raising `KeyError`), and A3 (`keys` blocks compiling and `@key(zzz)` accepted).

## Resolution Log

### Defects (17 Total: 16 Fixed, 1 Partially Fixed)

| ID | Status | Resolution |
|---|---|---|
| E11 | Fixed | `apply` and `fill` reject malformed inputs with a descriptive `ValueError`. |
| M6 | Fixed | Model rejects duplicate struct field names, duplicate enum values, and protocol parameters with `nil`. |
| M15 | Fixed | Decimal pattern anchored to end of string (`\Z`), rejecting `"1.50\n"`. |
| M26 | Fixed | Parameter annotations dict is copied on construction. |
| D2 | Fixed | `load_text` performs full loading from JSON text, rejecting duplicate keys, non-JSON tokens, and missing safe verdicts. |
| D4 | Fixed | Names are validated as strings before dictionary lookups. |
| D5 | Fixed | Optional body members explicitly written as `null` are rejected. |
| A2 | Fixed | Literals are parsed strictly by token kind; bare words are never parsed as numbers. |
| A4 | Fixed | Model-only rule violations surface as `CharterError` with code `InvalidProtocol` and source span. |
| A12 | Fixed | Role names follow the charter identifier grammar. |
| A14 | Fixed | Charter and document files are explicitly read as UTF-8. |
| DR1 | Fixed | `drive` and `run` validate mapper registrations eagerly at call time. |
| M3 | Fixed (2026-11-27) | All JSON numbers are normalized and compared as IEEE 754 doubles; non-finite numbers (`inf`, `NaN`) are rejected at any nesting depth for `Float`, `Decimal`, and `JSON`. |
| A3 | Fixed (2026-11-27) | `@key`, `@external`, `@private`, and `@nilable` reject arguments; `keys { }` blocks and `@fresh` were removed from the language. Remaining minor item: protocol-level `///` comments are stored unused. |
| A16 | Partial | Whitespace restricted to space, tab, CR, and LF; annotation arguments parsed as strict JSON. Keyword word-boundary matching left as-is. |
| E1 | Fixed (2026-11-26) | All lists returned by the engine follow a deterministic name-based order (see Design Decisions below). |
| M5 | Fixed (2026-11-26) | Canonical name sorting switched to UTF-16 code units per RFC 8785 §3.2.3. |

### Clarity Issues in Core Packages (`engine`, `model`, `document`: 31 of 32 Resolved)

All 32 clarity findings in `charter.engine`, `charter.model`, and `charter.document` were addressed except M27 (unifying human-readable refusal phrasing, which became non-normative once refusal data replaced text under E2).

| ID | Status | Resolution |
|---|---|---|
| E4 | Done | Updated engine docs; since M1 (2026-11-28), `content_hash` is computed at protocol construction so no engine call computes a hash. |
| E7 | Done | Replaced `itertools.product` with an explicit loop documenting key-choice order (last key varies fastest) and the single empty choice when no keys are taken. |
| E8, E9, E18 | Done | Replaced dense comprehensions, closures, and truthiness checks with explicit loops and named helpers (`_knows`, `_held`, `_is_of`, `_bound`, `_carried_through`, `_has_all`, `_same_at`). |
| E10 | Done | Consolidated message-read lookup and key-derivation helpers. |
| E12 | Done | Replaced Part II terms (`@external` → "external"), renamed `state` → `record` (`initial_record`, `step`'s `record` field, parameters, refusal messages), and replaced "line" with "record" or "enactment". |
| E13 | Done | Removed historical dates and upstream platform decision-record references. |
| E14 | Done | Documented the two answer lists whose ordering follows slot order. |
| E15 | Done | Reworded missing/unexpected member diagnostics to state the fault (`"a transaction: 'out' is missing"`, `"a transaction: 'x' is not one of its members"`); mirrored in verdict diagnostics. |
| E16 | Done | Renamed `_names` → `_member_problems`, `_state` → `_seed_and_slots`, and returned a named pair `(found, value)` for lookups. |
| E19 | Done | Listed constants one per line with closed `OUTCOMES` and `REASONS` tuples (retaining plain strings for JSON serialization; ports can use enums). |
| E20 | Done | Replaced `set.intersection(*mentions)` with an explicit loop and documented "place" as an internal engine term. |
| M11, M12 | Done | Removed dead code: `charter.model.errors`, `JsonType`, `role_defs`, `visible_params`, `normalize_values`, `is_normalized_decimal`, `DECIMAL_PATTERN`, `is_content_hash`, `short_hash`, `canonical_timestamp`. Moved test-only `validate_out_values` and `accepts` to `tests/support.py`. |
| M14 | Done | Removed `@lru_cache`; compiled the eight fixed patterns into named constants and validated `Decimal(p, s)` digits via explicit counting (`has_digits`), cross-checked against the regex in tests. |
| M16 | Done | Rewrote number, decimal, and datetime canonicalizers as explicit algorithms requiring only shortest round-trip double digits (`shortest_digits`) from the host; verified against prior implementations on 600,000 values before removing legacy code. |
| M17 | Done | Implemented `string_text` with explicit escape rules verified against RFC 8785 §3.2.2.2. |
| M18 | Done | Dispatched `T?` schema generation directly on `T` using three explicit cases; published schemas unchanged. |
| M19, M20 | Done | Removed recursive generators, walrus operators, lambda tables, and tuple-keyed dicts; used named padding functions and documented where >64-bit integers are needed. |
| M21 | Done | Removed platform record/rule/Rust references in `model`, `engine`, and `document`; cited specification rule IDs (`PRO-`, `ROL-`, `PAR-`, `MSG-`). |
| M25 | Done | Removed Part II `@` annotations from Part I refusal messages (updating text in `nilable.json` and `private_production.json`). |
| M27 | Deferred | Uniform refusal text style; non-normative after E2. |
| M29 | Done | Unified `type_refusal` return structure and fixed `normalize_value` and `message_schema` docstrings. |
| M30 | Done | Replaced `int.__repr__` with a named helper and documented the optional fast path in `same_value`. |
| D6 | Done | Replaced generator-validation comprehensions with explicit loops. |
| D7 | Done | Standardized JSON type names (`"not a list"`, `"not null"`) via `kind_of`, removing Python type names. |
| D8 | Done | Consistently used "verdict" instead of "record" in the document reader and validator. |
| D9 | Done | Standardized hash access on `protocol.content_hash`, read once per function. |
| D10 | Done | Consolidated first-fault reporting, returned a named pair from `read_document`, and renamed `load_protocol_document` → `read_text` (`load` requires a safe verdict; `read` does not). |
| D11 | Done | Removed unused `Path` import and updated the module docstring to focus on protocol documents. |

### Design Choices Resolved (2026-11-26 to 2026-11-28)

| ID | Resolution |
|---|---|
| E2 | Engine problems are structured data (`{"problem": kind, "at": place}`) with five kinds (`missing`, `not expected`, `wrong type`, `another protocol`, `unknown message`) and a JSON path list. Human-readable sentences moved out of the engine to `charter.adapters.texts`. |
| E1 | Every list returned by the engine has a deterministic name-based order (verified in `tests/engine/test_order.py`); slots retained acceptance order (later replaced by canonical cell order). Published JSON Schema `required` lists are also sorted by name. |
| M5 | Canonical name sorting uses UTF-16 code units per RFC 8785 §3.2.3 (`sorted_names`); no existing hashes changed. |
| *(new)* | One canonical body per protocol: the document reader rejects any body not equal as JSON to its protocol's canonical form, reporting the first difference. |
| *(new)* | Protocol identifier grammar (`PRO-4`): one or more dot-separated segments, each starting with an ASCII letter followed by letters, digits, or `_`. Enforced on protocol, role, role-type, parameter, message, kind, and struct-field names. |
| E12 | Standardized on "record" for enactment state (`initial_record`, `step`'s `record` field, refusal text). |
| *(new)* | Renamed the composite value type from "record" to "struct" (`StructType`, `StructField`, `"struct"` in canonical form) so "record" refers solely to enactment state. |
| E17 | Flattened accepted outcomes to `{"outcome": "accepted", "message": name, "keys", "in", "out"}` so `message` is always a message name. Retained `step`'s `{"outcome": {"outcome": ...}, "record": ...}` nesting to keep self-tagged discriminators uniform across engine forms. |
| *(new)* | Renamed the type discriminator key in canonical bodies from `kind` to `type` (e.g., `{"type": "ref", "of": "Reviewer"}`), reserving "kind" exclusively for reference kinds (`kinds`). |
| *(new)* | Document refusals return structured rule IDs: `{"document": "accepted"}` or `{"document": "refused", "rules": [...]}` (`CONF-7`, 36 vectors in `tests/wire/vectors/refusals.json`). |
| A11 | Replaced the compiler's 17 legacy "section 27" error codes with specification rule IDs: `{"charter": "refused", "rules": [...]}` (`CONF-8`, `CONF-9`, 36 vectors in `tests/wire/vectors/charter_refusals.json`). |
| M3, M4 | Adopted RFC 8785's IEEE 754 double number model everywhere (`tests/wire/vectors/numbers.json`), eliminating `CanonicalFloat` and arbitrary-precision JSON number differences. |
| *(new)* | `Decimal` values must always be JSON strings (with or without declared precision/scale); JSON numbers are rejected and published schemas emit string patterns only. |
| A3 | Removed `keys { }` blocks and built-in `@fresh` from the charter language. |
| D1, V5 | Moved verdict structure and `shows_safe` to `charter.document.verdict`, severing the document/loader dependency on `charter.verifier`. |
| M23 | Restricted `Protocol` to hashed body content only; instructions, role-type metadata, and pass-through annotations live exclusively in document heads (`compile_documents`). |
| A1 | Specified the charter grammar in Appendix B of [specification.md](specification.md) and replaced `parsita` with a hand-written recursive-descent parser (49 syntax vectors in `tests/wire/vectors/charter_syntax.json`), verified against 127 texts and 50 compiled documents. `charter` now has zero runtime third-party dependencies. |
| *(new)* | Standardized internal `Protocol` list storage to canonical name order so protocols with the same hash are always equal values (resolving a hash/verdict mismatch found on `RelayRows`). |
| M1 | Moved `Protocol` construction and canonical form to `charter.model.protocol`, computing `content_hash` eagerly at build time and eliminating `cached_property` and circular imports. |
| M2 | Replaced `__post_init__` and `object.__setattr__` hooks across all 13 model classes with explicit constructors; document reader now validates every member's JSON type before constructing model objects (and accepts `12.0` as integer `12`). |
| M24 | Aligned model field names with the specification: unified `Adornment` enum, `external` on protocol parameters, `adornment` on message parameters, and `type` for parameter types. |
| A10 | Renamed AST type classes to `*Expr` (`NameExpr`, `OptionalExpr`, `ListExpr`, `StructExpr`, `RefExpr`, `EnumExpr`, `DecimalExpr`) and unified list-element naming on `item`. |
| E6 | Consolidated key-integrity and home-key computation into `KeyIntegrity` in `charter.model.integrity` (cross-checked on 33,763 small protocols). |
| M13 | Moved `synthetic.py` to `charter.verifier.synthetic` and `Violation`/`Severity` to `charter.verifier.verify`; `KeyIntegrity` returns `KeyIntegrityViolation`. |
| M9 | Split `charter.model.schema` into `patterns.py`, `check.py`, `normal_form.py`, and `charter.adapters.json_schema`; narrowed `identity.py` to canonical JSON and hashing. |
| A9 | Removed 15 duplicated Section 5 checks from the compiler; model refusals carry `subject` so the compiler still pinpoints exact source lines. |
| D3 | Specified document-text restrictions (strict JSON, no duplicate keys, no `NaN`/`Infinity`, no lone surrogates in body or head, maximum nesting depth of 64). |
| E3 | Simplified `conflict` collisions to `{parameter, message, keys}`, removing `SlotReference`. |
| M8 | Replaced string scalar names with a 12-member `Scalar` enum; `ScalarType` and `EnumType` validate invariants in their constructors. |
| M10 | Moved charter type formatting (`describe_type`) out of `charter.model` into `charter.ail.printer`, completing Part I / Part II separation. |

### Status of Remaining Structural Items After the Readability Pass (2026-11-28)

| ID | Still Open? | Notes |
|---|---|---|
| E3 | Closed | TypedDicts in `charter.engine.types`; collisions flattened to `{parameter, message, keys}`. |
| E5 | Closed | `Engine` computes rules once; per-message `MessageRules` replaces parallel dicts; `MSG-8` (2026-11-29) moved key-integrity refusal into the model. |
| E6 | Closed | Single `KeyIntegrity` implementation in `charter.model.integrity`. |
| E21 | Closed | `decide` delegates each stage to a named method. |
| M7 | Closed | All type dispatches use exhaustive `match`/`case` statements; types serialize themselves. |
| M8 | Closed | 12-member `Scalar` enum with constructor validation. |
| M9 | Closed | Split into `patterns`, `check`, `normal_form`, `identity`, and `adapters.json_schema`. |
| M13 | Closed | Verifier-only modules moved out of `charter.model`. |
| M22 | Closed | One check function per Section 5 rule, named by rule ID in specification order. |
| M24 | Closed | Standardized on `Adornment`, `external`, `adornment`, `type`. |
| M28 | Closed | Final scalar regex patterns pinned in `tests/wire/vectors/scalars.json`. |
| D3 | Closed | All five text restrictions plus exact depth limit of 64 specified and enforced. |
| A9 | Closed | 15 duplicated rules removed from compiler; 4 charter-parse rules retained. |
| A10 | Closed | AST type nodes renamed to `*Expr`. |
| V1 | Closed | Resolved by D1/V5; only examples and tests cross the boundary. |
| V3 | Intentionally left | Nested functions and lambdas were removed; budget exceptions, generators, and frozen-set state keys were retained because only one reference verifier is planned. |

Additional items discovered during the readability pass:
- Flattening an included library protocol previously swapped `self.source`, causing misattributed error line numbers (fixed 2026-11-28 by storing source text alongside positions).
- Verdict budgets written as `3000.0` in in-memory JSON were previously rejected (fixed 2026-11-28).
- Document heads with `"verdicts": []` are normalized to omit the empty member.
- Legacy platform references remained in docstrings of `charter.ail` (9 sites) and `charter.verifier` (193 sites).

---

## 1. Executive Summary (at Commit `6f98acb`)

1. **Strong architectural baseline:** The engine is ~540 lines of pure functions over JSON-shaped data with no module-level state and clean dependency directions (with one exception). Porting friction is concentrated in expression clarity and a few places where Python semantics leak into observable outputs.
2. **Python semantics leak into outputs (E1, E2, M3, M5):** Problem strings embed Python `repr` (`True`, `None`, `{'a': 1.0}`) and Python type names; numbers follow Python's arbitrary-precision int/float split (and accept `inf`); list orderings (`supply`, templates) depend on in-memory `Protocol` construction order, yielding different answers for two objects with the same hash; canonical sorting uses code points rather than RFC 8785 UTF-16 code units.
3. **Loader depends on the full verifier (D1):** `charter.document` imports `charter.verifier.verdict`, pulling in the search engine and constraint solver solely to validate verdict structure.
4. **Python-specific model internals (M1, M2, M4):** Validation via `__post_init__` mutating frozen dataclasses with `object.__setattr__`, five `cached_property` attributes with lazy imports to break circularity, and a `float` subclass (`CanonicalFloat`) acting as a canonical-JSON marker have no clean equivalents in statically typed languages.
5. **Upstream platform archaeology in comments and docstrings:** 103 decision-record references, 125 legacy rule numbers, 51 lines referencing a Rust twin, and obsolete section numbers that collide with [specification.md](specification.md), while zero current specification rule IDs (`PAR-1`, `MSG-5`, …) appear in code.
6. **Total count:** 91 findings (17 defects, 48 clarity issues, 26 design choices), with 62 located in the three core packages a port must reproduce (`engine`, `model`, `document`).

Category codes in Section 3: **A** = hard to port mechanically; **B** = unclear abstraction; **C** = misleading code or documentation. "(verified)" indicates behavior confirmed by executing a read-only probe script at `6f98acb`.

## 2. Finding Counts

| Package | A (Hard to Port) | B (Abstraction) | C (Misleading Text) | Total | Defect | Clarity | Design Choice |
|---|---|---|---|---|---|---|---|
| `charter.engine` | 8 | 7 | 6 | 21 | 2 | 13 | 6 |
| `charter.model` | 15 | 9 | 6 | 30 | 5 | 13 | 12 |
| `charter.document` | 5 | 4 | 2 | 11 | 3 | 6 | 2 |
| `charter.ail` | 9 | 5 | 4 | 18 | 6 | 9 | 3 |
| `charter.adapters` | 1 | 1 | 1 | 3 | 0 | 3 | 0 |
| `charter.driver` | 1 | 1 | 1 | 3 | 1 | 2 | 0 |
| `charter.verifier` (sampled) | 1 | 3 | 1 | 5 | 0 | 2 | 3 |
| **Total** | **40** | **30** | **21** | **91** | **17** | **48** | **26** |

## 3. Detailed Findings

### 3.1 `charter.engine` (`src/charter/engine/__init__.py`)

**E1 · A · defect · high · lines 139, 320–326, 423, 431–440, 448; `adapters/schemas.py` 65–66**
`supply`, templates, `reasons`, and key choices inherit the in-memory order of `protocol.messages` and `m.parameters`. That order is not part of protocol identity: the compiler preserves charter order while the document reader groups `in`, `out`, `nil` alphabetically. *(verified)* Compiling a charter and reloading its document produces identical hashes, yet `supply` is `['id','x','w']` versus `['id','w','x']`, causing `supply_schema` to reject the first template against the reloaded protocol. **Fix:** Define a single canonical order derived solely from protocol identity for every list the engine returns.

**E2 · A · design choice · high · lines 230, 239, 246, 249, 258; `model/schema.py` 293, 306, 327, 329, 332, 340**
`malformed` outcomes return `problems` as prose strings built with `{value!r}`, while `CONF-2` compares outcomes as JSON values. *(verified)* Outputs include `"$.out.id: True is not of type 'String'"` and `"{'a': 1.0}"`, forcing ports to emulate Python `repr`. **Choice:** Make problems structured data (code, path, names) outside string comparison, or specify canonical JSON formatting and exact message templates.

**E3 · B · design choice · medium · lines 334, 352, 356, 368, 385, 387**
Outcomes are built as ad-hoc dict literals across six sites without centralized schema declarations. A collision's `slot` field holds only `message` and `keys`—not a full slot as defined on line 13. **Fix:** Use named constructors/types per outcome and avoid overloading `slot`.

**E4 · C · clarity · medium · lines 29–30, 125**
Docstrings claim the engine reads the protocol hash without computing it, but `Protocol.content_hash` is a `cached_property` (`model/models.py` 476–485) whose first access runs canonicalization and SHA-256 inside the engine call. See M1.

**E5 · B · design choice · medium · lines 120–177**
`_Rules` stores six parallel message-keyed dicts (`taken`, `supplied`, `carried_keys`, `produced`, `read`, `minted`), mixes table construction with key-integrity validation (lines 152, 156), and claims to be "worked out once" (line 121) despite being rebuilt on every public function call. **Fix:** One per-message record, separate validation, and accurate caching/documentation.

**E6 · B · design choice · medium · lines 147–158; `model/integrity.py` 32–104; `verifier/history.py` 174–194**
Key integrity and parameter homes are implemented independently in three places with three diagnostic wordings. **Choice:** Consolidate on the model's implementation or keep engine validation isolated.

**E7 · A · clarity · medium · lines 432–440**
`for chosen in product(*choices): keys = dict(zip(taken, chosen, strict=True))` relies implicitly on `itertools.product` for template ordering (last key varies fastest) and for yielding one empty tuple when `taken` is empty (required so messages minting all keys are offered). **Fix:** Replace with an explicit loop and document both invariants.

**E8 · A · clarity · medium · lines 151, 215–218, 348–349, 518, 521**
Multi-purpose expressions: `setdefault` side effects inside an `if` condition (151), walrus operator inside a filtered comprehension (215–218), building a list only to take `[0]` (348), and nested `any(... all(...))` checks (518, 521). **Fix:** Explicit loops and named boolean helpers.

**E9 · A · clarity · low · lines 316–317**
`known` is a read-only closure over `view`, `m`, and `candidate`. **Fix:** Lift to a module-level function taking explicit arguments.

**E10 · B · clarity · low · lines 176, 431, 359–363, 441–445, 117, 471–472**
`rules.taken[name]` is recomputed inline twice (176, 431); input-value lookup loops are duplicated (359–363, 441–445); template member validation is duplicated in `adapters/schemas.py` (49, 55–56). **Fix:** Extract shared helpers.

**E11 · A · defect · low · lines 398–407, 464–475**
`apply` and `fill` omit shape validation: missing `outcome` raises `KeyError`, and non-object `keys` in a template raises `TypeError` *(verified)*, whereas other entry points raise descriptive `ValueError`s. **Fix:** Validate argument structures consistently.

**E12 · C · clarity · medium · throughout; lines 1, 7–12, 180–215, 264**
Terminology drift: Section 4 defines "record", but the engine uses `state` (`initial_state`, refusal strings) and "line", and references Part II syntax (`@external`), violating Section 1.2's Part I/Part II boundary. **Fix:** Standardize on "record", "enactment", and "external parameter".

**E13 · C · clarity · low · lines 3, 10, 27, 76–78**
Inline decision dates and references to upstream "record 0040" cannot be resolved within this repository.

**E14 · C · clarity · low · lines 16–17**
Claims no rule reads slot order, yet `enabled` key-choice order (435–438) and `collisions` order (373) both depend on it.

**E15 · C · clarity · low · lines 240–241**
Missing/extra member diagnostics state the rule rather than the violation (`"a transaction has 'keys'"`, `"a transaction has no 'x'"` *(verified)*), reading backwards relative to `_names` (`"a value for 'x' is required"`). Same pattern in `verifier/verdict.py` 127, 130.

**E16 · B · clarity · low · lines 180, 228, 262, 282**
Misleading helper names and return shapes: `_names` returns problems, `_state` validates and unpacks, and `_value` returns an unnamed `(found, value)` tuple indexed as `[1]` without inspecting `[0]`.

**E17 · C · design choice · medium · lines 387, 403–406, 413; `driver/__init__.py` 132**
Self-nested member names: `result["outcome"]["outcome"]` in `step` and `outcome["message"]["message"]` in accepted outcomes.

**E18 · A · clarity · low · lines 304, 446, 486, 496, 499, 503, 508–509, 513–514**
Implicit truthiness (`[seed] if seed else []`), length comparisons (`len(read) < len(rules.read[name])`), and dict-view set operators (`rules.entry <= c.keys()`, `a.keys() & b.keys()`) encode domain predicates implicitly. See P6.

**E19 · A · clarity · low · lines 103–112**
The five outcomes and four refusal reasons are loose string constants (five unpacked from a tuple) rather than closed enumerations.

**E20 · B · clarity · low · lines 159–170**
`place` extends parameter home to external non-keys (not defined in Section 5.5) and uses `set.intersection(*mentions) if mentions else set()`.

**E21 · B · design choice · low · lines 330–387**
`_decide` runs six sequential stages inline; splitting each stage into a named method improves readability and port structure.

---

### 3.2 `charter.model` (`src/charter/model/`)

**M1 · A · design choice · high · `models.py` 476–485, 628–658**
Five `cached_property` descriptors mutate frozen dataclasses on first read, and `content_hash` uses an inline import of `charter.model.identity` to break a module cycle. **Options:** Compute hash eagerly in a constructor layer above `models` and `identity`, or pass `(protocol, hash)` explicitly.

**M2 · A · design choice · high · `models.py` 24–39, 67–496**
Eleven classes validate inside `__post_init__`; five mutate frozen fields via `object.__setattr__`; `Protocol` iterates over field names with `getattr`; type validation is split inconsistently between `document` and model constructors. **Fix:** Explicit builder/constructor functions and full JSON-kind checking in the document reader.

**M3 · A · defect · high · `schema.py` 277–303, 401–412; `values.py` 35–44; `identity.py` 208–213, 276–306; `document/__init__.py` 129; `verifier/verdict.py` 133**
Python's number model leaks into observable behavior *(verified)*: `inf` is accepted as `Float`; `12345678901234567890123` normalizes losslessly for `Decimal` rather than as an IEEE 754 double; `same_value(2**53 + 1, float(2**53 + 1))` is `False`; `"precision": 10.0` is rejected as non-int; refusal strings format ints and floats differently (`100000000000000000000` vs. `1e+20`). **Fix:** Specify a single JSON number model and enforce it on ingress.

**M4 · A · design choice · high · `identity.py` 171–183, 214–220, 323–334; `schema.py` 409–410**
`CanonicalFloat` is a `float` subclass checked via `getattr(type(value), "__canonical_float__", False)`. Round-tripping a state through JSON strips the subclass and causes `canonical_json` to raise `TypeError` *(verified)*. **Options:** Drive canonical serialization from declared types, or unify number handling under IEEE 754 doubles (RFC 8785).

**M5 · A · defect · medium · `identity.py` 34–38, 107, 116, 134, 152, 162, 167, 224**
Docstrings cite RFC 8785 while sorting with Python's `sorted` (Unicode code points). RFC 8785 §3.2.3 sorts by UTF-16 code units, which diverges whenever characters in `U+E000`–`U+FFFF` are compared against characters above `U+FFFF` *(verified)*. **Fix:** Use a single named comparator matching RFC 8785 §3.2.3.

**M6 · B · defect · medium · `models.py` 111–117, 141–148, 360, 392, 460–461; `document/__init__.py` 144–147**
Despite claiming all protocol rules live in the model, *(verified)* the model accepts duplicate struct field names (making canonicalization order-dependent), duplicate enum values (rejected only by the compiler), and protocol parameters with `is: "nil"` (silently behaving like `out` with a different hash).

**M7 · A · design choice · medium · `models.py` 151–167, 265–292; `identity.py` 87–110; `schema.py` 168–228, 309–353, 380–419, 507–520; `synthetic.py` 45–112**
`ParamType` is an untagged union dispatched across ten `isinstance` chains, six of which fall through to an implicit default ("otherwise record") rather than rejecting unknown variants. **Fix:** Exhaustive tagged dispatch.

**M8 · B · design choice · medium · `models.py` 45–72, 279–285**
`ScalarType` discriminates 12 scalars by string literals (~25 call sites), derives the valid set via `typing.get_args`, and carries `precision`/`scale` fields that are invalid for 11 of the 12 scalars. **Fix:** Enumerate scalars explicitly.

**M9 · B · design choice · medium · `schema.py`; `identity.py`**
`schema.py` mixes five concerns (value checking, normalization, regex patterns, JSON Schema generation, and charter-syntax type printing); `identity.py` mixes protocol canonicalization, general canonical JSON, and decimal/timestamp normalization. **Fix:** Split by responsibility and move JSON Schema generation to `charter.adapters`.

**M10 · B · design choice · high · `schema.py` 507–527; `engine/__init__.py` 258; `ail/printer.py` 26**
`describe_type` formats types in Part II charter syntax (`Decimal(10, 2)`, `T?`, `Ref<K>`), leaking Part II into Part I engine problem texts. Resolved once E2 replaces text with structured problem data.

**M11 · C · clarity · medium · `errors.py`**
Docstrings reference "the wire's refusals", "the team engine", "the HTTP surface", and "(spec 6.10)". `WireError` and `NotEnabled` are unused; `InvalidValues` is raised only by unused `validate_out_values`.

**M12 · B · clarity · medium · `schema.py` 356–359, 422–442, 474–504; `models.py` 21, 154, 632–658; `identity.py` 75, 83, 318–320, 371–382**
Dead exports with no callers in `src/`: `validate_out_values`, `normalize_values`, `accepts`, `JsonType`, `role_defs`, `visible_params`, `is_normalized_decimal`, `DECIMAL_PATTERN`, `is_content_hash`, `short_hash`.

**M13 · B · design choice · medium · `integrity.py`, `synthetic.py`**
Both modules exist solely for verifier clients (`Violation`, `Severity`, `safety:key_integrity`, synthetic value generation) despite sitting in `charter.model`.

**M14 · A · clarity · medium · `schema.py` 262–274, 298**
Unbounded module-level `@lru_cache(maxsize=None)` on `_ecma_regex`, while `Decimal(p, s)` compiles a regex on every value check. **Fix:** Precompile fixed scalar regexes as constants and check decimal digit bounds directly.

**M15 · A · defect · low · `identity.py` 292, 320**
`_PLAIN_DECIMAL_RE` and `_DECIMAL_RE` end with `$` instead of `\Z`, accepting trailing newlines (`normalize_decimal("1.50\n") == "1.5"` *(verified)*) that `schema.py` rejects.

**M16 · A · clarity · medium · `identity.py` 248–273, 276–315, 337–358**
`float_text`, `normalize_decimal`, and `normalize_datetime` rely on Python's `decimal` and `datetime` formatting internals (and accept host `Decimal` objects). **Fix:** Implement directly as string/digit algorithms needing only shortest round-trip double formatting from the host.

**M17 · A · clarity · medium · `identity.py` 207, 230**
Canonical string serialization delegates to `json.dumps(value, ensure_ascii=False)` without stating escape rules; other languages' default JSON encoders escape `<`, `/`, or `U+2028`. **Fix:** Explicit string-escaping function matching RFC 8785 §3.2.2.2.

**M18 · A · clarity · medium · `schema.py` 204–216, 242–249**
`T?` schema generation inspects the rendered JSON Schema of `T` rather than `T` itself; `_digits_schema` relies on dict key insertion order.

**M19 · A · clarity · medium · `models.py` 157–167, 291; `synthetic.py` 22–29; `integrity.py` 64–70, 83**
Idioms that port poorly: recursive `yield from` (`ref_types`), walrus inside `next(...)`, lambda dispatch table, tuple-keyed dicts controlling output order, and single-item destructuring `[(home, home_messages)] = homes.items()`.

**M20 · A · clarity · low · `synthetic.py` 19, 27, 41–42, 80**
`10**precision` (up to precision 38) overflows 64-bit integers; nested format strings (`{...:0{scale}d}`) and `[x] * n` (low priority, verifier-only).

**M21 · C · clarity · medium · all files (see P2)**
Stale upstream references: `Spec v0.3, appendix C`, `charter.core.identity`, `charter-wire`, `tests/core/test_canonical_json.py`, `spec 0.4 R-9.11`, `record 0026`, Rust plane notes; `_check_rules` (509–626) checks ~20 Section 5 rules without citing any specification rule ID.

**M22 · B · design choice · medium · `models.py` 389–420, 509–626**
A 115-line `_check_rules` function validates ~20 rules in an undocumented first-failure order. Splitting into one function per rule ID maps specification, code, and test vectors directly.

**M23 · B · design choice · medium · `models.py` 199, 383, 443; `document/__init__.py` 163–228**
`Protocol` stores unhashed head metadata (message instructions, role-type bodies, pass-through annotations), allowing unequal `Protocol` instances with identical hashes and complicating document reading.

**M24 · C · design choice · medium · `models.py` 190–221, 360–365, 636–638**
Naming mismatches against the specification: `Designation` duplicates `ail.ast.Adornment`; "external" is tested as `p.is_ is Designation.IN` in 8+ places; role-type metadata is variously called `metadata`, "body", and "entries"; `datatype` vs. `type`; `key_params` returns definitions rather than names.

**M25 · C · clarity · low · `models.py` 310, 348–352, 575–577, 606, 619**
Part I refusal messages use Part II charter syntax (`@external`, `@nilable`, `@personal`).

**M26 · C · defect · low · `models.py` 7, 215, 383–401**
Claims inputs are defensively copied, but parameter `annotations` stores the caller's dict reference directly.

**M27 · C · clarity · low · `models.py` 202–203, 391, 401, 540, 566, 575; `identity.py` 243, 306**
Inconsistent capitalization, subject naming, and value formatting across refusal messages (see P1).

**M28 · A · design choice · low · `schema.py` 78–162**
~30 module-level regex fragments composed via f-strings at import time; the final rendered patterns appear in published schemas and should be pinned by vectors (`tests/wire/vectors/scalars.json`).

**M29 · B · clarity · low · `schema.py` 309–353, 380–394, 445–454**
Mixed return styles in `type_refusal`, truncated docstring in `normalize_value`, and stale docstring in `message_schema`.

**M30 · A · clarity · low · `identity.py` 213, 257, 300; `values.py` 35–38**
`int.__repr__` / `float.__repr__` bypass subclass overrides; `same_value` has a redundant fast path that ports can omit.

---

### 3.3 `charter.document` (`src/charter/document/__init__.py`)

**D1 · B · design choice · high · line 58**
`from charter.verifier.verdict import shows_safe, verdict_problem` pulls the entire verifier into `charter.document` (and transitively into `charter.ail`) for two tiny functions (5 and 24 lines) plus three verdict strings. **Fix:** Move verdict schema/check functions to `charter.document` or a shared minimal module.

**D2 · B · defect · medium · lines 280–290, 349–352; `ail/__init__.py` 80–87**
No single function satisfies `CONF-4` end-to-end: `load` checks for a safe verdict on pre-parsed dicts (missing duplicate JSON keys), while `load_protocol_document` parses text and checks duplicate keys without checking verdicts. **Fix:** Reserve `load` for full `CONF-4` loading from text; name non-verdict parsers `read`.

**D3 · A · design choice · medium · lines 340–352**
Duplicate-key rejection relies on Python's `object_pairs_hook`, while `json.loads` accepts non-standard `NaN` and `Infinity` by default. Many JSON libraries silently take the last duplicate key, so the specification must state text-parsing requirements explicitly.

**D4 · A · defect · low · lines 200, 210, 214, 225**
Non-string names are used as dict keys without prior type checks: *(verified)* a list-valued message `name` raises `TypeError: unhashable type` instead of `ValueError`.

**D5 · A · defect · low · line 129**
`t.get("precision")` treats explicit `null` as absent *(verified)*, accepting `"precision": null, "scale": null` under the same hash as omitted fields.

**D6 · A · clarity · medium · lines 138–141, 173–176, 211–215, 224–227**
Comprehensions iterating over validating generators and shadowing loop variables. **Fix:** Explicit loops.

**D7 · A · clarity · low · lines 102, 114, 123, 270**
Refusal texts leak Python type names (`"an object is expected, not NoneType"`).

**D8 · C · clarity · medium · lines 253–265, 287; `verifier/verdict.py` 1, 119–148**
Calls verdicts "records", giving "record" four conflicting meanings alongside enactment records, `RecordType`, and upstream decision records.

**D9 · B · clarity · low · lines 238, 286, 333–335**
Three different idioms for reading a protocol's hash (`content_hash(protocol)`, `protocol.content_hash`, `head["hash"]`).

**D10 · B · clarity · low · lines 77–115, 268–271, 293, 320–332**
Unnamed `(required, optional)` set tuples, overlapping `_object`/`_list`/`_members` checks, six repeated sort-and-report-first snippets, and an unnamed tuple returned by `read_document`.

**D11 · C · clarity · low · lines 3, 54**
Unused `Path` import; module docstring opens by describing Part II charter syntax.

---

### 3.4 `charter.ail` (`src/charter/ail/`)

**A1 · A · design choice · high · `grammar.py` 20–23, 71–160, 206–306, 312–394, 423–434**
Parser-combinator implementation (`parsita`) using overloaded operators, metaclass-evaluated class bodies, closures (`_tag`), untyped positional tuple unpacking, library internals, and regex-`repr` scraping in `_describe`, with no written grammar in Appendix B. **Choice:** Publish Appendix B as the normative grammar and/or replace with a portable hand-written recursive-descent parser.

**A2 · A · defect · medium · `grammar.py` 185–203, 322**
`_literal` probes `int()` then `float()` via exception handling even though the grammar already classified the token; *(verified)* bare words `inf` and `NaN` parse as floats while `yes` parses as a string.

**A3 · C · defect · medium · `grammar.py` 1–4, 355–356; `ast.py` 164–170, 232; `compiler.py` 68–91, 485–498; `model/models.py` 295**
Claims no extension blocks exist, yet *(verified)* `keys { Turn(id); }` parses and is ignored; `@fresh` is silently accepted; arguments on `@key`, `@external`, `@private`, and `@nilable` are silently ignored (`@key(zzz)`, `@private(1)`), whereas `@personal(1)` is refused; protocol-level `///` comments are stored unused.

**A4 · C · defect · medium · `compiler.py` 18–19**
Promises all errors are `CharterError` with code and span, yet *(verified)* single-role protocols, messageless protocols, external parameters without external keys, `weight: nan`, and `@r(NaN)` escape as raw `ValueError`s.

**A5 · A · clarity · high · `compiler.py` 530–695**
`_compose` is 165 lines with five nested closures mutating six outer tables. **Fix:** Extract a state struct/class with named methods.

**A6 · A · clarity · high · `compiler.py` 169, 203, 228–248, 420–428**
`_origin` keys on object identity (`id(declaration)`), and `self.source` is temporarily mutated in `try`/`finally` blocks as a hidden parameter for `_error`. **Fix:** Pair declarations with their source text and pass explicitly.

**A7 · A · clarity · medium · `compiler.py` 136–137, 605–606, 655–677, 736–748**
Relies on Python dict insertion order to define output role/parameter order. **Fix:** Track order explicitly with lists alongside lookup maps.

**A8 · B · clarity · medium · `compiler.py` 119, 127, 313–321, 513, 540–603, 624, 643, 673**
Untyped positional tuples (`(kind, namespace, local)`), sentinel `""` for no namespace, 10-argument positional `_Param` construction, repeated dict↔sorted-tuple annotation conversions, and union-typed `_digits` return (`refusal or (precision, scale)`).

**A9 · B · design choice · medium · `compiler.py` 462–528, 697–731; `model/models.py` 389–420, 509–626**
Section 5 protocol rules are duplicated in the compiler with different wording to preserve source positions. **Choice:** Delegate to model validation (with subject metadata for source positions) or share canonical rule implementations.

**A10 · B · design choice · medium · `ast.py` 27–72, 90–93; `compiler.py` 30–60, 111, 306–309, 351, 362**
AST and model share five identical class names (`OptionalType`, `ListType`, `RecordType`, `RefType`, `EnumType`), forcing aliased imports; list element fields are `inner` vs. `item`; expanded AST types reuse unexpanded classes with `# type: ignore`.

**A11 · B · clarity · medium · `compiler.py`; `errors.py` 3, 29**
Seventeen unenumerated error-code string literals across 62 raise sites citing non-existent "Spec section 27", with mismatched codes (e.g., `UnknownType` for cyclic definitions, `KeyConflict` for missing `@key`, `TypeMismatch` for optional keys).

**A12 · A · defect · low · `compiler.py` 510; `grammar.py` 314; `model/models.py` 181, 300**
Role-argument validation uses Python's `str.isidentifier()` rather than the charter identifier grammar *(verified)* (`@role(_x)` gives `UnknownRole` while `@role(1x)` gives `InvalidAnnotation`); identifier regex is defined four times.

**A13 · C · clarity · medium · `printer.py` 11, 96**
Claims compact JSON for annotation arguments, but *(verified)* prints Python's default spaced JSON (`@retention({"a": [1, 2], "days": 30})`).

**A14 · A · defect · low · `__init__.py` 66, 87**
`Path.read_text()` called without `encoding="utf-8"`, making reads locale-dependent.

**A15 · C · clarity · medium · `grammar.py`; `ast.py`; `compiler.py`**
References obsolete "spec v0.3, sections 5–10 and 16", a UI highlighter path (`studio/src/lib/charter-language.ts`), outdated `@external` comments, and numbered comment steps skipping step 3.

**A16 · A · defect · low · `grammar.py` 65, 116–131, 152–154; `compiler.py` 444–460**
Uses Python's Unicode-aware `\s` (accepting non-breaking spaces *(verified)*) and `\b`, regex lookahead in whitespace skipping, a `for`/`else` loop in `_Balanced`, and permissive `json.loads` on annotation arguments (allowing `NaN` and duplicate keys *(verified)*).

**A17 · B · clarity · low · `compiler.py`; `ast.py`; `errors.py`; `printer.py`; `__init__.py`**
Duplicate constant aliases (`KNOWN_ANNOTATIONS`, `BUILTIN_TYPES`), dead helpers (`Module.protocol`, `CharterError.with_source`, `compile_module`), printer importing the parser library for two constants, an 80-line `_collect_declarations`, and a Python-kwarg error message (`"pass name="`).

**A18 · A · clarity · low · `printer.py` 40, 61–65; `compiler.py` 302; `__init__.py` 50**
Uses `repr` for numbers, spreads three generators into a tuple inside a comprehension, uses `next(v for i, v in enumerate(...) if v in ...[:i])`, and variadic `*sources`.

---

### 3.5 `charter.adapters` (`src/charter/adapters/schemas.py`)

**AD1 · B · clarity · low · lines 49–71**
Duplicates template member validation from the engine (E10); `_message` conflates validation and lookup.

**AD2 · C · clarity · low · lines 9–11, 16–17**
Contains historical decision commentary and references "the message schema the front end publishes", which names no module in this repository.

**AD3 · A · clarity · low · lines 62, 100–104**
Generator-based lookup (`next(...)`) and dict comprehension filtering; template ordering check tied to E1.

---

### 3.6 `charter.driver` (`src/charter/driver/__init__.py`)

**DR1 · A · defect · low · lines 110–136**
`drive` and `run` are generators, deferring mapper validation until first iteration *(verified)* (`drive("nonsense", [])` returns a generator instead of raising eagerly like `hop`).

**DR2 · B · clarity · low · lines 53, 132, 135**
Registrations are untyped triples; line 132 hardcodes `"accepted"` instead of using the exported constant `ACCEPTED`; line 135 invokes mappers an extra time solely to detect limit exhaustion and discards the result.

**DR3 · C · clarity · low · lines 3–4, 35**
Contains historical attribution notes and uses "transducer", which is not a specification term.

---

### 3.7 `charter.verifier` (`src/charter/verifier/`, sampled)

**V1 · B · design choice · high · package boundary**
`charter.verifier` imports only `charter.model` (`models`, `values`, `identity`, `integrity`, `synthetic`). Only one external line (`document/__init__.py:58`, D1) imports back into the verifier (aside from engine tests comparing against `verifier.history`).

**V2 · B · clarity · low · cross-module private imports**
`line_safety.py` imports `search._rounds_there_are`; tests and scripts reach into `document._type`, `schema._ecma_regex`, `_machine`, `_by_constraints`, `history._home`, `engine._view`, and `engine._Rules`.

**V3 · A · design choice · low · verifier idioms**
45 frozen dataclasses and string enums port cleanly, whereas control-flow exceptions (`Refused`, `Spent`, `ReplayError`, `NoVerdict`), mutable search state, nested closures, 10 generators, frozen-set dict keys, and custom `Instance.__eq__`/`__hash__` do not. Acceptable to leave as-is since only one reference verifier is planned.

**V4 · C · clarity · medium · all files**
Across ~5,300 lines: 76 upstream decision-record references, 109 legacy rule numbers, 39 Rust-twin notes, 33 obsolete section references, and citations to `docs/agent-protocol-language-spec-v0.4-draft.md` (already tracked in [borrowed.md](borrowed.md)).

**V5 · B · design choice · medium · `verdict.py`**
Combines verdict generation (requiring the full verifier) with verdict schema validation (needed by the loader). Mirror of D1.

---

## 4. Recurring Patterns

**P1. Ad-hoc refusal strings using Python formatting.**
`{...!r}` appears 49 times across packages (`engine` 8, `model` 23, `document` 6, `ail` 4, `adapters` 2, `driver` 3, `verifier` 3), plus 6 `type(value).__name__` calls across 153 raise sites. Resolve via structured data (E2) or centralized JSON value formatting.

**P2. Upstream platform terminology in docstrings and comments.**

| Package | `record 00NN` | `R-n.n-n` | Rust / `charter_wire` / `charter.core` | Old Section Refs | Inline Dates |
|---|---|---|---|---|---|
| `engine` | 1 | 0 | 0 | 0 | 4 |
| `model` | 23 | 10 | 12 | 25 | 5 |
| `document` | 0 | 0 | 0 | 0 | 0 |
| `ail` | 3 | 6 | 0 | 25 | 2 |
| `adapters`, `driver` | 0 | 0 | 0 | 0 | 2 |
| `verifier` | 76 | 109 | 39 | 33 | 1 |

Replace with [specification.md](specification.md) rule IDs and paper citations (`[BSPL L3]`, `[LoST III-C]`); keep provenance history in [borrowed.md](borrowed.md) and [founding.md](founding.md).

**P3. `isinstance` chains over untagged unions.**
Ten functions over `ParamType`, `_type` in `document`, and three over `TypeExpr` in `compiler`. Resolve via tagged `match`/`case` dispatch (M7).

**P4. Inconsistent host-language JSON type checks.**
`bool`-is-not-`int` guards appear in 9 places; arrays are checked as `list` in some modules and `(list, tuple)` in others; objects as `Mapping` vs. `dict`; keys coerced via `str()`. Centralize JSON kind predicates in one module.

**P5. Multi-concern one-liners.**
~20 dense expressions across core packages (e.g., `engine/__init__.py:518`, `document/__init__.py:138–141`, `model/models.py:291`). Unroll into explicit loops and named booleans.

**P6. Truthiness and set operators encoding domain rules.**
~25 sites using collection truthiness, `x or y` fallbacks (risking false negatives on empty strings/lists), and dict-view set operators. Replace with explicit emptiness/absence/subset checks.

**P7. Unspecified sort orders.**
Plain `sorted(...)` and `key=lambda x: x.name` across `identity.py`, `engine`, `document`, and `printer.py`. Standardize on M5's RFC 8785 comparator.

**P8. Computed or mutable module-level globals.**
Compiled regexes, mutable constant sets/dicts, and import-time computed strings/sets (low impact except M1's `cached_property` and M14's `@lru_cache`).

## 5. Patterns to Preserve

- **Engine API:** Pure functions taking and returning plain JSON values (`apply` and `fill` needing no protocol at the time of audit), with no module state or decorators.
- **Engine/verifier isolation:** Engine never imports reference rules; tests cross-check them.
- **`model/values.py`:** Explicit kind-by-kind JSON value equality with clear rationale for avoiding host equality.
- **`*_refusal` pattern:** Pure functions returning an optional error reason with single-source wording.
- **`canonical_form` and `canonical_json`:** Explicit hand-written recursive serialization rather than option-heavy library wrappers.
- **Document shape tables:** Declarative required/optional member tables (`_members`).
- **`ail/ast.py`:** Frozen tuple-backed records mapping cleanly to sum/product types.
- **Portable scalar regexes:** No lookaround or shorthand classes, with explicit `\Z` vs. `$` documentation.
- **Clean dependency DAG:** `model` has no internal dependencies; `engine` and `verifier` depend only on `model`; `document` is independent of `ail`; core never imports `adapters` or `driver` (modulo D1).
- **Safe Python hygiene:** No mutable default arguments, `**kwargs` magic, or non-library metaclasses; absolute imports throughout.

## 6. Audit Scope and Limitations

- **Verifier coverage:** Read in full: `verdict.py`. Sampled: `history.py` (lines 1–260), `search.py` outline, `constraints/sets.py` exception sites, `runs.py` classes. Unread: `verify.py`, `analysis.py`, `rounds.py`, `line_safety.py`, remaining `constraints/` modules (counts obtained via text search).
- **Tests, examples, experiments:** Scanned only for private-symbol imports.
- **Execution:** Full test suite was not run during the initial audit; read-only probe scripts verified all items marked "(verified)" without modifying the repository.
- **Out of scope:** Semantic correctness of engine rules, BSPL/LoST theory, and runtime performance. At commit `6f98acb`, Sections 6–10 and 14–15 of [specification.md](specification.md) were not yet drafted, leaving normativity of list orderings, problem strings, and outcome field names (E1, E2, E17, M10) to subsequent specification decisions. RFC 8785 §3.2.3 (M5) and §3.2.2.2 (M17) were subsequently verified directly against the RFC text.
