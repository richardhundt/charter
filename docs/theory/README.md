# Theory

Formal problem statements, proofs, and counterexamples underlying the Charter peer-model execution engine, compact cell records, and static verifier.

| File | Summary |
|---|---|
| [peer-records-proof-question.md](peer-records-proof-question.md) | Peer model where each agent keeps its own record ([specification.md](../specification.md) §9): send conflicts, slot-set reading, equivalence with LoST, safety, record unions, shared records, and templates; nine claims |
| [peer_records_proofs.md](peer_records_proofs.md) | Per-agent record invariants, conflict-free sends, slot-set reading, and unique templates hold; record union fails in general (`ForkEntry`) and holds iff records agree on each entry key; search can report conflicts without second production (`PartialPick`); shared multi-role records differ from separate peer records (`EarlyKnowledge`, `OnlyOpen`) |
| [enactment-key-proof-question.md](enactment-key-proof-question.md) | Every message carries every entry key (`MSG-9`) and each agent keeps one record per enactment; seven claims |
| [enactment_key_proofs.md](enactment_key_proofs.md) | Every message belongs to one enactment; enactment records unite absent a second production; enactments do not interact on safety; receiver's first slot may be a later message (`FirstReceipt`); search still exhibits false conflict reports (`PartialPickW`); `TPL-3` without minted entry-key values offers unfillable templates |
| [peer-completion-proof-question.md](peer-completion-proof-question.md) | Completion for peers keeping separate records ([specification.md](../specification.md) §8.3): done as a property of sent messages, equivalence with LoST liveness, settled states, and asynchronous vs. synchronous completion; five claims |
| [peer_completion_proofs.md](peer_completion_proofs.md) | For safe protocols with seed-matched external keys (`SeedMismatch` refutes unconstrained choice), peer completion matches LoST liveness; settled states suffice; `RetryCross` and `CrossStuck` separate asynchronous and synchronous completion; sufficient declaration condition and finite-message implication proved |
| [compact-record-proof-question.md](compact-record-proof-question.md) | Record-as-cells representation ([specification.md](../specification.md) §9.1): slot naming, equivalence with the slot record, uniqueness, existence of next record, engine decision invariance; five claims |
| [compact_record_proofs.md](compact_record_proofs.md) | Claims 1, 2, 4, and 5 hold; claim 3 fails for message-unnamed rows (`NameOnly`) and holds for `(message, row)` pairs; independence of all eight cell-record rules (`REC-15`–`REC-22`); host-equality defect identified (`JsonRound`) |
| [key_shapes_proofs.md](key_shapes_proofs.md) | Fixed-palette and deletion proofs for the key shapes covered by the verifier (hierarchical chains and unbridged siblings) |
