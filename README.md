# Agent Interaction Language

[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-d97706?logo=materialformkdocs&logoColor=white)](https://richardhundt.github.io/charter/)
[![Paper](https://img.shields.io/badge/paper-PDF-2563eb?logo=adobeacrobatreader&logoColor=white)](https://richardhundt.github.io/charter/paper/)
[![PyPI](https://img.shields.io/pypi/v/charter-protocol?logo=pypi&logoColor=white)](https://pypi.org/project/charter-protocol/)
[![Tests](https://github.com/richardhundt/charter/actions/workflows/tests.yml/badge.svg)](https://github.com/richardhundt/charter/actions/workflows/tests.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-16a34a)](LICENSE)

This repository contains the specification, compiler, static verifier, and pure Python engine (`charter`) for **Agent Interaction Language (AIL)**—a protocol language for decentralized multi-agent workflows. People, programs, language models, and services coordinate by exchanging typed messages using only their own local record, with no central coordinator, shared database, or global message ordering.

- **Charter DSL → JSON protocol document** — Author readable AIL charters and compile them into self-contained, content-hashed JSON protocol documents.
- **Static safety & completion verifier** — Prove before execution that no enactment can bind two conflicting values to a parameter under the same keys, and determine whether enactments can reach completion.
- **Pure, store-free peer-model engine** — Zero-dependency Python engine (`charter`) that performs no I/O, reads no clock, and retains no state between calls; each agent evaluates valid moves from its own record.
- **Portable specification & language-agnostic test vectors** — A complete specification paired with JSON test vectors (`tests/*/vectors/`) so implementations in other languages can validate exact conformance.

**[Read the paper (PDF)](paper/charter.pdf)** · [Docs page](https://richardhundt.github.io/charter/paper/) · [LaTeX source](paper/charter.tex)

## Quick start

### A minimal AIL charter

```ail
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

See [examples/returns-desk/refund.charter](examples/returns-desk/refund.charter) for a complete five-role workflow with shipping, escalation, and settlement.

### Install

Requires **Python 3.13+**. The `charter` runtime package has zero third-party dependencies.

```bash
pip install charter-protocol
```

For local development with optional test dependencies (`pytest`, `jsonschema`):

```bash
pip install -e ".[test]"
```

### Compile, verify, send, and receive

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
- **Record** — A JSON document holding one agent's local view of an enactment: the initial `seed` (values supplied before the first message) plus the messages that agent has sent or received. Each parameter value is stored once even when referenced by multiple messages, so two agents with the same messages hold equal records. The engine performs no I/O and retains no state between calls; the caller manages storage, persistence, and message transport. Co-located roles may share a single record, in which case messages between them take effect immediately.
- **Template & Transaction** — `engine.enabled(record, role)` returns **message templates** listing the messages a role can legally send next, pre-filled with known `in` bindings and naming the `out` parameters the sender must supply. Passing those values to `engine.fill(template, values)` constructs a **transaction** ready for `engine.decide()`.
- **Verdict** — The static verifier's result for a protocol under asynchronous, out-of-order message delivery. A protocol is **safe** if no enactment can produce two different values for a parameter under the same keys. For safe protocols, the verdict also reports **completion** (`proved`, `refuted`, or `not established`)—whether every reachable state can still reach a `done` record. `load()` refuses any protocol document whose verdict does not establish safety.

## Artifacts & specification status

Version `0.2.0` provides an end-to-end draft of the specification alongside a portable Python reference implementation. Architectural decisions and peer-model design rationale are recorded in [docs/founding.md](docs/founding.md).

| Artifact | Location | Status |
|---|---|---|
| Specification | [docs/specification.md](docs/specification.md) | All sections written; several in draft (see below) |
| Model, loader, and engine | `src/charter/model/`, `src/charter/protocol/`, `src/charter/engine/` | Built |
| AIL compiler and printer | `src/charter/ail/` | Built |
| Reference verifier | `src/charter/verifier/` | Built (single reference implementation; ports do not need to re-implement it) |
| Test vectors | `tests/engine/vectors/`, `tests/wire/vectors/`, `tests/bspl/vectors/` | Built (language-agnostic JSON vectors; each engine vector covers one call) |
| Formal proofs | [docs/theory/](docs/theory/) | Formal proofs covering safety, completion, enactment isolation, and compact cell records |
| Adapters | `src/charter/adapters/` | Built: JSON Schema for enabled messages and human-readable malformed-transaction diagnostics. Planned: signing, hash chains, capsules |
| Paper | [paper/charter.pdf](paper/charter.pdf) ([LaTeX](paper/charter.tex), [docs page](https://richardhundt.github.io/charter/paper/)) | Preprint (24 pages) |

Specification status by section:

| Part | Written | Draft |
|---|---|---|
| Part I (Charter) | Sections 1–5 | Sections 6 (types & values), 7 (protocol document), 8 (verdicts, safety & completion), 9 (engine), 10 (vector format), Appendix A (departures from BSPL & LoST) |
| Part II (Agent Interaction Language) | Sections 11–13, grammar | Sections 14 (charters), 15 (compiler output) |

## Non-goals

- **Not BSPL or LoST.** BSPL (Blindingly Simple Protocol Language) and LoST (Local State Transfer) are the work of Munindar Singh. AIL is a restricted subset of BSPL enacted in the LoST architectural style—local agent histories with asynchronous, out-of-order delivery. Charter adds a pure, store-free engine, caller-owned records, loader-enforced safety verdicts, and language-agnostic test vectors. Appendix A of [docs/specification.md](docs/specification.md) documents every departure from the original papers.
- **Not a framework.** There is no hook registry, plugin loader, or managed runtime. Application code calls pure engine functions and handles the returned data.
- **Not a platform.** There is no multi-tenancy, access control, persistence layer, or network transport. Those remain the caller's responsibility.

## Repository layout

| Path | Description |
|---|---|
| `docs/specification.md` | Full Charter and AIL specification |
| `docs/founding.md` | Architecture, design rationale, prior art, and roadmap |
| `docs/theory/` | Formal proofs and problem statements for peer records, enactment isolation, completion, compact cells, and verifier cutoffs |
| `paper/` | Academic paper: LaTeX source (`charter.tex`), bibliography (`references.bib`), and compiled PDF (`charter.pdf`) |
| `src/charter/model/` | Protocol model: roles, parameters, messages, types, key integrity, canonical form, and hashing |
| `src/charter/protocol/` | Protocol document schema and verdict-checking loader |
| `src/charter/engine/` | Pure peer-model protocol engine |
| `src/charter/driver/` | Reference multi-role driver backed by a single shared record and caller-supplied role mappers |
| `src/charter/ail/` | AIL grammar, compiler, and charter printer |
| `src/charter/verifier/` | Reference safety and completion verifier |
| `src/charter/adapters/` | Optional helpers layered over the core |
| `tests/` | Test suite, conformance vectors, and charter fixtures |
| `specs/` | Additional charter specification consumed by tests |
| `examples/returns-desk/` | End-to-end returns workflow: charter, verified protocol document, and recorded enactments |
| `examples/mailroom/` | Workflow demonstrating a pure-function rule acting as a role via the driver |
| `PRINCIPLES.md` | Engineering principles and design tripwires |

## License

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE) for the full text. This license covers the entire repository—specification, source code, tests, test vectors, and documentation.
