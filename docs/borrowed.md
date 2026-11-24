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
_venv/bin/python -B -m pytest tests/wire -q -m "not slow" -p no:cacheprovider
```

## Not borrowed yet

- The other theory notes the founding note lists (sibling bounds, verifying by constraints, the notes the answers link to).
- Flint's notes on the LoST and BSPL papers (`lost_paper.md`, `bspl.md`) are **not copied and will not be**. They read as the papers' text. Richard, 2026-11-24: "we won't be re-publishing them in any modified state. Originals might be okay, I'm not sure, but if uncertain then just leave it out and reference." So Spall cites the papers and quotes a sentence where a rule rests on one:
  - Munindar P. Singh, "Information-Driven Interaction-Oriented Programming: BSPL, the Blindingly Simple Protocol Language".
  - Munindar P. Singh, "LoST: Local State Transfer: An Architectural Style for the Distributed Enactment of Business Protocols".
  - Munindar P. Singh, "Semantics and Verification of Information-Based Protocols", AAMAS 2012.

  Titles and author are as Flint's notes give them. The venue and year of the first two are still to be confirmed against the papers. The proof reader's answers and some borrowed docstrings link to `lost_paper.md` and `bspl.md`; those links do not resolve here and are to become citations.
- Flint's specification draft, which the Spall specification will restrict.
- The Rust twin.
