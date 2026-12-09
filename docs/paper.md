# Paper

**Charter and Agent Interaction Language: Pure, Store-Free Peer Enactment of Information Protocols with Canonical Cell Records and Load-Time Safety Verdicts**

*Richard Hundt · December 2026 · 24-page preprint*

<div class="charter-actions" markdown>
[Read / Download PDF](../paper/charter.pdf){ .charter-btn .charter-btn--primary }
[LaTeX Source](../paper/charter.tex){ .charter-btn }
[Bibliography (BibTeX)](../paper/references.bib){ .charter-btn }
</div>

## Abstract

Information-driven interaction protocols—pioneered by Singh's Blindingly Simple Protocol Language (BSPL) and Local State Transfer (LoST) architectural style and expanded by Chopra, Christie, and Singh across Bungie, Mandrake, Kiko, Langshaw, Peach, and Strabo—enable decentralized multiagent coordination over asynchronous, unordered networks without central orchestrators or consensus. Yet operationalizing these protocols as an interoperable, cross-language engineering standard across heterogeneous agents and enterprise storage architectures exposes five concrete gaps: storage-coupled adapters rather than a storage-agnostic pure transducer, unpartitioned multi-enactment histories lacking a guaranteed commutative state merge, duplicated order-sensitive message logs, untyped cross-language values, and deployment-time reliance on unverified protocols.

This paper presents **Charter** and **Agent Interaction Language (AIL)**, a strictly two-layered protocol standard and zero-dependency reference implementation grounded directly in BSPL and LoST. Part I (*Charter*) defines a typed, content-hashed JSON protocol document format (`charter.protocol/1`), mandatory load-time safety verdicts, a pure store-free peer transducer over caller-owned enactment records, and language-agnostic conformance test vectors. Part II (*AIL*) provides a human-authored charter syntax with static composition flattening. Building on key integrity (`MSG-8`) and a strengthened enactment-key rule (`MSG-9`) requiring every message to carry all entry keys, we formalize per-agent execution semantics and prove six core properties (manually checked, with explicit counterexamples where hypotheses are tight): conflict-free private sends, cross-enactment isolation, order-independent record union (`UNI-2`), soundness (and conservative incompleteness) of static safety transfer, equivalence of peer completion to LoST liveness under seed-matched external keys, and a canonical bijection (`UNI-1`) between slot-list histories and deduplicated cell records that shrinks multi-round enactments to 23%–52% of slot-list size. Together, load-time safety (`CONF-4`), `MSG-9`, `UNI-2`, and `UNI-1` complete the missing half of a conflict-free replicated data type (CRDT): each enactment's cell record forms a state-based CRDT (bounded join-semilattice) that shards horizontally by entry key and converges bit-for-bit across eventually consistent storage and read replicas, while clearly delineating the sole remaining per-role send-linearization boundary. We report the reference implementation, static verifier, conformance suite, and empirical cross-checks across 51 protocols and 5,247 peer states.

!!! note "Epistemic status"
    The metatheory in Sections 4–5 and the key-shape cutoff bounds in Section 6 rest on **manual formal proofs** in [Theory](theory/README.md) (not yet mechanically checked in a proof assistant), cross-checked against bounded executable state walks and conformance tests.

## Embedded PDF

<iframe class="charter-pdf-frame" src="charter.pdf" title="Charter and Agent Interaction Language (PDF)">
  <p>Your browser cannot display inline PDFs. <a href="charter.pdf">Open or download charter.pdf</a>.</p>
</iframe>

## Paper map

| Section | Topic | Repository references |
|---|---|---|
| §1–§2 | Motivation, BSPL/LoST background, and IOP lineage | [founding.md](founding.md), [Appendix A](specification.md#appendix-a-departures-from-bspl-and-lost) |
| §3 | Two-layer architecture, `charter.protocol/1`, and AIL syntax | [specification.md](specification.md) (Parts I–II), [src/charter/ail/](../src/charter/ail/) |
| §4 | Formal peer-model semantics, enactment isolation (`MSG-9`), safety transfer, and completion | [peer_records_proofs.md](theory/peer_records_proofs.md), [enactment_key_proofs.md](theory/enactment_key_proofs.md), [peer_completion_proofs.md](theory/peer_completion_proofs.md) |
| §5 | Canonical compact cell records (`REC-15`–`REC-22`, `UNI-1`, `ENG-2`), state-based CRDT semantics, and byte-size measurements | [compact_record_proofs.md](theory/compact_record_proofs.md), [src/charter/engine/](../src/charter/engine/) |
| §6 | Static verifier architecture, key-shape cutoffs, and refutation witnesses | [key_shapes_proofs.md](theory/key_shapes_proofs.md), [src/charter/verifier/](../src/charter/verifier/) |
| §7 | Reference implementation, 144 specification rules, 23 vector suites, and empirical cross-checks | [src/charter/](../src/charter/), [tests/](../tests/), [examples/returns-desk/](../examples/returns-desk/) |
| §8–§9 | Related work (BSPL/IOP lineage, CRDTs & CALM, session types, agent standards) and open problems | [founding.md](founding.md) |

## Citation

```bibtex
@misc{hundt2026charter,
  author       = {Hundt, Richard},
  title        = {Charter and Agent Interaction Language: Pure, Store-Free Peer
                  Enactment of Information Protocols with Canonical Cell Records
                  and Load-Time Safety Verdicts},
  year         = {2026},
  month        = dec,
  howpublished = {Preprint, Charter repository},
  url          = {https://richardhundt.github.io/charter/paper/}
}
```
