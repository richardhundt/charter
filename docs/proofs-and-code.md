# Proofs and Code: Single-Record Archive

**Status:** Historical snapshot (2026-11-30, updated 2026-12-01). When the project adopted the peer model on 2026-12-01, each agent became responsible for its own record rather than sharing a single enactment-wide record. Verification under the peer model is implemented in `src/charter/verifier/verdict.py` and specified in Sections 8.3 and 8.4 of [specification.md](specification.md).

The single-record completion and safety checkers listed in the first table (`verifier/completion.py` and `verifier/line_safety.py`, along with their tests) were removed from the active codebase and are archived at commit `70a14b7`. Their proofs remain valid for the single-record model, and all results below are shelved. The LoST liveness verifier that had been removed on 2026-11-30 (archived at `d3a0d5e` and removed in `62e4247`) was subsequently restored to decide peer-model completion.

This document maps each formal proof review result for the single-record verifier to its implementation and tests, followed by shelved results that were proved but never implemented. None of the shelved items were required for version 0.1 (see the milestone table in [founding.md](founding.md)).

In the review column, **Verified step-by-step** indicates that the proof was checked line by line against Section 9 of the specification; **Reviewed** indicates that the proof was read without independently re-deriving every step.

## Implemented for the Single-Record Model (Archived at `70a14b7`)

Single-record completion verification lived in `src/charter/verifier/completion.py`. Each strategy wrote its name to the verdict's `by` list.

| Strategy | Protocol Class | Proof Reference | Review Depth | Test Coverage |
|---|---|---|---|---|
| `one level` | Every message carries every key | 9th proof review, Sections 1–2 | Verified step-by-step | `tests/verdict/test_completion.py`: each step and `done` check compared against the engine; every `proved` verdict checked exhaustively against the engine |
| `one round` | Task plus rounds; every message carries every entry key; no round mints an entry key; static check shows no round alters task-level enabledness | 9th proof review, Section 5 | Reviewed | Same suite; every `proved` verdict checked exhaustively against the engine with one round |
| `rounds` | Same shape where a round can affect task-level enabledness; infinite round-key domain | 8th proof review, Sections 5–6; 9th proof review, Section 3 | Verified step-by-step | Each step and `done` check compared against the engine; round bounds rely on the proof alone |
| `round messages` | Exactly one non-entry key; rounds may mint entry keys; messages may carry a subset of entry keys | 10th proof review, Sections 1–4 | Sections 1–2 verified step-by-step; bounds reviewed | Same suite |
| `chosen round` | `round messages` shape where one message starts a round and at most one other round message occurs per record; a second round with only its start message preserves `done` at every one-round `done` set | 10th proof review, Section 5(c) | Reviewed; verified empirically on 6 protocols | Same suite; every `proved` verdict checked exhaustively against the engine with one round; cross-checked against `round messages` for identical verdicts and witness runs |
| `every value` | Round key with at most 32 values | 8th proof review, Section 8; 9th, Section 4; 10th, Section 3 | Verified step-by-step | Same suite; `FiniteLessons`, `DecimalLessons` |
| Witness run for `refuted` | All classes above | 9th proof review ("Reconstruct a synchronous witness") | Verified step-by-step | Every witness run is replayed through the engine in the verifier and again in the tests |
| Type domain cardinality | Section 6.3 of the specification | 9th proof review, Section 4 | Verified step-by-step | `tests/verdict/test_domain.py` |

Single-record safety checks predated this completion work and used three strategies: `transfer`, `mutual visibility`, and `exposed pairs` (documented in the single-record version of Section 8.4).

## Shelved Results (Proved, Not Implemented)

