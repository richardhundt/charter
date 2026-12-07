# Returns desk

The first workflow run through Charter end to end: a return of goods, from the customer's request to a refund or a rejection. Ported on 2026-11-25 from the Charter platform's example of the same name (`examples/returns-desk` at Charter `0e5660f7`).

```bash
python examples/returns-desk/build.py     # the author's side: charter -> verified protocol document
python examples/returns-desk/walk.py      # the consumer's side: load the document, replay the runs
python examples/returns-desk/mappers.py   # the same protocol run by a driver and five mappers
```

## What is here

| File | What | Made by |
|---|---|---|
| `refund.charter` | the protocol: five roles, nine messages, two exclusive choices | copied from the platform, with three things declared: the two role types it uses, the amount's places, and what `Approve` and `Reject` read |
| `refund.protocol.json` | the protocol document: the hashed body, and a head holding the verifier's verdict | `build.py --write` |
| `runs/*.json` | three returns, step by step, with what the engine answers at each step and the record at the end | written for this port; see below |
| `build.py` | compiles the charter, verifies it, writes the document | |
| `walk.py` | loads the document and replays the runs, using the loader and the engine only | |
| `mappers.py` | a mapper for each of the five roles, run by the driver from an empty record to done | |

## The two sides

**The author** runs the verifier once. The verdict for this protocol:

```json
{ "protocol": "sha256:f89ec092…", "verifier": "charter-reference/0.1", "budget": 3000,
  "safe": { "shown": true, "by": ["transfer"] },
  "completes": { "verdict": "proved", "by": ["one enactment"] } }
```

**A consumer** never runs the verifier. It hands the document to the loader, which refuses it unless a verdict about that exact body shows it safe. After that there are four questions it can put to the engine, each a pure function of what it is handed:

| Question | Call |
|---|---|
| What may this role send now, and what must it supply? | `enabled(protocol, record, role)` |
| Is this transaction accepted, and if not, why? | `decide(protocol, record, transaction)` |
| What is the record after that outcome? | `apply(record, outcome)` |
| Is the return settled? | `done(protocol, record)` |

## Filling a role

What the engine answers for a role is a list of message templates. A template names its protocol, and its message, keys and read values are fixed by the record; `supply` names what the sender writes. For support, after Alice's request:

```json
{ "protocol": "sha256:f89ec092…", "message": "Approve", "keys": { "returnId": "R-5521" },
  "in": { "item": "Trail Runner shoes, size 44", "reason": "A full size too small" },
  "supply": ["decision", "label"] }
```

`fill(template, values)` makes the transaction: the template's protocol, message and keys as they are, and the values as `out`.

```json
{ "protocol": "sha256:f89ec092…", "message": "Approve", "keys": { "returnId": "R-5521" },
  "out": { "decision": "approved", "label": "DHL-RET-0001" } }
```

So the code that fills a role writes values and no structure. Its whole contract with the engine:

```python
templates = charter.engine.enabled(protocol, record, role)            # what may I send?
template = ...                                              # pick one
result = charter.engine.step(protocol, record, charter.engine.fill(template, values))
record = result["record"]                                   # the next record, built whole by the engine
```

A record names its protocol too, so each record in a run says by itself which protocol it is of: `{ "protocol", "seed", "entry", "cells" }`. `entry` has the id of the return. A cell has each value of the return once, under the name of its parameter, and the names of the messages that were accepted. This protocol has one key, so a record of it has one cell.

The engine writes no JSON Schema. The schemas adapter (`charter.adapters.schemas`), a convenience beside the engine, writes a template as one, from the protocol and the template alone:

| Who fills the role | Adapter function | How |
|---|---|---|
| A person at a form | `supply_schema(protocol, template)` | the fixed parts and the `in` values as disabled fields; one input for each member of the schema, typed by it; what is entered is validated against it |
| A model | `transaction_schema(protocol, templates)` | one constrained decode against an `anyOf` with one alternative for each template, its protocol, message and keys as constants. The decoded document is the transaction; nothing the message reads is copied back |

The customer's opening request mints the return's id, so `returnId` is one of the names to supply and sits under `out` in the transaction. A schema cannot say that the id must be new: a used one passes the schema and the engine refuses it.

