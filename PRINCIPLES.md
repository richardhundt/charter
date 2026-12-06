# Principles

Review these principles before any design discussion or behavioral change. Any proposal that conflicts with a principle requires explicit architectural review before proceeding.

1. **A library, not a framework.** The engine consists of functions that take values and return values. Nothing registers with it, and nothing runs inside it.
2. **Pure and deterministic.** `step`, `receive`, `enabled`, and `verify` perform no I/O, read no clock, retain no state between calls, and hold no secrets. For `step`, `receive`, and `enabled`, identical inputs must produce JSON-equal outputs across every implementation; the state format is part of the specification. `verify` has a single reference implementation, and its verdicts are bound to the protocol's content hash. A canonical serialization for hashing is defined once in the specification, outside the engine, so independent implementations hash identical states to identical values.
3. **The caller owns the truth.** The engine's guarantees apply strictly to the record it is handed. Ensuring that a record reflects what an agent actually sent and received—and that the agent sends from a single, unforked copy—is the caller's responsibility. Cloning a record to simulate future moves is a normal, supported use case.
4. **Signals are data.** Outcomes are returned as values, never intercepted. There are no hooks, middleware, or callbacks that can halt or mutate an engine step.
5. **One language, no modes.** A protocol either conforms to the language or is rejected with an explicit reason. Do not introduce compatibility flags, permissive switches, or relaxed dialects.
6. **Every claim cites its evidence.** Every formal statement in the specification and accompanying papers must declare its basis: proved (by whom and checked how), empirically run, or argued. Never hedge; replace unverified assumptions with explicit proof questions.
7. **Document every departure from BSPL and LoST.** `in`, `out`, `nil`, and keys preserve their meanings from the BSPL and LoST papers. Every rule cites its source, and Appendix A of the specification catalogs each departure with its paper reference and rationale. Guarantees rest on proofs against this specification directly, never on citations to the papers.
8. **Every rule has a test vector.** Every normative rule in the specification ships with a corresponding test vector; the vector suite is the conformance target for independent implementations.
9. **Small.** Prefer removing to adding. The core engine (`step`, `receive`, and `enabled`, passing its test vectors) must remain small enough to implement in a weekend; the verifier and loader are exempt from that budget. Signing, hash chains, capsules, and transports belong in optional specifications and packages that depend on the core—never the reverse.
10. **Copy and trim borrowed code.** Do not import or depend on any host platform codebase. Any borrowed code is copied into the repository and pared down to only what the language requires.
11. **Fail loud.** Any protocol the verifier has not proven safe is rejected with an explicit reason—both by the verifier and by the reference loader when handed a document lacking a safe verdict for its protocol hash. `step` does not verify the verdict: verdicts are unsigned, so authenticity is the caller's responsibility. Completion is returned as data—`proved` (and by what method), `refuted` (with a counterexample run that stalls), or `not established`—and the engine executes any safe protocol regardless of its completion verdict.
12. **No GPL code or dependencies.** The repository contains no GPL-licensed code and takes no GPL-licensed dependencies.

## Tripwires

Check every design change against these questions. A **yes** means stop and resolve the conflict before proceeding.

1. Does it make the engine perform I/O, read a clock, or retain state between calls?
2. Does it allow external code to intercept, block, or alter a step?
3. Does it add a mode, a flag, or a second way to express the same construct?
4. Does it require two parties to agree on message order or on which competing message wins? (That is consensus, and it is out of scope.)
5. Does it change the meaning of a BSPL construct?
6. Does it rely on an unproven claim?
7. Does it make the core depend on an adapter, a transport, a data store, or a cryptographic key?
8. Does it add a specification rule without a corresponding test vector?
