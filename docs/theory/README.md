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
| `key_shapes_proofs.md` | Flint's proofs for the key shapes the verifier covers; borrowed with the code because a test reads it |

The answers are hand proofs by one reader and are not mechanically checked. `../founding.md` says what was run and what was only read.

The links of `safe_and_completes_proofs.md` to its scripts do not resolve here: the scripts are `../../experiments/section8_record_invariants.py`, `section8_tasks.py`, `section8_completion.py` and `section8_templates.py`.

The first five answer files (not `sealed_values_proofs.md` and not `safe_and_completes_proofs.md`) were written inside the Flint platform checkout. Their relative links (`../../packages/…`, `../decisions/…`, `lost_paper.md`, `key_shapes_proofs.md`) point into that checkout, at `/Users/richard/Projects/flint-platform`, and do not resolve here yet.
