# Portability review of `flint` (findings only, nothing changed)

Written on 2026-11-26 by a sub-agent of Claude's, at Richard's request, reading the source at commit `6f98acb` and changing nothing. Its brief: the engine, the model and the document line by line; the language front end, the adapters and the driver with care; the verifier by sample. Each finding is classed as a defect, a wrong sentence or a real choice.

Checked by Claude the same day, by running them: E1 (one hash, two orders of `supply`), E2 (Python's way of showing a value inside a problem text), M3 (`inf` accepted as a `Float`), M5 (the two sort orders differ on the characters named), D5 (`null` digits accepted under the same hash), E11 (`apply` raises `KeyError`), and two parts of A3 (a `keys` block compiles; `@key(zzz)` is accepted). All eight are as the report says. The other findings are the sub-agent's reading and are not checked. Two statements are from its memory and are marked so in section 6.

## What has been acted on

Richard, 2026-11-26: "Defects first". Of the 17 defects, 13 are fixed, 2 are fixed in part, and 2 wait on him. Each fix has a test. Nothing else in this report has been acted on.

| Finding | State | What was done |
|---|---|---|
| E11 | fixed | `apply` and `fill` refuse a wrong form with a `ValueError` that says what is expected |
| M6 | fixed | the model refuses a record type with two fields of one name, an enumeration that repeats a value, and a parameter of a protocol that is `nil` |
| M15 | fixed | a decimal string is matched to its end; `"1.50\n"` is no decimal |
| M26 | fixed | the annotations handed to a parameter are copied |
| D2 | fixed | `load_text` is the loader from the text of a document: it refuses a member written twice, a word that is not JSON, and a document with no safe verdict. The other names are left for the pass on names |
| D4 | fixed | a name is checked to be a string before it is used to look anything up |
| D5 | fixed | a member that may be left out is refused when written as `null`, for every such member of the body |
| A2 | fixed | a literal is read by its kind; a bare word is never a number |
| A4 | fixed | a rule that only the model checks reaches the caller as a `CharterError` with the code `InvalidProtocol` and the protocol's place |
| A12 | fixed | a role name is an identifier as the grammar reads one |
| A14 | fixed | a charter or a document file is read as UTF-8 |
| DR1 | fixed | `drive` and `run` check the mappers at the call |
| M3 | fixed, on his decision of 2026-11-27 ("Yes, a double"; see the choices below) | every JSON number in a value is an IEEE 754 double: read, checked, compared and held as one. First, on 2026-11-26: a number that JSON cannot write (an infinity, not-a-number) is no value of `Float`, `Decimal` or `JSON`, at any depth |
| A3 | fixed, the rest on his decision of 2026-11-27 ("Yes, remove both"; see the choices below) | `@key`, `@external`, `@private` and `@nilable` refuse an argument. The `keys { }` block and `@fresh` are removed from the language. Still open from this finding: a protocol's `///` text is stored and not used |
| A16 | in part | white space is the space, the tab, the carriage return and the line feed; the argument of an annotation is strict JSON. The word boundary after a key word is left as it is |
| E1 | fixed, on his decision of 2026-11-26 ("Yes, by name"; see the choices below) | the order of the lists the engine returns. Not a plain defect: on 2026-11-25 he settled that sorting is for hashing only, so which order the engine's lists have is still his to decide |
| M5 | fixed, on his decision of 2026-11-26 ("Yes, as RFC 8785"; see the choices below) | which order names are sorted in for the hash: by code point, as now, or as the RFC that the code cites does |

Richard, 2026-11-26, after the defects: "Yes, start" on the wrong sentences in the engine, the model and the document. Of the 32 there, 30 were done then, one was done in part (E12) and one was held (M27). E12 is done since his decision of the same day ("Yes, record"; see the choices below), so 31 are done; M27 is held, and what is left of it depends on a choice that is his. No answer of the engine changed but for the texts named below. The wrong sentences in the language front end, the adapters, the driver and the verifier (16) are not started.

| Finding | State | What was done |
|---|---|---|
| E4 | done | the engine's text says that the model works the hash out, the first time it is asked, which can be during a call of the engine. Since M1 (2026-11-28) the hash is a member of every protocol, and the engine's text says that no call of the engine works one out |
| E7 | done | the choices of keys are made by a named function with a plain loop; its text states the order (the last key varies fastest) and that no key gives one empty choice |
| E8, E9, E18 | done | each dense expression is a loop or a named function (`_knows`, `_held`, `_is_of`, `_bound`, `_carried_through`, `_has_all`, `_same_at`); no closure; emptiness is asked with a length, and "no external parameter" is asked of the protocol, not of the seed |
| E10 | done | one function looks up what a message reads; the keys a message takes are worked out in one place. The template's members are still stated a second time in the adapter, which is outside this pass |
| E12 | done, the last part on his decision of 2026-11-26 ("Yes, record") | the engine no longer uses the words of the language (`@external` is "external"), also in two refusal texts. The engine says "record" where it said "state": `initial_record`, the member `record` of `step`'s answer, the argument of each function, the refusal texts. Where it said "line" it says "record" or "enactment" |
| E13 | done | no dates and no reference to the platform's records |
| E14 | done | the text says which two orders in the answers follow the order of the slots |
| E15 | done | "a transaction: 'out' is missing" and "a transaction: 'x' is not one of its members"; the same two texts of a verdict |
| E16 | done | `_member_problems`, `_seed_and_slots`; a lookup returns a named pair (`found`, `value`) |
| E19 | done | one constant to a line, and two tuples, `OUTCOMES` and `REASONS`, that list the two closed sets. The values stay plain strings, since an outcome is a JSON value; a port makes each set an enumeration |
| E20 | done | the place of an external non-key is worked out by a loop, and the text says that "place" is the engine's word, not the specification's |
| M11, M12 | done | removed from the package: `flint.model.errors`, `JsonType`, `role_defs`, `visible_params`, `normalize_values`, `is_normalized_decimal`, `DECIMAL_PATTERN`, `is_content_hash`, `short_hash`, `canonical_timestamp`. `validate_out_values` and `accepts`, which only tests called, are now helpers in `tests/support.py` |
| M14 | done | no cache: the eight fixed patterns are compiled into named constants, and the digits of a `Decimal(p, s)` are counted (`has_digits`), held to the pattern by a test |
| M16 | done | a number, a decimal and a date-time are written by the steps their texts describe. One thing is asked of the host: the shortest digits that read back as a double (`shortest_digits`). Held to the old functions on 600,000 values before the old ones were removed. A host `Decimal` is still accepted, until the number model is decided (M3) |
| M17 | done | `string_text` writes a string with its escapes listed. Checked against RFC 8785, section 3.2.2.2, which a sub-agent read from the RFC's text on 2026-11-26 |
| M18 | done | the schema of `T?` is chosen from `T` by a stated rule of three shapes; the published schemas are unchanged |
| M19, M20 | done | no generator, no assignment inside an expression, no table of lambdas, no dictionary keyed by a tuple; padding is by a named function; the text says where an integer of more than 64 bits is needed |
| M21 | done | in the model, the engine and the document: no reference to the platform's records, rule numbers, Rust twin or old sections. The model's rules cite `PRO-`, `ROL-`, `PAR-` and `MSG-` identifiers |
| M25 | done | the model's refusal texts say "external", "nilable" and "personal", not the annotations of the language. Two vector files changed in these texts only (`nilable.json`, `private_production.json`) |
| M27 | held | one form for every refusal text. It waits on E2: whether texts are part of the answers that are compared |
| M29 | done | `type_refusal` answers in one style; the texts of `normalize_value` and `message_schema` say what the functions do |
| M30 | done | an integer is written by a named function that says why it converts first; the shortcut in `same_value` says that a port can leave it out |
| D6 | done | each comprehension over a checking generator is a loop |
| D7 | done | a refusal names a JSON kind ("not a list", "not null") by one function, `kind_of`, and never a type of Python |
| D8 | done | a verdict is called a verdict, in the reader and in the form check |
| D9 | done | the hash is spelled one way, `protocol.content_hash`, and read once in each function |
| D10 | done | one helper reports the first name at fault; `read_document` returns a named pair; `load_protocol_document` is `read_text` (a function named `load` asks for a safe verdict, one named `read` does not) |
| D11 | done | the unused imports are gone; the module's first sentence is about the document |

M5, since the table above: the factual part is now read, not remembered. RFC 8785, section 3.2.3, sorts member names by UTF-16 code units (read by a sub-agent from the RFC's text, 2026-11-26). The code sorts by code point, in one named function (`sorted_names`), and the module's text now says that this is not RFC 8785 for names with a character above U+FFFF next to one from U+E000 to U+FFFF. Which order the form has is still his to decide.

Richard's choices, one at a time, from 2026-11-26:

| Finding | Decided | His words |
|---|---|---|
| E2 | A problem is data; its text is not part of an answer that is compared | "Yes, data only" |
| E2, the form | `{"problem": kind, "at": place}`: five kinds (`missing`, `not expected`, `wrong type`, `another protocol`, `unknown message`), and the place as a list of steps. Built: `malformed` and a refused seed carry problems in this form; a sentence is written outside the engine, by `flint.adapters.texts` | "Yes, build it" |
| E1 | Every list in an answer of the engine has one stated order, by name; the slots stay in the order of acceptance. Built, with `tests/engine/test_order.py`: one protocol built three ways gives equal answers. The `required` lists of the published schemas are by name too | "Yes, by name" |
| M5 | The order of names is that of RFC 8785: by UTF-16 code units. Built in the one function that orders names; no existing hash changed | "Yes, as RFC 8785" |
| (new) | One protocol has one body: a body is exactly the canonical form of the protocol it describes. Not a finding of the review; it came up with E1. Built in the document reader | "Yes, exactly" |
| (new) | What a name is (`PRO-4`): one or more parts joined by single dots, each a letter, then letters, digits and `_`. Not a finding of the review; it came up with M5. Built in the model | "Yes, an identifier", then "Yes, with dots" |
| E12 | The engine's word for the state of one enactment is "record", the specification's. Built: `initial_record(protocol, seed)`; `step` answers `{"outcome", "record"}`; the texts say "the record: …". The form of a record is unchanged, so no hash and no vector of a record changed. E17 (a member nested under its own name) is not settled by this | "Yes, record" |
| (new) | The type that has fields is a struct; "record" is the engine's word alone. Not a finding of the review; it came up with E12, where the specification said "record" for both. Built: `StructType` and `StructField` in the model, `"kind": "struct"` in the canonical form, the texts, `PRO-4` and a term in the specification. A charter is unchanged | "Okay, let's go with `struct` in the context of the language." |
| E17, the accepted outcome | An accepted outcome holds the completed message directly: `{"outcome": "accepted", "message": name, "keys", "in", "out"}`. So `message` is the name of a message in every form of the engine. Built in `decide` and `apply`; the recorded runs of the returns desk are in the new form. The other half of E17 is the next row | "But let's go with the flattening." |
| E17, `outcome` inside `outcome` | It stays: `step` answers `{"outcome": {...}, "record": {...}}` and a caller reads `result["outcome"]["outcome"]`. Every form of the engine says which one it is in a member that has the form's own name (`message`, `problem`, `reason`, `outcome`); the double read is in one place. Nothing built. E17 is settled | "Yes, leave it" |
| (new) | A type says which type it is under `type`: `{"type": "ref", "of": "Reviewer"}`. "Kind" in the forms is then only what a reference addresses. Not a finding of the review; it came up with the struct. Built in the canonical form and the document reader; every hash changed and none is published | "Yes, "type"" |
| (new) | A refusal of a protocol document names, as data, one or more rules that the document breaks; each rule named is really broken; not every broken rule need be named, and no order of checks is imposed. Not a finding of the review; it came up with E2. The form is the next row. M27 (one form for every refusal text) then concerns texts that are not compared | "Yes, name a rule" |
| (new) | The form of the loader's answer: `{"document": "accepted"}` or `{"document": "refused", "rules": [...]}`, with rule identifiers and no place. Built: each check in the model, the document reader and the loader states its rule; `flint.document.check` answers as data; `CONF-7` in the specification; 36 vectors in `tests/wire/vectors/refusals.json`. A check whose section is not written names `CONF-1` | "Yes, build it" |
| A11 | The compiler's refusal names rules of the specification in place of its 17 codes: `{"charter": "refused", "rules": [...]}`. A fault in a protocol has the name the loader gives it; text that is not a charter names the new rule `CONF-8`. Built: `CharterError.rules`, `flint.ail.check_charter`, `CONF-8` and `CONF-9` in the specification, 36 vectors in `tests/wire/vectors/charter_refusals.json`. The codes and "section 27" are gone from the language front end | "Yes, name rules" |
| M3, M4 | Every JSON number in a value is an IEEE 754 double, the number model of RFC 8785: the double nearest to its text; a text that no finite double is nearest to is not a value; two numbers are equal when they are one double. Built in the model: the reader of JSON text, the value check, the comparison, the normal form and canonical JSON. M4 is settled by it: canonical JSON writes any number, and the float type that carried a mark is gone. Vectors in `tests/wire/vectors/numbers.json`. Whether a `Decimal` still accepts a JSON number is the next row | "Yes, a double" |
| (new) | A `Decimal` is always a string: a JSON number is refused for it, with or without declared digits. Not a finding of the review; it came up with M3. Built in the value check, the normal form and the published JSON Schema (a string with its pattern, no longer a choice of number or string) | "Yes, always a string" |
| A3 | The `keys { }` block and the mark `@fresh` are not part of the language: both were accepted and meant nothing. A charter with a `keys` block does not parse; `@fresh` is refused unless the charter declares it as an annotation of its own. Built in the grammar, the syntax tree and the compiler | "Yes, remove both" |
| D1, V5 | The form of a verdict, and whether one shows a protocol safe, live with the protocol document (`flint.document.verdict`). The document reader and the loader load nothing of the verifier; the verifier makes verdicts in the document's form. Two tests hold what the document reader loads. V1's one crossing is gone | "Yes, with the document" |
| M23 | A protocol in the model is the body and nothing else. A message's instruction, a role type's entries and a parameter's own annotations are in the head of the document and no longer on the model; the document part checks them. The compiler makes documents (`compile_documents`); the reader gives the protocol and the head; the writer takes both. Every document written is the same as before, byte for byte. Left as it was then: a protocol from a charter kept the declared order of its lists, one read from a body had the order of names; settled since, see the row on one order | "Yes, the body only", then "Yes, build it" |
| A1 | The grammar is written down as Appendix B of the specification, and the parser is written by hand from it, one method for each production, with no library. Held to the old parser on 127 texts (same trees, same places of refusal) and on the 50 compiled documents (byte for byte); 49 syntax vectors in `tests/wire/vectors/charter_syntax.json`. The package now needs nothing but the standard library | "Yes, both", then "Yes, commit and go on" |
| (new) | One protocol is held in one order, the order of names: the model puts each list in that order when a protocol is built, so two protocols with one hash are equal values. Not a finding of the review; it was left open by M23 and E1. Found in the build: the reference verifier gave `RelayRows` two verdicts under one hash (`unsafe` from the charter, `bounded` from the document). The verifier's vectors are recorded again in the one order; no verdict word changed | "Yes, one order", then "I want a single order, but it doesn't need to be in source order" |
| M1 | Every protocol has its hash as a plain member, worked out by the one step that builds a protocol; nothing works it out later and nothing hands one in. Built: the class of a protocol, with that step and the canonical form of a protocol, is in the new `flint.model.protocol`, above the parts (`flint.model.models`) and the canonical JSON (`flint.model.identity`), and neither of those reads it; no import inside a function is left in the model. The two lookups are plain methods that keep nothing: `parameter(name)` and `key_parameters()`. No hash, document or answer changed. M2 (how each value of the model is built and checked) is not settled by this | "Yes, at build" |
| M2 | A value of the model is made by its constructor, written out as plain steps: it checks what it is handed, puts a list in order, and sets each member once. No hook runs after construction and no member of a value is replaced. Built in all 13 classes; what a caller writes did not change. Given up: Python no longer refuses a later assignment to a member, and a test holds the source to it. With it, needing no decision: the document reader checks the JSON kind of every member itself (it handed 59 of 145 to the model unchecked), and a whole number written `12.0` in a body handed in as data is the number 12 | "Yes, constructors" |
| M24 | The model's members have the specification's words: one enumeration `Adornment`, in the model, used by the language too; a parameter of a protocol has `external`; a parameter in a message has `adornment`; the declared type is `type`. No document and no hash changed. Left open and said to him: whether a body writes `"external": true`, and the names of the classes | "Yes, those names" |
| A10 | The type classes of the syntax tree have names of their own, ending in `Expr`, and a list's item is `item` in both; the compiler imports the model's types by their names | "Yes, rename them" |
| E6 | Key integrity has one implementation, `KeyIntegrity` in the model; the engine and the verifier read it. The three that were there agreed on 33,763 small protocols before, and the one gives the same answers after. The engine's refusal sentence changed | "Yes, one implementation" |
| M13 | The model package holds nothing of the verifier: the values that a search makes moved to the verifier package, and so did the entry of its report and the severity. The model's key integrity gives a violation of its own, with a sentence and details. No answer changed | "Yes, move both" |
| M9 | The model's schema module is split by job: the patterns, the check of a value, the normal form. The JSON Schema writer is with the adapter that publishes it. The identity module holds the canonical JSON and the hash only. No answer changed | "Yes, split it" |
| A9 | The model is the one place that checks the rules of a protocol. Its refusal says which role, parameter or message it is about, and the compiler finds the line. An included protocol is held to every rule, where it was held to the copied ones only | "A, keep the exact line" |
| D3 | The specification says what a loader refuses in the text of a document: a member written twice, `NaN` and `Infinity`, half of a surrogate pair. Two defects fixed: such a string in the head was accepted, and a text nested very deep ended in an error of the host | "Yes, refuse all five" |
| E3 | A collision in a `conflict` answer of the engine is `{parameter, message, keys}`; the member `slot`, which held less than a slot, is gone. An answer that is compared changed | "A, message and keys" |
| M8 | The twelve scalars are the enumeration `Scalar`. With it, a defect fixed: a scalar checks its own digits and an enumeration that it has a value, when it is made, so no type exists that is not one. One class for every scalar, as a body writes it. No document and no hash changed | "Yes, an enumeration" |
| M10 | Follows from E2, no choice left: the charter spelling of a type left the model for the language's printer; the engine and the model hold nothing of Part II | |

## After the readability pass (2026-11-28)

Richard read the code and set the choices below aside for a readability pass ("I'm still at basic readability"; `founding.md` has his words and what was built). When the pass was done he asked to "revisit the structural issues we were working through before if they still apply". This table is Claude's reading of each open choice against the code as it is after the pass. It decides nothing.

| Finding | Still applies? | Why |
|---|---|---|
| E3 | no, since decided | The members of each outcome are stated in one place, as typed dictionaries (`flint.engine.types`). Decided and built on 2026-11-28 ("A, message and keys"): a collision is a parameter, a message and keys, and no longer a `slot` that was not a slot |
| E5 | no, since built | The rules of a protocol are worked out once for an engine, and the refusal of a protocol that breaks key integrity is a named error. (Since 2026-11-29 the model refuses such a protocol, `MSG-8`, and the engine has no refusal of its own.) Built on 2026-11-28, without a question, as readability: one record for each message (`MessageRules`) in place of the tables that went by the name of a message |
| E6 | no, since decided | Decided and built on 2026-11-28 ("Yes, one implementation"): `KeyIntegrity` in the model works out the violations, the home and the place; the engine and the verifier read it |
| E21 | no | `decide` calls one method for each of its stages |
| M7 | no | Every function over the types is a `match` with a last case that refuses, and a type writes its own part of a body |
| M8 | no, since decided | Decided and built on 2026-11-28 ("Yes, an enumeration"): `Scalar` with twelve members; a scalar checks its own digits when it is made |
| M9 | no, since decided | Decided and built on 2026-11-28 ("Yes, split it"): `flint.model.patterns`, `flint.model.check`, `flint.model.normal_form`; the JSON Schema writer is `flint.adapters.json_schema`; `flint.model.identity` holds the canonical JSON and the hash only |
| M13 | no, since decided | Decided and built on 2026-11-28 ("Yes, move both"): the values of a search are `flint.verifier.synthetic`; `Violation` and `Severity` are in the verifier's report module; the model's `KeyIntegrity` gives its own `KeyIntegrityViolation` (a sentence and details). Since E6 the engine reads `flint.model.integrity` |
| M22 | no, since built | Built on 2026-11-28, without a question, as readability: one check for each rule of section 5, named by the rule's identifier, in the order of the specification; a test holds rule and check together |
| M24 | no, since decided | Decided and built on 2026-11-28 ("Yes, those names"): one `Adornment`, `external` on a parameter of a protocol, `adornment` on a parameter in a message, `type` for the declared type |
| M28 | no | `tests/wire/vectors/scalars.json` holds the final pattern of each of the six string scalars, so the composition at import is held by a vector |
| D3 | no, since decided | Decided and built on 2026-11-28 ("Yes, refuse all five"): the specification states it for the whole text of a document, with half of a surrogate pair; the reference refuses that in the head too and answers a text nested too deep with a refusal. The depth is decided too ("Yes, exactly 64"): a document is nested 64 deep or less, and the reference counts it |
| A9 | no, since built | Built on 2026-11-28: the compiler's 15 copies of rules of section 5 are gone; the model refuses and names the declaration, and the compiler gives its line ("A, keep the exact line"). The compiler names four rules itself, which it needs to read a charter |
| A10 | no, since decided | Decided and built on 2026-11-28 ("Yes, rename them"): the syntax tree's classes are `NameExpr`, `OptionalExpr`, `ListExpr`, `StructExpr`, `RefExpr`, `EnumExpr`, `DecimalExpr` |
| V1 | no | Closed by D1 and V5: nothing outside the verifier imports it but the language's examples and tests |
| V3 | no: left | The nested functions and the lambdas are gone. Exceptions that end a search at its budget, generators and states used as keys of tables are left, as the review proposed: there is one reference verifier and no plan to port it. Said to Richard on 2026-11-28; nothing changed |

Found in the pass and not in the review: the compiler changes its current source text while it flattens a protocol of a library (the wrong line that could follow from it was fixed on 2026-11-28: each flattened part keeps the text that its position is in); the texts of the language package (9 places) and of the verifier (193 places) still cite the platform's records and rule numbers; a verdict whose budget is written `3000.0` in a document handed in as data was refused, the same defect as the digits written `12.0` (fixed on 2026-11-28); a document head that holds an empty list of verdicts is read without that member.

## 1. Summary

1. The shape is right for a port: the engine is 540 lines of pure functions over JSON-shaped data, the dependency directions hold with one exception, and there is no module state in the engine. The work is in what the code *says*, and in a few places where Python's own behaviour is part of the result.
2. **Python leaks into observable results.** Problem and refusal texts embed Python `repr` (`True`, `None`, `{'a': 1.0}`) and Python type names; the number model is Python's (exact big integers, the int/float split, `inf` accepted); the order of `supply` and of templates follows the in-memory order of the `Protocol` object, so two protocols with one hash give different answers (run). A port that follows the code cannot match it. (E1, E2, M3, M5)
3. **The loader pulls in the whole verifier.** `flint.document` imports `flint.verifier.verdict`, which imports the search and the constraints. A second implementation needs a loader and is not to need the verifier. (D1)
4. **The model's central mechanisms have no counterpart elsewhere:** validation in `__post_init__` with `object.__setattr__` on frozen values, five `cached_property` with a lazy import to break a cycle, and a `float` subclass used as a marker for canonical JSON. (M1, M2, M4)
5. **The text still describes the earlier platform.** 103 references to its decision records, 125 to its rule numbers, 51 lines about a Rust twin, and section numbers of an older specification that now mean other things in `docs/specification.md`. No rule identifier of the specification (`PAR-1`, `MSG-5`, ...) appears in the code.
6. 91 findings: 17 defects, 48 wrong sentences, 26 real choices. 62 of them are in the three packages a port must reproduce.

Classes: **defect** = the code is wrong, or a port that follows it literally behaves differently. **wrong sentence** = behaviour is right and the text, or the form of the code, says it badly; one plainer form is evident. **real choice** = more than one reasonable way; the owner decides. "(run)" marks a statement I checked with a small read-only script; everything else is read from the source.

## 2. Counts

| Package | A hard to port | B unclear abstraction | C says the wrong thing | Total | defect | wrong sentence | real choice |
|---|---|---|---|---|---|---|---|
| `flint.engine` | 8 | 7 | 6 | 21 | 2 | 13 | 6 |
| `flint.model` | 15 | 9 | 6 | 30 | 5 | 13 | 12 |
| `flint.document` | 5 | 4 | 2 | 11 | 3 | 6 | 2 |
| `flint.ail` | 9 | 5 | 4 | 18 | 6 | 9 | 3 |
| `flint.adapters` | 1 | 1 | 1 | 3 | 0 | 3 | 0 |
| `flint.driver` | 1 | 1 | 1 | 3 | 1 | 2 | 0 |
| `flint.verifier` (sampled) | 1 | 3 | 1 | 5 | 0 | 2 | 3 |
| **Total** | **40** | **30** | **21** | **91** | **17** | **48** | **26** |

## 3. Findings

### 3.1 `flint.engine` — `/Users/richard/Code/spall/src/flint/engine/__init__.py`

**E1 · A · defect · high · lines 139, 320-326, 423, 431-440, 448; `adapters/schemas.py` 65-66**
`supply`, the order of templates, the order of `reasons` and the order of key choices follow `protocol.messages` and `m.parameters` as the `Protocol` object holds them. That order is not part of the protocol's identity: the compiler keeps declaration order, the document reader gives `in`, `out`, `nil`, each as listed. Run: one charter, compiled and read back from its own document, same hash; `supply` is `['id','x','w']` for one and `['id','w','x']` for the other, and `supply_schema` refuses the first one's template when handed the second protocol. A port reads documents, so it gives the second order where the tests here mostly see the first. Transformation: one stated order for every list the engine returns, derived from the protocol's identity and not from the object's history; which order is the owner's to pick.

**E2 · A · real choice · high · lines 230, 239, 246, 249, 258; `model/schema.py` 293, 306, 327, 329, 332, 340**
A `malformed` outcome carries `problems`, a list of strings, and CONF-2 compares outcomes as JSON values. The strings are built with `{value!r}`. Run: `"$.out.id: True is not of type 'String'"`, `"... None is not ..."`, `"... {'a': 1.0} is not ..."`, and a string containing `'` is printed in double quotes. A port must reproduce Python's `repr` to pass a vector with a malformed outcome. The choice: either the texts are not part of the answer that is compared (then a problem needs a code, a path and the names, as data), or they are (then a value is written as JSON text by one function, and the texts are listed in one place).

**E3 · B · real choice · medium · lines 334, 352, 356, 368, 385, 387**
An outcome is built as a dict literal in six places. The members of a reason (`parameter`, `reason`), of a collision (`parameter`, `slot`) and of the accepted message are stated nowhere but in those literals; the module's documentation describes outcomes in prose without member names. A collision's `slot` holds `message` and `keys` only, so it is not a slot as line 13 defines one. Transformation: one named constructor per kind of outcome, each the one place that says its members; a name other than `slot` for the reference to a slot.

**E4 · C · wrong sentence · medium · lines 29-30, 125**
"The engine is handed a protocol and reads its hash; it computes none" and "read, not computed here". `Protocol.content_hash` is a `cached_property` (`model/models.py` 476-485): the first read, which is usually the engine's, runs the canonical form, canonical JSON and SHA-256 inside the engine's call. A port that follows the sentence leaves the hash out of the engine and then has nowhere to get it. See M1.

**E5 · B · real choice · medium · lines 120-177**
`_Rules` holds six parallel dictionaries keyed by message name (`taken`, `supplied`, `carried_keys`, `produced`, `read`, `minted`); its constructor both derives tables and refuses a protocol (key integrity, lines 152 and 156); and "worked out once" (line 121) is once per call, since every public function builds a new one. Transformation: one record per message with six named lists; the refusal as a named check called by the constructor's caller; the sentence says "for each call".

**E6 · B · real choice · medium · lines 147-158; `model/integrity.py` 32-104; `verifier/history.py` 174-194**
Key integrity and the home of a parameter are written three times with three texts. The engine's copy and the verifier's are apart on purpose (the tests hold one to the other). The model's copy has only verifier clients (M13). The choice is whether the engine keeps its own or reads the model's.

**E7 · A · wrong sentence · medium · lines 432-440**
`for chosen in product(*choices): keys = dict(zip(taken, chosen, strict=True))`. Two things are specified by `itertools` and said nowhere: the order of the combinations (the last key varies fastest), which is the order of the templates; and that a message that takes no key gets exactly one empty choice, without which a message that mints all its keys would never be offered. Transformation: an explicit loop over an index for each key, with a sentence for each of the two facts.

**E8 · A · wrong sentence · medium · lines 151, 215-218, 348-349, 518, 521**
Expressions that do several things at once: `setdefault` with its side effect inside a condition (151); a comprehension with an assignment expression and a filter (215-218); a whole list built to read its first item (348); `any(... and all(... for k in ... if k in c) for c in carried)` (518) and `any(all(...) for e in whole)` (521). Transformation: a loop each, with a named boolean for what is being asked ("the parameter has a value under this enactment").

**E9 · A · wrong sentence · low · lines 316-317**
`known` is a closure over `view`, `m` and `candidate`. It mutates nothing. Transformation: a module-level function with the four parameters.

**E10 · B · wrong sentence · low · lines 176, 431, 359-363 and 441-445, 117 and 471-472**
`rules.taken[name]` is worked out again inline at 431 and, negated, at 176. The loop "look up each value the message reads" is written twice (359-363, 441-445). The member names of a template and the check "an object with exactly these" are here and again, with the same words, in `adapters/schemas.py` 49 and 55-56. Transformation: one helper for each.

**E11 · A · defect · low · lines 398-407, 464-475**
`apply` checks nothing: an outcome without `outcome` is a `KeyError` (run), and `fill` with a template whose `keys` is not an object is a `TypeError` (run). Every other entry point refuses with a `ValueError` and words. A port has no `KeyError` to imitate, so what it does here is unspecified. Transformation: the form check that `fill` already makes for the template's members, made for each member's kind and for `apply`'s two arguments.

**E12 · C · wrong sentence · medium · throughout; lines 1, 7-11, 12, 180-206, 192, 209-215**
The specification's term is "record" (section 4). The engine says "state" in every signature, in `initial_state` and in refusal texts ("the state: ..."), says "line" in most sentences, and calls "record" "the working name" (10-11). The driver says "record". The engine also uses Part II words, which section 1.2 rules out for Part I: `@external` at lines 12, 192, 212-215 and 264, one of them inside a refusal text. Transformation: one word for the thing, the specification's; "external parameter" for the mark.

**E13 · C · wrong sentence · low · lines 3, 10, 27, 76-78**
Dates of decisions and "the platform's record 0040, taken here on 2026-11-25" describe how the design came about. A reader of this repository cannot follow record 0040.

**E14 · C · wrong sentence · low · lines 16-17**
"No rule here reads that order" (of the slots). The order of key choices in `enabled` (435-438) and of `collisions` (373) follows it, so the answers do depend on it as JSON values.

**E15 · C · wrong sentence · low · lines 240-241**
For a missing member the problem is `"a transaction has 'keys'"` and for an extra one `"a transaction has no 'x'"` (run). Each states the rule and reads as the opposite of the fault. `_names` (231-232) states the fault ("a value for 'x' is required"). `verifier/verdict.py` 127 and 130 have the same form.

**E16 · B · wrong sentence · low · lines 180, 228, 262, 282**
`_names` returns problems, not names. `_state` checks a state and splits it. `_value` returns an unnamed pair (found, value), and line 282 reads `[1]` from it without looking at the first.

**E17 · C · real choice · medium · lines 387, 403-406, 413; `driver/__init__.py` 132**
The forms nest a member under its own name: `step`'s result has `outcome`, whose kind is its member `outcome` (`result["outcome"]["outcome"]`), and an accepted outcome has `message`, whose name is its member `message`. Section 9 is not written, so the names are still open.

**E18 · A · wrong sentence · low · lines 304, 446, 486, 496, 499, 503, 508-509, 513-514**
The emptiness of a collection, and set operators on dictionary views (`rules.entry <= c.keys()`, `a.keys() & b.keys()`, `g.keys() == rules.keys`), decide rules. `[seed] if seed else []` reads as a test for absence and is a test for "no external parameter". `len(read) < len(rules.read[name])` (446) means "a value it reads is missing". See pattern P6.

**E19 · A · wrong sentence · low · lines 103-112**
The five kinds of outcome and the four reasons are nine string constants, the first five assigned by tuple unpacking. They are two closed sets. Transformation: two enumerations whose values are the strings, as `Designation` is.

**E20 · B · wrong sentence · low · lines 159-170**
`place` extends the home to an external non-key ("the keys common to every message that mentions it"). Section 5.5 defines the home for non-external parameters only and has no term for this. Line 170 is `set.intersection(*mentions) if mentions else set()`, a call that spreads a list into an unbound method.

**E21 · B · real choice · low · lines 330-387**
`_decide` runs six stages in one body: form, normal form, entry keys, duplicate, enabledness, conflict. The comments mark them well. Whether each becomes a named function is a matter of taste; a port will probably do it.

### 3.2 `flint.model` — `/Users/richard/Code/spall/src/flint/model/`

**M1 · A · real choice · high · `models.py` 476-485, 628-658**
Five `cached_property` on a frozen dataclass (`content_hash`, `param_defs`, `role_defs`, `key_params`, `visible_params`): state written into a value that says it is frozen. `content_hash` imports `flint.model.identity` inside the function (483) because `identity` imports `models`: a cycle between two modules. Options: the hash is a function of `identity` only, and whoever builds or loads a protocol holds the pair (protocol, hash); or it is worked out when the protocol is built, by a constructor that sits above both modules. The lookups become plain functions, or fields filled at construction.

**M2 · A · real choice · high · `models.py` 24-39, 67, 86, 96, 105, 116, 136, 147, 201, 232, 389, 430, 445, 496**
Eleven classes validate in `__post_init__`. Five replace a field of a frozen instance through `object.__setattr__` (117, 148, 215, 451, 506), and `Protocol` reads its fields by name with `getattr` in a loop over strings (499-506). `_is` and `_list_of` take Python type objects as arguments. In a typed language the type checks vanish and the rest has to live in a constructor function. Also, who checks the kind of a JSON member is split: the document reader checks two (`document/__init__.py` 144-147, 187-190) and hands the rest raw to these constructors, so the order of refusals for a document is the order of the constructors' checks. Transformation: one named "build" function per model type that returns the value or the refusal; the reader checks every member's kind as it converts.

**M3 · A · defect · high · `schema.py` 277-279, 289-293, 296, 300-303, 401-404, 410-412; `values.py` 35-44; `identity.py` 208-213, 276-306; `document/__init__.py` 129; `verifier/verdict.py` 133**
The number model is Python's and shows in results. Run: `inf` is accepted as a `Float` (and left in the state "for canonical JSON to refuse"); the integer `12345678901234567890123` as a `Decimal` normalises to that exact string, where an implementation on doubles gets `1.2345678901234568e22`; `same_value(2**53 + 1, float(2**53 + 1))` is false, where a comparison through doubles is true; `"precision": 10.0` in a body is refused because Python's parser gives a float, where most parsers do not distinguish it from `10`; the refusal text prints `100000000000000000000` for an integer and `1e+20` for a float. Transformation: say in one place what a JSON number is here (what is exact, what is an integer, that non-finite numbers are not values) and check it on the way in; the code then needs no arbitrary-precision case.

**M4 · A · real choice · high · `identity.py` 171-183, 214-220, 323-334; `schema.py` 409-410**
`CanonicalFloat` is a subclass of `float` used as a marker; canonical JSON looks for the attribute with `getattr(type(value), "__canonical_float__", False)`. A state that has been through JSON has lost the marks, and `canonical_json` then raises `TypeError` on any float in it (run), which `normalize_values` and `marked` exist to repair. No other language has a second float type to carry the mark. Options: the canonical writer is directed by the declared types; or the normal form of a `Float` is something a JSON value can carry by itself.

**M5 · A · defect · medium · `identity.py` 34-38, 107, 116, 134, 152, 162, 167, 224**
Names and object members are sorted with Python's `sorted`, which is by code point. The module says "RFC 8785 ... members sorted by code point". RFC 8785 (section 3.2.3, from memory, to be checked against the text) sorts members by UTF-16 code units. The two differ when a name with a character from U+E000 to U+FFFF meets one above U+FFFF (run: Python writes U+E000 first). A port that uses a JCS library, or the default string order of Java, C# or JavaScript, hashes such a protocol differently. Names in a document are any strings. Transformation: one named comparison, used at every sort, and a sentence that says which order it is; then either the reference to RFC 8785 or the order changes.

**M6 · B · defect · medium · `models.py` 111-117, 141-148, 360, 392, 460-461; `document/__init__.py` 144-147**
"Every rule about a protocol is the model's." Run: the model accepts a record type with two fields of one name, an enumeration that repeats a value (the compiler refuses it, `ail/compiler.py` 301-304), and a parameter whose `is` is `nil` (line 360 says `in` or `out`; the check at 392 and the reader admit `nil`, which then behaves as `out` under another hash). With two fields of one name the canonical form depends on the sort being stable.

**M7 · A · real choice · medium · `models.py` 151-152, 157-167, 265-292; `identity.py` 87-110; `schema.py` 168-228, 309-353, 380-419, 507-520; `synthetic.py` 45-112**
`ParamType` is an untagged union of six classes, listed twice (151 and 152), and ten functions dispatch on it with `isinstance` chains. Six end with an unstated last case ("anything else is a record": `schema.py` 223, 338, 519; `synthetic.py` 85, 106; `ail/compiler.py` 363); one ends with a failure (`identity.py` 110). The canonical form already has the tag: `kind`. Transformation: the type carries its kind, each function is a switch over the six kinds, and each ends by refusing an unknown kind.

**M8 · B · real choice · medium · `models.py` 45-72, 279-285**
`ScalarType(name: str, precision, scale)`: twelve scalars told apart by a string, with two fields that are valid for one of them and refused at run time for the others (283). The set of names is derived by reflection, `get_args(ScalarName)` (51, and again at `ail/compiler.py` 65), and compared as string literals in about 25 places. Transformation: an enumeration of scalars; the digits belong to the decimal case.

**M9 · B · real choice · medium · `schema.py` whole; `identity.py` whole**
`schema.py` has five jobs: the check of a value against a type, the normal form, the patterns of the string scalars, the JSON Schema, and the spelling of a type in words. The engine imports `flint.model.schema` and says three times that it reads no schema. `identity.py` has three: the canonical form and hash of a protocol, a general canonical JSON writer, and the normal forms of decimals and timestamps. Transformation: modules named for what the engine needs (types and their check; normal forms; canonical JSON) and the JSON Schema with the adapter that publishes it.

**M10 · B · real choice · high · `schema.py` 507-527; used at `engine/__init__.py` 258, `schema.py` 306, 327, 329; `ail/printer.py` 26**
`describe_type` spells a type in the charter syntax (`Decimal(10, 2)`, `T?`, `Ref<K>`, `{ a: String; }`), and the engine puts that spelling into `problems`. Part I's output therefore depends on Part II's syntax, which section 1.2 rules out, and the language's printer for types lives in the model. Bound to E2: if problem texts are data, the spelling leaves the engine.

**M11 · C · wrong sentence · medium · `errors.py` whole**
"The wire's refusals", "the team engine, the HTTP surface", "a refusal by the protocol engine", "(spec 6.10)". `WireError` and `NotEnabled` are used nowhere. `InvalidValues` is raised only by `validate_out_values`, which nothing in `src` calls.

**M12 · B · wrong sentence · medium · `schema.py` 356-359, 422-442, 474-504; `models.py` 21, 154, 632-658; `identity.py` 75, 83, 318-320, 371-382**
Code with no caller in `src` (some with tests): `validate_out_values` (the engine's `_problems` again, first problem only, other words), `normalize_values`, `accepts`, `JsonType`, `role_defs`, `visible_params` (its text speaks of "an agent's context"), `is_normalized_decimal`, `DECIMAL_PATTERN`, `is_content_hash`, `short_hash`. A port cannot tell which of these is part of the reference.

**M13 · B · real choice · medium · `integrity.py`, `synthetic.py`**
Both modules say they are the verifier's ("the verifier reports it", "the values a verifier's search makes") and only verifier modules import them. `integrity.py` defines `Violation`, `Severity` and the check name `safety:key_integrity`. The model's own summary (`__init__.py`) says nothing here depends on the verifier, which is true of imports and not of purpose.

**M14 · A · wrong sentence · medium · `schema.py` 262-274, 298**
`@lru_cache(maxsize=None)` on `_ecma_regex`: an unbounded module-level cache behind a decorator, in a package whose principle is that nothing is kept between calls. A `Decimal(p, s)` builds and compiles its pattern at each check (298). `tests/support.py` 24 imports the private function. Transformation: the six fixed patterns compiled into a named table; the digits of a `Decimal(p, s)` checked by counting, or its pattern built when the protocol is built.

**M15 · A · defect · low · `identity.py` 292, 320**
`_PLAIN_DECIMAL_RE.match` and `_DECIMAL_RE.match` use Python's `$`, which also matches before a final newline; the check of the type uses `\Z` (`schema.py` 268-270). Run: `normalize_decimal("1.50\n")` gives `"1.5"`, `is_normalized_decimal("1.5\n")` is true, and the type check refuses `"1.5\n"`.

**M16 · A · wrong sentence · medium · `identity.py` 248-273, 276-315, 337-358**
`float_text` goes through `Decimal(float.__repr__(x)).normalize().as_tuple()`; `normalize_decimal` through `decimal` and `format(number, "f")`, and accepts a host `Decimal`, which is not a JSON value; `normalize_datetime` through `datetime.fromisoformat` and `astimezone`. The documentation strings state the results exactly, which is good. Transformation: each written as the algorithm its text describes (digits and exponent in, text out), so that the one thing asked of the host is the shortest digits that round-trip a double.

**M17 · A · wrong sentence · medium · `identity.py` 207, 230**
The canonical form of a string is whatever `json.dumps(value, ensure_ascii=False)` writes. The rule is not stated. The default encoders of other languages differ (some escape `<`, `/` or U+2028). Transformation: a named function that writes a string, with the escapes listed.

**M18 · A · wrong sentence · medium · `schema.py` 204-216, 242-249**
The schema of `T?` is chosen by looking at the shape of the schema just built for `T` (`isinstance(inner.get("type"), str) and "anyOf" not in inner`, `"enum" in inner`) and not at `T`. `_digits_schema` says `x-type` "is added by `json_schema`, before the digits" and sets it itself; "before" is about the order of members in a dict.

**M19 · A · wrong sentence · medium · `models.py` 157-167, 291; `synthetic.py` 22-29; `integrity.py` 64-70, 83**
A recursive generator with `yield from` (`ref_types`); an assignment expression inside a generator inside `next` (291); a table of six lambdas keyed by scalar name; a dictionary keyed by a tuple whose insertion order shapes a message; `[(home, home_messages)] = homes.items()`, which unpacks and asserts "exactly one" in one stroke.

**M20 · A · wrong sentence · low · `synthetic.py` 19, 27, 41-42, 80**
`10**precision` with a precision up to 38 does not fit 64 bits; nested format specifications (`{...:0{scale}d}`, `{n:012x}`); `[x] * n`. The verifier's, so of low weight.

**M21 · C · wrong sentence · medium · all files; see pattern P2**
The worst cases: `identity.py` 12 "Spec v0.3, appendix C, is the normative description"; 38-39 and 68-70 name `flint.core.identity`, "flint-wire" and `tests/core/test_canonical_json.py`, none of which exist here; 174-176 `CanonicalFloat` names itself as its own twin; 60-64 `FORM` has two documentation strings, the first a history. `models.py` 42 "charter spec section 6"; 244-245 and 261-262 "Rust: ..."; 342 and 375 "spec 0.4 R-9.11"; 460 "Top-level BSPL protocol definition ... (record 0026)". `schema.py` 74-76 "the Rust plane composes the same text". `_check_rules` (509-626) implements every rule of section 5 and cites none by its identifier.

**M22 · B · real choice · medium · `models.py` 389-420, 509-626**
One function of 115 lines checks about twenty rules, and one of 30 lines checks a parameter. The first failure is the one reported, so the order of the checks is behaviour. A check per rule, named by the rule's identifier, would show rule, code and vector side by side (principle 8).

**M23 · B · real choice · medium · `models.py` 199, 383, 443; `document/__init__.py` 163-228**
The model carries what the head carries: a message's instruction, a role type's body, a parameter's passed-through annotations. Two `Protocol` values with one hash can differ, and reading a body has to thread three maps from the head through it. The choice: a protocol that is the body and nothing else, with the head beside it.

**M24 · C · real choice · medium · `models.py` 190-215, 218-221, 360-365, 636-638**
`Designation` is what the specification calls an adornment, and `ail/ast.py` 90 has a second enumeration, `Adornment`, with the same three members. "External" is written `p.is_ is Designation.IN` in at least eight places (`engine` 129; `models.py` 410, 563, 573, 605, 617; `ail/printer.py` 84; `ail/compiler.py` 751). One thing has three names: `metadata` (the field), "body" (the documentation) and "entries" (the refusal texts). `key_params` returns definitions, not names. `datatype` here is `type` everywhere else.

**M25 · C · wrong sentence · low · `models.py` 310, 348-352, 575-577, 606, 619**
The refusal texts of the model, which is Part I, use `@external`, `@nilable`, `@personal` and "declare the key @external".

**M26 · C · defect · low · `models.py` 7, 215, 383-401**
"A list handed in is copied." The role type's `metadata` and every list are; `annotations` is checked and kept as the caller's own dictionary.

**M27 · C · wrong sentence · low · `models.py` 202-203, 391, 401, 540, 566, 575; `identity.py` 243, 306**
The refusal texts are not of one form: "a role type" then "Role type 'X'"; "parameter 'x'" and "Parameter 'x'"; line 566 does not name the protocol where 556 and 558 do; a value is shown by `repr` in the model and by `type(value).__name__` in `identity.py`. See pattern P1.

**M28 · A · real choice · low · `schema.py` 78-162**
About thirty module-level strings are composed at import by formatted strings (with doubled braces for counted repetition). The final strings are observable: they are the `pattern` of the published schemas. Composition ports, with care. The safe form is that a vector holds each final pattern; `tests/wire/vectors/scalars.json` may already do that.

**M29 · B · wrong sentence · low · `schema.py` 309-353, 380-394, 445-454**
`type_refusal` answers in two styles in one body: three branches set `reason` and fall to a last line that adds the path, two return with the path themselves. `normalize_value` speaks of "the validator", which is `type_refusal`, and its text breaks mid-sentence at 385-386. `message_schema` names `validate_out_values` as the rule and speaks of "the protocol version".

**M30 · A · wrong sentence · low · `identity.py` 213, 257, 300; `values.py` 35-38**
`int.__repr__(value)` and `float.__repr__(value)` call the base class's method to get past a subclass's own. `same_value` opens with a fast path that repeats three later branches; a port leaves it out.

### 3.3 `flint.document` — `/Users/richard/Code/spall/src/flint/document/__init__.py`

**D1 · B · real choice · high · line 58**
`from flint.verifier.verdict import shows_safe, verdict_problem`. `verdict.py` imports the search, line safety, the constraints and the report, so importing the document loads the whole verifier, and since `flint.ail` imports the document, so does compiling a charter. The loader is a conformance class and the verifier is the part least likely to be ported. The loader needs two functions of 5 and 24 lines and the three words of `completes`. The choice is where the form of a verdict lives: with the document, or in a small module that both the loader and the verifier import.

**D2 · B · defect · medium · lines 280-290, 349-352; `ail/__init__.py` 80-87**
The loader's two duties are in two functions and no function does both. `load` refuses a document without a safe verdict and takes parsed JSON, so it cannot refuse a member written twice. `load_protocol_document` refuses a member written twice and looks at no verdict, and its name says "load"; `load_protocol_file` is built on it. Transformation: "load" is kept for the function that does what CONF-4 says, from text; the others are "read".

**D3 · A · real choice · medium · lines 340-352**
A member written twice is found through `object_pairs_hook`, a function handed to Python's parser. The standard parsers of several languages keep the last member silently, so this is a requirement on the port's parser and should be stated as one. Python's `json.loads` also accepts `NaN` and `Infinity`, which are not JSON.

**D4 · A · defect · low · lines 200, 210, 214, 225**
A name is used as a dictionary key before anything has checked that it is a string. Run: a message whose `name` is a list is a `TypeError: unhashable type`, not the `ValueError` the function promises. Line 200 guards this for parameters only.

**D5 · A · defect · low · line 129**
`t.get("precision")` and `t.get("scale")` make `null` the same as absent. Run: a body with `"precision": null, "scale": null` is accepted and has the hash of the body without them. A port that tells the two apart refuses it.

**D6 · A · wrong sentence · medium · lines 138-141, 173-176, 211-215, 224-227**
Three comprehensions iterate over a generator that validates each item, and reuse one variable name for the raw item and the checked one. A fourth has two `for` clauses. Transformation: a loop: check the item, then build from it.

**D7 · A · wrong sentence · low · lines 102, 114, 123, 270**
"an object is expected, not `NoneType`": the texts carry Python's type names. The model shows the value instead (M27).

**D8 · C · wrong sentence · medium · lines 253-265, 287; `verifier/verdict.py` 1, 119-148**
A verdict is called a "record" (`records`, `record`, "as a record"). Section 4 gives that word to the state of an enactment. With `RecordType` and "record 0030" the word has four meanings in the code.

**D9 · B · wrong sentence · low · lines 238, 286, 333-335**
The hash is spelled three ways: `content_hash(protocol)` (four calls here, two of them in one statement), `protocol.content_hash`, and `head["hash"]`.

**D10 · B · wrong sentence · low · lines 77-115, 268-271, 293, 320-332**
A shape is an unnamed pair of sets (required, optional), said once at line 85, which is enough. `_object`, `_list` and the first test of `_members` overlap. "Sort, then report the first" is written six times. `read_document` returns an unnamed pair.

**D11 · C · wrong sentence · low · lines 3, 54**
`Path` is imported and not used. The first sentence of a Part I module is about the charter syntax.

### 3.4 `flint.ail` — `/Users/richard/Code/spall/src/flint/ail/`

**A1 · A · real choice · high · `grammar.py` 20-23, 71-160, 206-306, 312-394, 423-434**
The grammar is a parser-combinator program: overloaded operators, a class body that is evaluated as a grammar, lambdas, `_tag`, which returns a closure, tree builders that take `Any` and unpack nested tuples by position, two parsers built on the library's internals, and `_describe`, which matches the library's `repr` of a regular expression to produce the words of a `ParseError`. None of it has a mechanical counterpart, and Appendix B is not written, so this file is the only statement of the grammar. The choice: keep it and make the written grammar the thing a port follows (with the position and the code of a parse error as the observable part, not the words), or write the parser by hand in a form that ports.

**A2 · A · defect · medium · `grammar.py` 185-203, 322**
`_literal` finds out what a token is by trying `int()`, then `float()`, with exceptions as the branches, although the grammar had just told the three kinds apart. Run: the bare words `inf` and `NaN` become floats, where `yes` becomes the string `"yes"`. A port with its own number parser gives strings.

**A3 · C · defect · medium · `grammar.py` 1-4, 355-356; `ast.py` 164-170, 232; `compiler.py` 68-91, 485-498; `model/models.py` 295**
"There are no extension blocks." Run: a `keys { Turn(id); }` block parses and the compiler never reads it. `@fresh` is accepted and means nothing. An argument on `@key`, `@external`, `@private` or `@nilable` is ignored (run: `@key(zzz)`, `@private(1)`), where `@personal(1)` is refused. A protocol's `///` text is stored and not used.

**A4 · C · defect · medium · `compiler.py` 18-19**
"Errors are `CharterError` with a section 27 code and the span." Run: a charter with one role, with no message, with an external parameter and no external key, with `weight: nan` in a role type, or with `@r(NaN)` gets a bare `ValueError` from the model, with no code and no position. A caller has two kinds of failure to catch.

**A5 · A · wrong sentence · high · `compiler.py` 530-695**
`_compose` is 165 lines with five nested functions (`kind_of`, `unite`, `rename`, `merge_role`, `merge_param`) that read and change six tables of the enclosing call. Transformation: a small record that holds the tables, and five named functions that take it.

**A6 · A · wrong sentence · high · `compiler.py` 169, 203, 228-248, 420-428**
`_origin` is keyed by `id(declaration)`: the identity of an object in memory. `self.source` is replaced for the length of a call and put back in `finally`, so that `_error` finds the right text: a hidden parameter. Transformation: a declaration is kept with the source it came from, and the source is passed to what raises.

**A7 · A · wrong sentence · medium · `compiler.py` 136-137, 605-606, 655-677, 736-748**
The order in which keys were put into a dictionary is the order of roles and parameters in the result ("this fixes the composite key order"). Maps in several languages have no such order. Transformation: a list for the order and a map for the lookup, and a sentence that the order matters.

**A8 · B · wrong sentence · medium · `compiler.py` 119, 127, 313-321, 513, 540-603, 624, 643, 673**
Shapes that are bare tuples: `(kind, namespace, local)` with the kind as `"role"` or `"binding"`; `(namespace, local, span)`; `""` for "no namespace"; a message's parameters as pairs; annotations as sorted pairs turned into a dictionary and back three times. `_Param` is built by position with ten arguments in four places. `_digits` returns two numbers or a string of refusal, told apart by `isinstance`, through `refusal or (precision, scale)`.

**A9 · B · real choice · medium · `compiler.py` 462-528, 697-731; `model/models.py` 389-420, 509-626**
Each rule of section 5 that the compiler checks is written a second time in the model with other words. Three wordings are shared (`digits_refusal`, `personal_refusal`, `nilable_refusal`). The compiler's copies give a position; the model's are the ones a document meets. The choice is whether the compiler checks only what needs a position and lets the model refuse the rest (then A4 needs an answer), or every rule gets a shared wording.

**A10 · B · real choice · medium · `ast.py` 27-72, 90-93; `compiler.py` 30-60, 111, 306-309, 351, 362**
`OptionalType`, `ListType`, `RecordType`, `RefType` and `EnumType` are each the name of two classes, one in the syntax tree and one in the model; the compiler imports the model twice to tell them apart. A list's inner type is `inner` in one and `item` in the other. A type after aliases are expanded is the same class as before, with the difference held in a comment and a `type: ignore`. The digits of a `Decimal` go from text to integer to text to integer.

**A11 · B · wrong sentence · medium · `compiler.py` throughout; `errors.py` 3, 29**
Seventeen error codes are string literals at 62 raise sites, with no list of them. Some do not fit: `UnknownType` for a type or role type defined in terms of itself (286, 401), `KeyConflict` for "declares no @key binding" (727), `DuplicateDeclaration` for "is a built-in type" (252), `TypeMismatch` for a key of optional type (506). "Spec section 27" is not a section of `docs/specification.md`.

**A12 · A · defect · low · `compiler.py` 510; `grammar.py` 314; `model/models.py` 181, 300**
`a.args.strip().isidentifier()` is Python's rule for an identifier, not the grammar's. Run: `@role(_x)` is `UnknownRole` and `@role(1x)` is `InvalidAnnotation`. The identifier is defined four times, three times as the same expression and once as this.

**A13 · C · wrong sentence · medium · `printer.py` 11, 96**
"With the argument as compact JSON." Run: it prints `@retention({"a": [1, 2], "days": 30})`, with Python's default spaces. A port that follows the sentence prints another text.

**A14 · A · defect · low · `__init__.py` 66, 87**
`read_text()` with no encoding reads in the encoding of the machine's locale.

**A15 · C · wrong sentence · medium · `grammar.py` 1-10, 61-62, 191-194, 313-378; `ast.py` 3; `compiler.py` 8-15, 64, 68-91, 531-601**
The grammar says it follows "the platform's spec v0.3, sections 5 to 10 and 16", and its comments number those sections. In `docs/specification.md` sections 5, 6 and 7 are the model, the types and the document, and there is no section 16. Also: a highlighter in `studio/src/lib/charter-language.ts`; a comment on how a string used to be read; "`@external` ... which the spec has no syntax for yet" (section 5.3 now lists it); steps "1-2", "4" and "5-6" of a list whose step 3 is gone.

**A16 · A · defect · low · `grammar.py` 65, 116-131, 152-154; `compiler.py` 444-460**
The lexical rules are those of Python's `re`: `\s` is Unicode white space (run: a no-break space separates tokens), `\b` is Unicode-aware, and the white space expression uses a lookahead that some engines lack. `_Balanced` uses a loop with `else`. The argument of an annotation is whatever `json.loads` accepts: run, `NaN` gets through to the model, and `{"a": 1, "a": 2}` is taken as `{"a": 2}` where a document refuses a member written twice.

**A17 · B · wrong sentence · low · `compiler.py` 65, 91, 95, 187-264, 250; `ast.py` 87, 159-161, 251-255; `errors.py` 52-54; `printer.py` 22, 29; `__init__.py` 40-47, 74**
`KNOWN_ANNOTATIONS` is a second name for `BUILTIN_ANNOTATIONS`; `BUILTIN_TYPES` is a second derivation of `SCALAR_NAMES`; `BUILTIN_ROLE_TYPES` is a set of one. `for e in module.kinds` keeps a letter from an earlier word. `Module.protocol`, `CharterError.with_source` and `compile_module` have no caller. `is_key` is the one mark with a property; the others are found inline. The printer imports two words from the grammar and with them the parsing library, and repeats the grammar's number expression. `_collect_declarations` is 80 lines and several jobs. An error text says "pass name=".

**A18 · A · wrong sentence · low · `printer.py` 40, 61-65; `compiler.py` 302; `__init__.py` 50**
A number is printed with `repr`; three generators are spread into one tuple inside a comprehension; `next((v for i, v in enumerate(t.values) if v in t.values[:i]), None)`; `library_from_sources(*sources)`.

### 3.5 `flint.adapters` — `/Users/richard/Code/spall/src/flint/adapters/schemas.py`

**AD1 · B · wrong sentence · low · lines 49-71**
`_TEMPLATE` and the check of a template's members are the engine's, repeated (E10). `_message` checks a template and finds a message.

**AD2 · C · wrong sentence · low · lines 9-11, 16-17**
"(Richard, 2026-11-25: a minimal core, and convenience around it)" is history. "The message schema the front end publishes" names nothing in this repository.

**AD3 · A · wrong sentence · low · lines 62, 100-104**
`next((m for m in ... ), None)`; a dictionary comprehension that drops one member. The comparison at 65-66 is part of E1.

### 3.6 `flint.driver` — `/Users/richard/Code/spall/src/flint/driver/__init__.py`

**DR1 · A · defect · low · lines 110-136**
`drive` and `run` are generators, so the check of the mappers happens at the first item and not at the call. Run: `drive("nonsense", [])` returns a generator; `hop("nonsense", {})` raises at once. `run`'s `RuntimeError` also arises in the middle of iteration. A port with a loop and a list fails at another moment.

**DR2 · B · wrong sentence · low · lines 53, 132, 135**
A registration is a triple by position. Line 132 writes `"accepted"` where the engine exports `ACCEPTED`. To learn whether the line is still moving after the limit, line 135 calls the mappers once more and throws the result away.

**DR3 · C · wrong sentence · low · lines 3-4, 35**
"The words are Richard's (2026-11-25 ...)", "as before". "Transducer" is not a term of the specification.

### 3.7 `flint.verifier` — `/Users/richard/Code/spall/src/flint/verifier/` (sampled)

**V1 · B · real choice · high · the boundary**
What the verifier imports: `flint.model.models`, `.values`, `.identity` (`canonical_json`, `marked`, `content_hash`), `.integrity`, `.synthetic`. Nothing of the engine, the document, the language, the adapters or the driver. What the rest imports from it: one line, `document/__init__.py` 58 (D1). The tests of the engine use `verifier.history` as the reference rules, which is as intended. So the boundary is clean in one direction and has one crossing in the other.

**V2 · B · wrong sentence · low · private names across modules**
`line_safety.py` imports `_rounds_there_are` from `search.py`. Outside `src`: `tests/support.py` 23-24 (`document._type`, `schema._ecma_regex`), `tests/wire/test_chain_liveness.py` 27 (`_machine`), `tests/wire/test_line_safety.py` 35 (`_by_constraints`), five experiment scripts (`history._home`), and `experiments/spall_role_sealing_checks.py` 86 (`engine._view`, `engine._Rules`).

**V3 · A · real choice · low · the patterns that dominate**
Good for a port: 45 frozen dataclasses and string enumerations for every result. Hard: exceptions as ordinary control flow (`Refused` raised by `insert` and caught by the search at `search.py` 689-704; `Spent`, the budget, caught in seven places in `constraints/sets.py`; `ReplayError`; `NoVerdict`); a search object with mutable state; closures inside `verdicts` (`search.py` 1232-1256) and `_judge` and `_canonical` (444, 586); ten generators; states as tuples of frozen sets used as dictionary keys; `Instance` with its own `__eq__` and `__hash__` (`history.py` 61-67). Since one reference verifier is the plan, the choice is to leave these.

**V4 · C · wrong sentence · medium · all files**
In about 5,300 lines: 76 references to the platform's records, 109 to its rule numbers, 39 lines about the Rust plane, 33 to sections. `history.py` 7-8 cites `docs/agent-protocol-language-spec-v0.4-draft.md`, which is not in `docs/`. `docs/borrowed.md` line 32 already lists this as to be dealt with.

**V5 · B · real choice · medium · `verdict.py`**
One module makes a verdict (which needs the whole verifier) and says what the form of a verdict is and whether it shows a protocol safe (which the loader needs). This is D1 from the other side.

## 4. Recurring patterns

**P1. Refusal and problem texts are built in place, with Python's way of showing a value.**
Lines with `{...!r}`: engine 8, model 23, document 6, ail 4, adapters 2, driver 3, verifier 3. Six more show `type(value).__name__`. Raise sites: engine 14, model 56, document 21, ail 62. Examples: `engine/__init__.py` 239; `model/schema.py` 306; `document/__init__.py` 102. The model and the loader stop at the first fault, so the order of checks is part of the text a caller sees; the engine collects every problem. One transformation: decide which texts are compared (E2); for those, one function writes a value as JSON text and one names a JSON kind, and the texts of a package are gathered where they can be read together.

**P2. The text describes the earlier platform.**

| Package | "record 00NN" | "R-n.n-n" | Rust twin, `flint_wire`, `flint.core` (lines) | old section numbers (lines) | dates |
|---|---|---|---|---|---|
| engine | 1 | 0 | 0 | 0 | 4 |
| model | 23 | 10 | 12 | 25 | 5 |
| document | 0 | 0 | 0 | 0 | 0 |
| ail | 3 | 6 | 0 | 25 | 2 |
| adapters, driver | 0 | 0 | 0 | 0 | 2 |
| verifier | 76 | 109 | 39 | 33 | 1 |

Examples: `model/identity.py` 12; `model/models.py` 244-245; `ail/grammar.py` 1. One transformation: a rule cites its identifier in `docs/specification.md` or the paper (`[BSPL L3]`, `[LoST III-C]`), as the specification itself does; sentences about a Rust plane go; how a thing came to be goes to `docs/borrowed.md` or `docs/founding.md`.

**P3. `isinstance` chains over an untagged union.**
Ten functions over `ParamType` in the model, `_type` in the document (the reverse), three over `TypeExpr` in the compiler (`_expand_type`, `_check_digits`, `_lower_type`). Examples: `model/schema.py` 309-353; `model/identity.py` 87-110; `ail/compiler.py` 347-365. One transformation: M7.

**P4. What a JSON value is, said in host terms, differently from place to place.**
"A boolean is not a number" is defended in nine places (`values.py` 39; `models.py` 28, 328-330; `schema.py` 279, 289; `identity.py` 202-208, 289; `verifier/verdict.py` 133; `ail/printer.py` 36). An array is a `list` in `engine` 193 and `schema.py` 331, and a `list` or a `tuple` in `values.py` 52, `identity.py` 234 and 332, `models.py` 35. An object is any `Mapping` to the engine and a `dict` to `schema.py` 339. Names are passed through `str()` in case a key is not a string (`engine` 232, 241; `schema.py` 345, 496). One transformation: a small module that says, once, what each JSON kind is in the host (object, array, string, number, integer, boolean, null) and nothing else uses `isinstance` for that. In a port that module is the JSON library's tag.

**P5. One expression that does several things.**
About twenty in the first two priorities. Examples: `engine/__init__.py` 518; `document/__init__.py` 138-141; `model/models.py` 291. One transformation: a loop, a named boolean, an early return.

**P6. Emptiness, absence and set operators as conditions.**
About twenty-five. Collections: `engine/__init__.py` 304, 496, 503, 509, 514. `x or y` for "the first that is present": `ail/compiler.py` 160, 226, 244, 321, 597-598, 610, 620, 645. One transformation: say `is empty`, `is absent`, `is a subset of` by name; where an empty string or an empty list is a legal value, the test for absence must not also catch it.

**P7. Sorting with no stated order.**
`sorted(..., key=lambda x: x.name)` at `model/identity.py` 107, 116, 134, 152, 162 and `ail/printer.py` 73; plain `sorted` of names at `engine/__init__.py` 192, 231-232, 240-241 and `document/__init__.py` 103-106, 321-332. One transformation: M5's named comparison, used at each.

**P8. Module-level values that are computed or mutable.**
Compiled expressions (`models.py` 181, 300; `identity.py` 83-84; `printer.py` 29); sets and tables that are constants in intent and mutable in fact (`engine/__init__.py` 114-117; `document/__init__.py` 77-94); values computed at import (`schema.py` 78-162; `models.py` 51, 154; `compiler.py` 65). All low; a port makes them constants. The two that matter are the cache (M14) and the cached properties (M1).

## 5. Good for porting; keep

- The engine's public face: seven functions, values in and values out, the forms as plain JSON objects, `apply` and `fill` needing no protocol. No class in the interface, no decorator, no generator, no module state, one closure.
- The engine does not import the reference rules; the tests hold one to the other.
- `model/values.py`: one equality, written kind by kind, with the reason for not using the host's.
- The `*_refusal` functions: a reason or nothing, one wording for every caller. This is the pattern to spread.
- `canonical_form`: explicit, each conditional member commented. `canonical_json`: a hand-written recursive writer, not a library call with options.
- The document reader's table of required and optional members for each object (`_members`).
- `ail/ast.py`: frozen records with tuples; each maps to a record or a sum type.
- The string scalars as regular expressions without lookaround or shorthand classes, and the note on `$` at `schema.py` 264-267.
- Dependency directions: the engine imports the model only; the model imports nothing outside itself; the document imports nothing of the language; the verifier imports the model only; nothing in the core imports an adapter or the driver. The one exception is D1.
- No mutable default argument, no keyword-argument tricks, no metaclass outside the parsing library, absolute imports throughout.

## 6. Not read, or not judged

- **Verifier:** read in full: `verdict.py`. Read in part: `history.py` (lines 1-260), the outline of `search.py`, the exception sites of `constraints/sets.py`, the class list of `runs.py`. Not read: `verify.py`, `analysis.py`, `rounds.py`, `line_safety.py`, and the rest of `constraints/`. The counts for it are from searches of the text.
- **Tests, examples, experiments:** searched for imports of private names only.
- **Not run:** the test suite (as instructed). I ran two short read-only scripts, with no bytecode written, to check the statements marked "(run)"; they are `/private/tmp/claude-501/-Users-richard-Code-spall/39172f68-0b0e-45f1-8c6b-3592661bff89/scratchpad/probe.py` and `/private/tmp/claude-501/-Users-richard-Code-spall/39172f68-0b0e-45f1-8c6b-3592661bff89/scratchpad/probe2.py`. Nothing in the repository was changed.
- **Not judged:** whether the engine's rules are right; anything about BSPL or LoST; speed. Sections 6 to 10 and 14 to 15 of the specification are not written, so I could not tell whether refusal texts, the order of lists, or the names of the members of an outcome are meant to be normative. E1, E2, E17 and M10 turn on that.
- **From memory, to be checked before acting:** that RFC 8785 orders members by UTF-16 code units (M5), and which characters other languages' default JSON encoders escape (M17). I made no web request.
- `docs/founding.md` was not read; a term I call unspecified may be decided there.
