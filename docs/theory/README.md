# Theory

| File | What |
|---|---|
| `fork-on-a-new-key-proof-question.md` | the question put to the proof reader on 2026-11-24: models L, S and F, and seven claims |
| `forked_line_proofs.md` | the proof reader's answer: what holds, what is refuted, the counterexamples and the text checks |
| `forked_line_coverability.md` | the proof that the exact condition for forking is decidable |
| `one-line-safety-proof-question.md` | the second question, 2026-11-24: safety on one line proved without going through L, six claims |
| `one_line_safety_proofs.md` | the proof reader's answer to it, the same day |
| `bindings-state-proof-question.md` | the third question, 2026-11-24: under a strict key rule, is the state of one line its bindings? Nine claims |
| `one_line_bindings_proofs.md` | the proof reader's answer to it, the same day |
| `slots-rebuild-proof-question.md` | the fourth question, 2026-11-24: under key integrity alone, is the line rebuilt from the seed, the values and the slots? Eight claims |
| `slot_rebuild_proofs.md` | the proof reader's answer to it, 2026-11-25 |
| `sealed-values-proof-question.md` | the fifth question, 2026-11-25: what does a step need in the clear? Nine claims |
| `sealed_values_proofs.md` | the proof reader's answer to it, the same day |
| `safe-and-completes-proof-question.md` | the sixth question, 2026-11-29: are "safe" and "completes" of the specification's section 8.3 what the proofs are about? Nine claims, against the text of section 9 |
| `safe_and_completes_proofs.md` | the proof reader's answer to it, the same day: `SAF-1` holds for the engine of section 9; what carries over from the earlier answers and what does not; the message templates do not offer every accepted transaction |
| `mint-once-proof-question.md` | the seventh question, 2026-11-30: a record mints an entry key once (`OUT-11`). Five claims: safety carries over; each accepted transaction has one template; nothing changes without a message of a round that mints an entry key; when such a protocol completes; what only this lets a protocol say |
| `mint_once_proofs.md` | the proof reader's answer to it, the same day: safety and `SAF-1` hold with `OUT-11`, strictly; each accepted transaction has exactly one template; completion changes in the two directions; choosing one round without such a message is possible only among finitely many rounds that are already open |
| `one-line-walk-proof-question.md` | the eighth question, 2026-11-30: which bounded walk of one line decides "completes". Nine claims: renaming of values, one first record, the values of non-keys, the values of a minted key, a small stuck record, a repair inside a limit, the exact test with two numbers, a key of finite type, and candidate numbers |
| `one_line_walk_proofs.md` | the proof reader's answer to it, the same day: a bounded walk decides completion for a protocol with one key of infinite type below its entry keys, also with a round mint, and for chains and for sibling keys that no message has together; the numbers proposed in the question are wrong in the two directions; no numbers can be computed for every key shape, by a reduction from a finite satisfiability problem that is undecidable |
| `one-record-solver-proof-question.md` | the ninth question, 2026-11-30: the inherited solver's walk for completion with every message received at once. Six claims: the machine reaches what the engine reaches; a protocol of one level is decided by its sets; a task with rounds is decided at the numbers of the eighth answer; a round key of finite type; and two shortcuts, one round is enough by the solver's check, and pairs that can be left out of the count |
| `one_record_solver_proofs.md` | the proof reader's answer to it, the same day: the machine with immediate choices decides completion on the two shapes, for a protocol that is safe on one record, and with one more mask for rival producers also without that premise; the empty set is judged; the round numbers hold, and a finite round key is walked in full; "one round is enough" holds for every round key that has a value, with a simpler check; each of the three ways to leave a pair out holds. A step must be tested before its target is marked as seen, and a run that is shown must be in an order that the engine accepts |
| `round-mint-solver-proof-question.md` | the tenth question, 2026-11-30: the solver's machine for a protocol with one key below its entry keys, when a round mints an entry key or a message has only some of the entry keys. Five claims: a step with one more test is a transaction that the engine accepts; done as a test on a set; the decision at the numbers of the eighth answer; smaller numbers where they are proved; whether one round can decide |
| `round_mint_solver_proofs.md` | the proof reader's answer to it, the same day: the machine with the two new tests of a step and the test of done in five statements decides completion for every protocol with one key below its entry keys, with no premise of safety; a stuck set exists within `S` rounds and a set with `c` rounds repairs within `c + S − u`, `u` the round messages already present, and both numbers are attained; the inherited check for one round is wrong on this class in the two directions, and three other checks are given, one of which decides `ChosenRound` and `Quotes` from one round |
| `peer-records-proof-question.md` | the eleventh question, 2026-12-01, not sent: each agent keeps its own record (the peer model, `../section-9-for-peers.md`). Nine claims: the record of an agent; no conflict when an agent sends; only the set of slots is read; the engine and L have the same runs; safety as "no second production"; the union of records is a record; one record for several roles; the templates without `OUT-11`; what each claim needs |
| `key_shapes_proofs.md` | Flint's proofs for the key shapes the verifier covers; borrowed with the code because a test reads it |

The answers are hand proofs by one reader and are not mechanically checked. `../founding.md` says what was run and what was only read.

The links of `round_mint_solver_proofs.md` to its script, its results and its charters do not resolve here: the files are in `../../experiments/round_mint_solver/`.

The links of `one_record_solver_proofs.md` to its scripts and charters do not resolve here: the files are in `../../experiments/one_record_solver/`, under the names that the answer gives them.

The links of `one_line_walk_proofs.md` to its scripts and charters do not resolve here: the files are in `../../experiments/one_line_walk/`, under the names that the answer gives them.

The links of `mint_once_proofs.md` to its scripts do not resolve here either: the scripts are `../../experiments/mint_once_safety.py`, `mint_once_record_checks.py`, `mint_once_reverse_completion.py`, `mint_once_completion.py` and `mint_once_selection.py`.

The links of `safe_and_completes_proofs.md` to its scripts do not resolve here: the scripts are `../../experiments/section8_record_invariants.py`, `section8_tasks.py` and `section8_templates.py`, and `../../experiments/at_d3a0d5e/section8_completion.py`, which runs at commit `d3a0d5e` and not after it (see the experiments' index).

The first five answer files (not `sealed_values_proofs.md` and not `safe_and_completes_proofs.md`) were written inside the Flint platform checkout. Their relative links (`../../packages/…`, `../decisions/…`, `lost_paper.md`, `key_shapes_proofs.md`) point into that checkout, at `/Users/richard/Projects/flint-platform`, and do not resolve here yet.
