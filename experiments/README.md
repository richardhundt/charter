# Experiments

The scripts that checked the proof reader's answers on 2026-11-24. They were written against the platform's engine and copied from `experiments/key_shapes/` in the Flint platform checkout. Since the engine was borrowed (see [../docs/borrowed.md](../docs/borrowed.md)) they are re-pointed at the copy here: `flint.wire` became `spall`, and their paths became this repository's. Nothing else in them was changed.

Run from the repository root, one at a time:

```sh
_venv/bin/python -B experiments/line_serial_checks.py
_venv/bin/python -B experiments/fork_union_witness.py
_venv/bin/python -B experiments/fork_order_checks.py
_venv/bin/python -B experiments/fork_line_certificate.py
_venv/bin/python -B experiments/one_line_safety.py
_venv/bin/python -B experiments/line_pair_checks.py
_venv/bin/python -B experiments/line_seed_checks.py
_venv/bin/python -B experiments/line_copy_checks.py
_venv/bin/python -B experiments/binding_state_walk.py
_venv/bin/python -B experiments/binding_mint_checks.py
_venv/bin/python -B experiments/binding_fork_checks.py
_venv/bin/python -B experiments/binding_slot_checks.py
```

Each has an internal time limit of at most 50 seconds and a cap on states. All twelve were run here against the copy on 2026-11-24 and gave the results they gave in the Flint platform checkout. They were run again on 2026-11-25, after the engine, the verdict, the adapters, the driver and the annotations went in, with the five scripts below that came later: all twelve print what they printed, and the five end without error.

