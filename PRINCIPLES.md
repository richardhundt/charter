# Principles

Read this before any design discussion and before changing behaviour. A proposal that breaks one of these is raised with Richard first.

1. **A library, not a framework.** The engine is functions that take values and return values. Nothing registers with it and nothing runs inside it.
2. **Pure.** `step`, `receive`, `enabled` and `verify` do no I/O, read no clock, hold no state between calls and hold no secret. For `step`, `receive` and `enabled` the same inputs give the same outputs in every implementation, equal as JSON values; the form of the state is part of the specification. `verify` has one reference implementation; its verdicts are recorded against the protocol's hash. A canonical form for hashing is defined once in the specification, outside the engine, so that two implementations hash the same state to the same value.
3. **The caller owns the truth.** The engine's guarantees are statements about the record it was handed. Whether that record has what the agent sent and received, and whether the agent sends from one copy of it, is the caller's claim. Copying a record to simulate is a normal use.
4. **Signals are data.** Nothing intercepts. There is no place to register something that could stop or change a step.
5. **One language, no modes.** A protocol is in the language or it is refused, with the reason. There is no second, looser variant behind a switch.
6. **A claim has a proof, or says it has none.** Each statement in the specification and the paper names what it rests on: proved (by whom, checked how), run, or argued. A hedge is replaced by a proof question.
7. **Where we depart from BSPL and LoST, we say so.** `in`, `out`, `nil` and the key keep the papers' meaning. Each rule names its source. Appendix A of the specification lists each departure, with its place in the paper and the reason. A guarantee rests on a proof against the specification, not on the papers.
8. **A rule has a vector.** Every rule of the specification comes with a test vector, and the vectors are what a second implementation is checked against.
9. **Small.** Prefer removing to adding. The engine (`step`, `receive` and `enabled`, with their vectors) should be implementable in a weekend. The verifier and the loader are not held to that. Signing, hash chains, capsules and transports are optional documents and optional packages that depend on the core, never the reverse.
10. **Borrowed code is copied.** No import of the Flint platform and no dependency on it. Copied code is cut down to what the language needs.
11. **Fail loud.** A protocol the verifier has not shown safe is refused, with the reason: by the verifier, and by the reference loader when it is handed a protocol with no safe verdict for its hash. `step` does not check the verdict: it is unsigned, and that it is genuine is the caller's claim. Whether it completes is a verdict, returned as data: proved (and by what), refuted (with the run that sticks), or not established. The engine runs a safe protocol whatever that verdict says.
12. **No GPL code or dependency.**

## Tripwires

Ask these before a design change. A "yes" means stop and talk first.

1. Does it make the engine do I/O, read a clock, or remember something between calls?
2. Does it let something stop or alter a step from outside?
3. Does it add a mode, a flag, or a second way to say the same thing?
4. Does it need two parties to agree on an order, or on which of two messages wins? That is consensus, and it is out of scope.
5. Does it change what a BSPL construct means?
6. Does it rest on an argument nobody has proved?
7. Does it make the core depend on an adapter, a transport, a store or a key?
8. Does it add a rule with no vector?
