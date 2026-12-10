# Agent Interaction Language

**Agent Interaction Language (AIL)** is a protocol language for decentralized multi-agent workflows, paired with **Charter**—a content-hashed protocol document format, a static safety and completion verifier, and a pure, zero-dependency Python engine.

People, programs, language models, and services coordinate by exchanging typed messages using only their own local record, with no central coordinator, shared database, or global message ordering.

<div class="charter-grid">
  <a class="charter-card" href="guide/quickstart/">
    <span class="charter-card__label">Developer Guide</span>
    <span class="charter-card__title">Python Quickstart</span>
    <span class="charter-card__body">Compile a .charter file, attach a static verdict, enact messages across peer records, and emit JSON Schemas.</span>
  </a>
  <a class="charter-card" href="api/">
    <span class="charter-card__label">Library · Python 3.13+</span>
    <span class="charter-card__title">API Reference</span>
    <span class="charter-card__body">Auto-generated reference for charter.ail, charter.protocol, charter.engine, charter.verifier, adapters, and driver.</span>
  </a>
  <a class="charter-card" href="specification/">
    <span class="charter-card__label">RFC · Parts I &amp; II</span>
    <span class="charter-card__title">Formal Specification</span>
    <span class="charter-card__body">Normative rules for protocol documents, types, verdicts, the peer-model engine, conformance vectors, and the AIL charter grammar.</span>
  </a>
  <a class="charter-card" href="theory/">
    <span class="charter-card__label">Formal Proofs</span>
    <span class="charter-card__title">Formal Theory</span>
    <span class="charter-card__body">Proofs and counterexamples covering peer records, enactment isolation, completion, compact cell records, and verifier cutoffs.</span>
  </a>
</div>

## A minimal AIL charter

```text
roleType User

protocol Refund {
  roles { customer: User; support: Agent; }
  bindings {
    returnId: String @key;
    item: String;
    decision: String;
    label: String @private;
    rejection: String @private;
  }
  messages {
    customer -> support.RequestReturn { out returnId; out item; }
    support  -> customer.Approve      { in returnId; in item; out decision; out label; nil rejection; }
    support  -> customer.Reject       { in returnId; in item; out decision; out rejection; nil label; }
  }
}
```

See [examples/returns-desk/refund.charter](../examples/returns-desk/refund.charter) for a complete five-role workflow with shipping, escalation, and settlement.

## Install

Requires **Python 3.13+**. The `charter-protocol` package uses only the Python standard library.

```bash
pip install charter-protocol
```

For local development and running the conformance test suite (`pytest`, `jsonschema`):

```bash
pip install -e ".[test]"
```

## Compile, verify, send, and receive

```python
from charter.ail import Charters
from charter.protocol import ProtocolDocument, load
from charter.engine import Engine
from charter.verifier.verdict import verdict

# Author side: compile a charter into a protocol document and attach a verdict.
document = ProtocolDocument.from_json(Charters().documents(charter_text)["Refund"])
document = document.with_verdict(verdict(document.protocol, max_states=3000))

# Consumer side: load() refuses any document without a safe verdict.
protocol = load(document.to_json())
engine = Engine(protocol)

# Sender: evaluate and apply a move against its local record.
mine = engine.initial_record(seed)
templates = engine.enabled(mine, role)        # messages this role may send now
transaction = engine.fill(templates[0], values)
outcome = engine.decide(mine, transaction)    # accepted, duplicate, refused, malformed, or conflict
mine = engine.apply(mine, outcome)
sent = engine.sent_message(outcome)           # wire payload for your transport

# Receiver: deliver at any later time, in any order, once or more than once.
theirs = engine.initial_record(seed)
outcome = engine.receive(theirs, sent)        # accepted, duplicate, refused, malformed, or conflict
theirs = engine.apply(theirs, outcome)
engine.done(theirs)                           # True when this record satisfies completion
```

## Key concepts

- **Enactment** — A single execution of a protocol, identified by the values of its `@key` parameters. Each participating agent maintains its own local view of the enactment without a central coordinator or global message order.
- **Record** — A JSON document holding one agent's local view of an enactment: the initial `seed` plus the messages that agent has sent or received. Each parameter value is stored once even when referenced by multiple messages, so two agents with the same messages hold equal records. The engine performs no I/O and retains no state between calls.
- **Template & Transaction** — `engine.enabled(record, role)` returns **message templates** listing the messages a role can legally send next, pre-filled with known `in` bindings and naming the `out` parameters the sender must supply. `engine.fill(template, values)` builds a **transaction** ready for `engine.decide()`.
- **Verdict** — The static verifier's result under asynchronous, out-of-order message delivery. A protocol is **safe** if no enactment can produce two different values for a parameter under the same keys. For safe protocols, the verdict also reports **completion** (`proved`, `refuted`, or `not established`). `load()` refuses any protocol document whose verdict does not establish safety.

## Artifacts & specification status

| Artifact | Location | Status |
|---|---|---|
| Specification | [specification.md](specification.md) | <span class="charter-dot charter-dot--amber"></span>All sections written; several in draft |
| Model, loader, and engine | [src/charter/model/](../src/charter/model/), [src/charter/protocol/](../src/charter/protocol/), [src/charter/engine/](../src/charter/engine/) | <span class="charter-dot"></span>Built |
| AIL compiler and printer | [src/charter/ail/](../src/charter/ail/) | <span class="charter-dot"></span>Built |
| Reference verifier | [src/charter/verifier/](../src/charter/verifier/) | <span class="charter-dot"></span>Built |
| Conformance vectors | [tests/](../tests/) | <span class="charter-dot"></span>Built (language-agnostic JSON vectors) |
| Formal proofs | [theory/README.md](theory/README.md) | <span class="charter-dot"></span>Peer model, enactment isolation, compact cells &amp; verifier cutoffs |
| Adapters | [src/charter/adapters/](../src/charter/adapters/) | <span class="charter-dot"></span>Built (JSON Schema &amp; diagnostics) |
| Paper | [paper.md](paper.md) · [PDF](../paper/charter.pdf) · [LaTeX](../paper/charter.tex) | <span class="charter-dot"></span>Preprint (24 pages) |

## Non-goals

- **Not BSPL or LoST.** BSPL (Blindingly Simple Protocol Language) and LoST (Local State Transfer) are the work of Munindar Singh. AIL is a restricted subset of BSPL enacted in the LoST architectural style—local agent histories with asynchronous, out-of-order delivery. Charter adds a pure, store-free engine, caller-owned records, loader-enforced safety verdicts, and language-agnostic test vectors. Appendix A of [specification.md](specification.md) documents every departure from the original papers.
- **Not a framework.** There is no hook registry, plugin loader, or managed runtime. Application code calls pure engine functions and handles the returned data.
- **Not a platform.** There is no multi-tenancy, access control, persistence layer, or network transport. Those remain the caller's responsibility.

## License

Licensed under the Apache License, Version 2.0. See [LICENSE](../LICENSE) for the full text.
