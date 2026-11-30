# Proofs and code: what is built, and what is on the shelf

Status: 2026-11-30. Written on Richard's word that day: "it matters to me that we can snapshot our thinking and get back to it at a later date."

This note puts each result of the proof reader about the reference verifier beside the code that uses it and the test that holds the code. The second table is the shelf: results that are proved and that no code uses. Nothing on the shelf is needed for version 0.1 (see "The finish line" in [founding.md](founding.md)).

Each proof is a proof by hand, by the proof reader. No machine checked one. "Followed" says that Claude went through the proof against the rules of section 9 of the specification. "Read" says that Claude read it and did not derive it.

## Built, with its proof and its test

The verdict on completion is made in `src/flint/verifier/completion.py`. Each way has a name, which a verdict writes in `by`.

| Way | The protocol | Proof | Claude | Held by |
|---|---|---|---|---|
| `one level` | each message has each key | ninth answer, sections 1 and 2 | followed | `tests/verdict/test_completion.py`: each step and each "done" against the engine; each `proved` checked whole against the engine |
| `one round` | a task and its rounds, each message with each entry key, no round that mints an entry key; a check finds no round that can change what the task can send | ninth answer, section 5 | read | the same; each `proved` checked whole against the engine with one round |
| `rounds` | the same shape, where the check finds such a round; round key of infinitely many values | eighth answer, sections 5–6; ninth answer, section 3 | followed | each step and each "done" against the engine; the numbers rest on the proof alone |
| `round messages` | exactly one key is not an entry key; a round can mint an entry key; a message can have some of the entry keys | tenth answer, sections 1 to 4 | sections 1 and 2 followed, the numbers read | the same |
| `chosen round` | the shape of `round messages`, where one message starts a round and a record has at most one other message of a round; a second round with only its start is done at each done set of one round | tenth answer, section 5 (c) | read; the answer's script tries it on six protocols | the same; each `proved` checked whole against the engine with one round; a test that it and `round messages` give the same verdict and run where the two apply |
| `every value` | a round key of 32 values or fewer | eighth answer, section 8; ninth, section 4; tenth, section 3 | followed | the same; `FiniteLessons`, `DecimalLessons` |
| a run with `refuted` | each of the above | ninth answer ("Reconstruct a synchronous witness") | followed | each run is replayed with the engine, in the verifier and again in the test |
| the count of values of a type | section 6.3 of the specification | ninth answer, section 4 | followed | `tests/verdict/test_domain.py` |

The verdict on safety is older and is not changed by this work: `transfer`, `mutual visibility`, `exposed pairs` (section 8.4 of the specification gives the basis of each).

## The shelf: proved, and not built

| | Result | Proof | Claude | What an author would get | What it takes |
|---|---|---|---|---|---|
| 1 | Two more checks that one round decides, for a protocol with one key below its entry keys: (a) no round mints an entry key, no round can teach a task sender, and a condition on the entry keys; (b) at most one round can ever start | tenth answer, section 5 (a) and (b) | read | more protocols with a round key of a large finite type get an answer | (b) is a few lines; (a) is about 80 lines and its tests |
| 2 | A simpler check behind `one round`, which certifies more | ninth answer, section 5 ("A simpler synchronous certificate") | read | a protocol such as `PairedLesson` is decided from one round | about 40 lines in the place of, or beside, the inherited check; `experiments/one_record_solver/autonomy.py` tries it |
| 3 | Pairs that can be left out of the count `D`, in three ways, the third stronger on one record | ninth answer, section 6 | read | nothing new is decided; the walks of `rounds` are smaller | small |
| 4 | For each protocol the least of the proved numbers; and a count by the declarations (`1 + m + d`) for a protocol with round mints | tenth answer, section 4 | read | nothing new is decided unless a walk passed its budget; `ThreePicks` needs 5 rounds in the place of 7 | small to medium; more tests than code |
| 5 | Numbers for a chain of keys, for sibling keys that no message has together, and for finite keys beside independent infinite keys | eighth answer, sections 5–6 (the table of "Results for a verifier") | read | a protocol with rounds inside rounds, or with two kinds of round, gets an answer. Today that is `not established` | long. The numbers are proved against the engine. That a step of the machine is a transaction that the engine accepts is proved only for one key below the entry keys, so a proof question comes first, and then a build of the size of stages A and B. The inherited machine for nested rounds (`src/flint/verifier/constraints/sets.py`) is the starting point |
| 6 | For two keys of infinite type that one message has together, no program computes the numbers | eighth answer, sections 5–6 ("Why neither A nor B is computable") | read; the cited theorem not read | nothing to build: the verdict stays `not established` | nothing |
| 7 | `MixedPairs` is safe on one line, by an exact formulation of support | second answer (`theory/one_line_safety_proofs.md`), section 3 | not followed | the verifier shows such a protocol safe (backlog item 1 of the founding note) | medium; the proof has to be followed against the solver first |

## Postponed removals

| What | Why it waits | Record |
|---|---|---|
| The code for completion under LoST (`constraints/sets.py`, `histories.py`, `answers.py`, parts of `search.py` and `verify.py`), with about 940 tests and three vector files | no verdict uses it; five scripts of the proof reader use its verdict; item 5 of the shelf starts from it; the cut goes through code that safety shares | founding note, "the code for completion under LoST stays", 2026-11-30 |
| The older helper for the count of values of a type (`synthetic.domain_size`), which is wrong for several finite scalars | only the searches under LoST use it; correcting it changes the numbers of rounds of safety's searches, which is a change of its own | founding note, stage A |
| `forbidden_receipts` in `verifier/verdict.py` | no verdict uses it; `experiments/section8_completion.py` calls it | founding note, stage A |

## Where the thinking is

| Subject | File |
|---|---|
| Each question and each answer, as sent | `docs/theory/`, listed in its `README.md` |
| The scripts of each answer | `experiments/`, listed in its `README.md` |
| Each decision, with Richard's words and the date | [founding.md](founding.md) |
| What was checked after each change | [borrowed.md](borrowed.md) |