| # | Result | Proof Reference | Review Depth | Author Benefit | Estimated Effort |
|---|---|---|---|---|---|
| 1 | Two additional one-round completion criteria for protocols with one key below the entry keys: (a) no round mints an entry key, no round informs a task sender, and an entry-key condition holds; (b) at most one round can start | 10th proof review, Section 5(a)–(b) | Reviewed | Decides more protocols with large finite round-key types | (b) is a few lines; (a) is ~80 lines plus tests |
| 2 | Simpler one-round certificate behind `one round` with wider coverage | 9th proof review, Section 5 ("A simpler synchronous certificate") | Reviewed | Decides protocols such as `PairedLesson` using one round | ~40 lines replacing or supplementing the inherited check; prototyped in `experiments/one_record_solver/autonomy.py` |
| 3 | Three ways to exclude pairs from the bound count `D`, the third stronger on a single record | 9th proof review, Section 6 | Reviewed | No new protocols decided; shrinks state-space walks for `rounds` | Small |
| 4 | Taking the minimum of all applicable proved bounds per protocol, plus a declaration-based bound (`1 + m + d`) for protocols with round mints | 10th proof review, Section 4 | Reviewed | Only affects protocols hitting search budgets; reduces `ThreePicks` from 7 rounds to 5 | Small to medium; more tests than code |
| 5 | Round bounds for key chains, disjoint sibling keys, and finite keys alongside independent infinite keys | 8th proof review, Sections 5–6 ("Results for a verifier") | Reviewed | Decides nested rounds and multi-kind rounds (otherwise `not established`) | Large. Bounds are proved against the engine, but machine-step correspondence with the engine is proved only for one key below the entry keys, requiring a proof before implementation. The archived nested-round machine is at commit `d3a0d5e` (`src/charter/verifier/constraints/sets.py`) |
| 6 | Non-computability of bounds when one message carries two infinite-domain keys together | 8th proof review, Sections 5–6 ("Why neither A nor B is computable") | Reviewed (cited theorem not independently checked) | None: verdict remains `not established` | None |
| 7 | Exact support formulation proving `MixedPairs` safe on a single line | 2nd proof review ([theory/one_line_safety_proofs.md](theory/one_line_safety_proofs.md)), Section 3 | Not re-derived | Proves `MixedPairs`-shaped protocols safe (backlog item 1 in [founding.md](founding.md)) | Medium; requires verifying the proof against the solver first |

## LoST Liveness Removal (2026-11-30) and Retained Components

On 2026-11-30, while completion was decided on a single record, the unused LoST liveness verifier was removed (last present at commit `d3a0d5e`; removed in `62e4247`) and later restored on 2026-12-01 for the peer model. See [founding.md](founding.md) for full verification details.

| Removed on 2026-11-30 | Scope |
|---|---|
| `constraints/sets.py`, `histories.py`, `answers.py` | Three modules deciding LoST liveness via message sets and histories |
| Liveness graph and liveness branch in `search.py` | Reduced the main entry point to `safety_under_lost` |
| Liveness reporting in `verify.py` | Liveness report fields and text formatting |
| `forbidden_receipts` in `verdict.py`; two liveness bounds in `rounds.py`; two types in `runs.py`; failing-state replay in the constraint machine | Used exclusively by the removed LoST liveness code |
| Three test files (liveness, chain liveness, one-child), liveness sections of nine test files and two helpers | Cases in three vector files, `liveness` fields in three others, and two counts in a fourth |
| Borrowed platform report (`verify.py`, `analysis.py`), removed in a second pass (`62e4247`) | Eight structural diagnostics and platform `apply` behavior. Safety verdict text was kept in `safety_text.py`. Dropped: reporting unreachable messages |

| Retained on 2026-11-30 | Rationale |
|---|---|
| Complete LoST safety verifier | Used by `transfer`; identical output before and after on 602 protocols across two budgets |
| Legacy `synthetic.domain_size` helper (inaccurate for several finite scalars) | Read by LoST safety searches; fixing it alters round bounds and was left as a separate change |
| LoST `complete`, `done`, `agrees`, and `give` in `history.py` | Not called by the verifier; retained for test and experiment comparisons against the engine |
| Protocol definitions in `liveness.json`, `chain_liveness.json`, and `one_child.json` | Referenced by safety vectors and tests |
| 17 scripts in `experiments/at_d3a0d5e/` and 4 in `experiments/one_record_solver/` | Depend on code present at `d3a0d5e`; indexed in `experiments/README.md` |

## Document Index

| Topic | Location |
|---|---|
| Formal proof questions and proof reviews | `docs/theory/` (indexed in `docs/theory/README.md`) |
| Experiment and verification scripts | `experiments/` (indexed in `experiments/README.md`) |
| Architecture decisions and history | [founding.md](founding.md) |
| Upstream code provenance and verification log | [borrowed.md](borrowed.md) |