## The runs

| Run | Path taken | Where the values come from |
|---|---|---|
| `alice-approved-refunded` | request, approve, ship, receive, refund, refunded | the scripted run in the platform's README |
| `bram-approved-escalated` | request, approve, ship, receive, escalate, authorize, refunded | the request from the platform's email; the rest written here |
| `chen-rejected` | request, reject | the request from the platform's email; the rejection written here |

Each run also holds steps that are not accepted, with a note saying what they show: a refund before the carrier's receipt, a refund after an escalation, a refund by payments before finance has authorized it, a second refund, an approval after a rejection, a request with a value missing, a second return on the same line.

A step in a run file:

```json
{ "role": "support",
  "transaction": { "protocol": "sha256:f89ec092…", "message": "Refund", "keys": { "returnId": "R-5521" }, "out": { "amount": "89.90" } },
  "offered": false,
  "outcome": { "outcome": "refused", "reasons": [ { "parameter": "receivedAt", "reason": "unknown" } ] },
  "done": false }
```

`role`, `transaction` and `note` were written by hand. `offered`, `outcome`, `done` and the final `record` were recorded from the engine and then read against the charter. The form of these files is this example's own; it is not the form of the specification's test vectors, which is not decided.

## What the platform's example has that is not here

The platform's returns desk is a tenant of that platform. Charter is the part of it that says which message may follow which. The rest is a caller's:

| In the platform's example | In Charter |
|---|---|
| The charter | here, with the role types declared, the type of `amount`, and what `Approve` and `Reject` read |
| Whether the protocol is safe and completes | the verdict in the document's head |
| What a role may send next (the agent's choice among `Approve` and `Reject`) | `enabled`; as a schema for a form or one constrained decode, the schemas adapter |
| Accepting or refusing a message | `decide` |
| The enactment's record | the record: the protocol's hash, the seed, the id of the return, and one cell with each value once and the name of each accepted message |
| The model provider, the agent's prompt, the stub that answers for the model | outside: whoever fills a role decides what to send |
| Who may send as which role | outside: a transaction does not say who sent it |
| The data store, the ontology, the pipeline that reads the emails, grounding | outside |
| The trail, with the model and prompt hash on each transaction | outside: an envelope around the transaction |

## What the port showed

1. **The charter came across word for word.** The only addition needed was `roleType User` and `roleType Service`: in Charter `Agent` is the one built-in role type. One line was then changed by choice (Richard, 2026-11-25: "Yes, declare it"): `amount` is `Decimal(12, 2)` where Charter has `Decimal`.
2. **One line holds one return.** A second `RequestReturn` on a line that has one is refused. Three returns are three states.
3. **Values are kept in a normal form.** As first ported, with the platform's plain `Decimal`, an amount given as `"89.90"` was kept as `"89.9"`, and declaring digits did not change that. It was decided the same day that a decimal with declared places is kept with exactly those places, and this charter now declares them: `"89.90"` stays `"89.90"`, and `"134.5"` is kept as `"134.50"`. A time is kept as the same instant in UTC, with microseconds.
4. **A role is offered only what it can know.** After `Escalate`, payments has no message template: it has seen no message of this return. After `Authorize` it has one for `Refunded`, with the amount it will read.
5. **A message template shows its sender only what the message declares it reads.** With the platform's charter, support's templates for `Approve` and `Reject` carried nothing of the item or the reason: the charter did not say those messages read them, because the platform's agents read the role's whole history. Decided the same day (Richard: "Yes, declare them"): both messages now declare `in item; in reason;`, and the templates carry both. The verdict is unchanged.
6. **What a message reads is also told to its receiver.** An `in` value travels with the message. `Approve` and `Reject` go to the customer, who wrote the item and the reason, so declaring them tells nobody anything new. `Refund` goes to payments and `Escalate` to finance: declaring the item there would tell them the item, which they are not told today. Those two are left as they are.
7. **Lists in the engine's answers follow the protocol it was handed.** A protocol read from its document has its parameters in the document's order (sorted by name), not the charter's, so a template's `supply` reads `["settlement", "transactionId"]` here. Whether such lists are compared in order or as sets is for the specification.
