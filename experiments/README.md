# Experiments

Copies of the scripts that checked the proof reader's answers on 2026-11-24. They import Flint's engine (`flint.wire`) and read Flint's test vectors, so for now they run from the Flint platform checkout, where the originals are:

```sh
cd /Users/richard/Projects/flint-platform
_venv/bin/python -B experiments/key_shapes/line_serial_checks.py
_venv/bin/python -B experiments/key_shapes/fork_union_witness.py
_venv/bin/python -B experiments/key_shapes/fork_order_checks.py
_venv/bin/python -B experiments/key_shapes/fork_line_certificate.py
_venv/bin/python -B experiments/key_shapes/one_line_safety.py
_venv/bin/python -B experiments/key_shapes/line_pair_checks.py
_venv/bin/python -B experiments/key_shapes/line_seed_checks.py
_venv/bin/python -B experiments/key_shapes/line_copy_checks.py
_venv/bin/python -B experiments/key_shapes/binding_state_walk.py
_venv/bin/python -B experiments/key_shapes/binding_mint_checks.py
_venv/bin/python -B experiments/key_shapes/binding_fork_checks.py
_venv/bin/python -B experiments/key_shapes/binding_slot_checks.py
```

Each has an internal time limit of at most 50 seconds and a cap on states. Once the engine is borrowed into this repository they are re-pointed at it.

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
| `lookup_witnesses.py` | a Flint script from an earlier question, copied because `binding_state_walk.py` imports `Seeded` from it |
| `census.py` | a rough count of which Flint charter files pass the two text checks; run from the Flint checkout with `experiments/key_shapes` on the path |