| Script | Checks |
|---|---|
| `line_serial_checks.py` | one line against L: `Crossing`, `RetryCross`, duplicates, an external root, a disabled first mint |
| `fork_union_witness.py` | `ForkConflict`: both unions refused on a safe, live protocol; the mint that must be on the parent's line |
| `fork_order_checks.py` | which forked runs L can replay, in three senses; the receipt-cut test against exhaustive delivery |
| `fork_line_certificate.py` | the cheap text check (`uncertified`) and bounded walks that compare it with real runs |
| `one_line_safety.py` | walks one line up to its first double production on ten protocols; mutual visibility against what the walk finds; completion on the safe ones; `OpenOnly` |
| `line_pair_checks.py` | the pair verifier with the mutually visible pairs left out: `MixedPairs`, `Coincident`, `FreshChoice` |
| `line_seed_checks.py` | seeds that differ (`SplitSeed`), a broken home (`LostHome`), keys minted under two parents and two at once, a mint with a co-output |
| `line_copy_checks.py` | what a role's view must keep (`Forget`); two roles opening from copies of one line (`EitherOpens`); `TwoRecipients` |
| `binding_state_walk.py` | the bindings state beside the rows on 14 protocols: the fold, enablement for every role, completion, repeats by slot |
| `binding_mint_checks.py` | a carried key tuple against a minted one: `Project`, `SameBindings`, `TwoParents`, `SeenFirst` |
| `binding_fork_checks.py` | the strict key rule against the six fork counterexamples; forks under the rule (`KeyRelay`, `LocalNil`) |
| `binding_slot_checks.py` | what the bindings forget: `SeedEcho`, `JoinEcho`, `EchoBits`, `Bid` against `Ask` |
| `lookup_witnesses.py`, `history_lookups.py` | two scripts of the platform from an earlier question, copied because `binding_state_walk.py` imports `Seeded` from the first and the first imports the second |
| `census.py` | a rough count of which charter files pass the two text checks. It lists files with `git ls-files`, so here it counts the copied charters once they are committed; the numbers in the founding note are from the Flint platform checkout |
| `slot_rebuild_checks.py` | written here on 2026-11-24, not the proof reader's: walks every one-line run of `StopAbove`, `LearnedBelow` and `Refund` at small palettes and checks that each line is rebuilt exactly from the seed, the values and the slots, with the same enablement; key integrity only, the strict key rule not assumed |
| `slot_rebuild_walk.py` | the proof reader's, with the fourth answer: walks eight protocols at one and two values of each inner key and compares the line with the state rebuilt from the seed, the values and the slots, on rows, completion, blockers, insertion, repeats, second productions and the completion of a transaction; `LostHome` and `CarryOnly` controls. Here it reads this repository's `Refund` fixture, which has one parameter fewer than the example the original reads, so that one row's counts are lower. Changed on 2026-11-26 in one place: the second `LostHome` variant also drops the declaration of `p`, since a parameter that no message produces is now refused; the counts are as before |
| `slot_order_checks.py` | the proof reader's: what still depends on the order of arrival (`ReportOrder`, `RoundOrder`), and a repeat that stays enabled (`Echo`) |
| `slot_value_checks.py` | the proof reader's: a present `null`, two spellings of a `Decimal` and of a `DateTime`, and `true` against `1` in a `JSON` value. Changed here in two ways: it asks the package's own check where the original asked a schema validator, and its last case now asserts that `true` and `1` are two values, which is the rule here since 2026-11-25; the original, on the platform, asserts that Python's equality takes them for one |
| `slot_locality_checks.py` | the proof reader's: a send taught by a row with fewer keys (`Shorter`), two lines with the same values and key tuples seen and different enablement (`RoundMask`, `RoundCarrier`), and `StopAbove` under a fork |
| `sealed_value_checks.py` | written here on 2026-11-25, not the proof reader's: on every charter fixture with key integrity, asks the engine the same questions of a state in the clear, of one with every value a role does not know replaced by a token, and of one with every non-key value replaced; twice, with each sealed value its own token and with every sealed value the same token, the token being the proof reader's, which is no JSON value; for the proof question `docs/theory/sealed-values-proof-question.md` |
| `spall_role_sealing_checks.py`, `spall_erasure_checks.py`, `spall_sealed_key_checks.py`, `spall_visibility_checks.py` | the proof reader's, for the fifth answer (`docs/theory/sealed_values_proofs.md`): a relay and the reveal it needs, equal values at two homes, all masks of three cells against eight transactions, a one-value type, the false repeat with a JSON marker, a forged state with two producers, the least key example, and a present `null` against `nil`. Copied as they were, but for the last check of `spall_sealed_key_checks.py`, which asserted a defect of the engine, then the fixed behaviour, and since 2026-11-26 asserts that its protocol (`Never`, a value that no message produces) is refused when it is made |
| `section8_record_invariants.py`, `section8_tasks.py`, `section8_completion.py`, `section8_templates.py` | the proof reader's, for the sixth answer (`docs/theory/safe_and_completes_proofs.md`), under the names `record_invariants.py`, `tasks.py`, `completion.py` and `templates.py`: rows that stay fixed, two mints of one key, records written by hand; a run of S with two tasks that the engine does not have, and a protocol that completes in S and not in the engine; a task that only another task can complete; a protocol in which an accepted transaction has no message template. Copied as they were, but for the last control of the first, which expected the engine to refuse a protocol with two homes and, since `MSG-8`, expects the compiler to. Changed again on 2026-11-30, for `OUT-11`: `section8_templates.py` and `section8_tasks.py` asserted that the engine accepts a second mint of an entry key at the same value, which was the proof reader's counterexample; each now asserts the refusal `already minted`, with a dated comment that gives what it asserted and printed at `9fc5280`. Changed once more on 2026-11-30, for `REC-11`: `section8_completion.py` asserted that the engine answers `false` for a record written by hand with a foreign value of an external key; it now asserts that the engine refuses the record, with a dated comment, and its second line of output says so. |
| `mint_once_safety.py`, `mint_once_record_checks.py`, `mint_once_reverse_completion.py`, `mint_once_completion.py`, `mint_once_selection.py` | the proof reader's, for the seventh answer (`docs/theory/mint_once_proofs.md`), under the names `safety.py`, `record_checks.py`, `reverse_completion.py`, `completion.py` and `selection.py`: a protocol that is safe only with `OUT-11` (`ExclusiveMint`); `HeldEntryStamp` in L, where every state can finish, and in the engine, where 11 of 19 records can; a protocol that completes only with `OUT-11` (`SaveOneFinisher`); the five bindings of `ChosenRound`; one of two open rounds chosen without minting an entry key (`TwoCandidates`), and a round copied to a new value (`MoreCandidates`). Changed by Claude, each with a dated comment: `record_checks` imports the two scripts beside it under the names of this folder; `safety`, `record_checks` and `reverse_completion` take the engine on the path to be the one with `OUT-11` when no argument is given (the proof reader ran each with `E`, from the source at `edcc0f3`, and with `Eprime`). Changed once more on 2026-11-30, when `DON-1` was written for one task: `record_checks` called the engine's `_tasks` and `_is_of`, which are gone, and now calls `_has_task` and `_bindings`, with a dated comment that gives the lines as they were; its output is the same |
