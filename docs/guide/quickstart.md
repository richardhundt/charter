# Python Quickstart

`charter-protocol` is a pure, zero-dependency Python 3.13+ library. This guide walks through the full lifecycle of a protocol:

1. Declare a `.charter` protocol and compile it into a canonical protocol document.
2. Run the static safety and completion verifier and attach the verdict.
3. Load the verified protocol document on the consumer side.
4. Step through an enactment using peer-local records (`Engine`).
5. Generate Draft 2020-12 JSON Schemas for LLM structured outputs or browser forms (`Schemas`).
6. Format malformed-transaction diagnostics (`Diagnostics`) and automate pure role mappers (`Driver`).

## Install

```bash
pip install charter-protocol
```

`charter-protocol` depends only on the Python standard library.

## 1. Compile and verify a charter

Every protocol begins as an AIL charter string (or `.charter` file). `Charters().documents(...)` compiles each `protocol` block in the text into a canonical JSON protocol document (`head` + `body`). At that stage the document has not been verified yet, so you run `verdict(...)` from `charter.verifier.verdict` and attach the result with `ProtocolDocument.with_verdict(...)`.

```python
import json
from charter.ail import Charters
from charter.protocol import ProtocolDocument
from charter.verifier.verdict import verdict

CHARTER_SOURCE = """
roleType User

protocol Refund {
  roles {
    customer: User;
    support: Agent;
  }
  bindings {
    returnId: String @key;
    item: String;
    decision: String;
    label: String @private;
    rejection: String @private;
  }
  messages {
    customer -> support.RequestReturn {
      out returnId;
      out item;
    }
    support -> customer.Approve {
      in returnId;
      in item;
      out decision;
      out label;
      nil rejection;
    }
    support -> customer.Reject {
      in returnId;
      in item;
      out decision;
      out rejection;
      nil label;
    }
  }
}
"""

# 1. Compile AIL text into a canonical protocol document
raw_doc = Charters().documents(CHARTER_SOURCE)["Refund"]
doc = ProtocolDocument.from_json(raw_doc)

# 2. Run static safety & completion verification and attach the verdict
v = verdict(doc.protocol, max_states=3000)
verified_doc = doc.with_verdict(v)

print("Protocol hash:", verified_doc.protocol.content_hash)
print("Safe:", v["safe"])
print("Completes:", v["completes"])

# Serialize to JSON text so runtime services can load it without importing the compiler or verifier
protocol_json_text = json.dumps(verified_doc.to_json(), indent=2)
```

!!! tip "Keep verification at build time"
    `charter.protocol.load` does not import `charter.ail` or `charter.verifier`. In production services, compile and verify `.charter` files during CI or build time, commit or ship the `.protocol.json` artifacts, and call `load()` / `load_text()` at startup.

## 2. Load the verified protocol

The reference loader (`load` for dicts, `load_text` for JSON strings) validates document structure, checks the SHA-256 content hash, and **refuses any document whose verdict does not establish safety** (`CONF-4`):

```python
from charter.protocol import load_text

protocol = load_text(protocol_json_text)
```

If you want structured conformance errors instead of an exception, call `check(raw)` or `check_text(text)`. Both return `{"protocol": "accepted", ...}` or `{"protocol": "refused", "rules": [...]}`.

## 3. Enact a protocol with `Engine`

`Engine` is pure and stateless: it holds only the precomputed rule tables for one `Protocol` and performs zero I/O. Every method takes a plain JSON-serializable `record` dict and returns a new `record` or outcome dict.

Each participating role maintains its own local record (peer-model semantics). Messages are exchanged as wire-level `sent` dicts that can arrive late, out of order, or more than once.

```python
from charter.engine import Engine

engine = Engine(protocol)

# Every role starts from an empty record with the enactment's external seed (empty here)
customer_rec = engine.initial_record({})
support_rec = engine.initial_record({})

# 1. Customer checks what moves are currently enabled
customer_moves = engine.enabled(customer_rec, "customer")
assert [t["message"] for t in customer_moves] == ["RequestReturn"]

# Fill the enabled template with out-parameter values and evaluate it
tx = engine.fill(customer_moves[0], {"returnId": "RET-42", "item": "Winter coat"})
outcome = engine.decide(customer_rec, tx)
assert outcome["outcome"] == "accepted"

# Apply the accepted outcome locally and build the wire message for the receiver
customer_rec = engine.apply(customer_rec, outcome)
wire_msg = engine.sent_message(outcome)

# 2. Support receives the wire message and updates its local record
recv_outcome = engine.receive(support_rec, wire_msg)
assert recv_outcome["outcome"] == "accepted"
support_rec = engine.apply(support_rec, recv_outcome)

# 3. Support now sees two mutually exclusive moves: Approve and Reject
support_moves = engine.enabled(support_rec, "support")
assert [t["message"] for t in support_moves] == ["Approve", "Reject"]

# Support chooses Approve; step() combines decide() + apply()
approve_tx = engine.fill(
    support_moves[0],
    {"decision": "approved", "label": "DHL-99182"},
)
step = engine.step(support_rec, approve_tx)
assert step["outcome"]["outcome"] == "accepted"
support_rec = step["record"]

# After Approve binds `decision` and `label`, Reject is no longer enabled
assert engine.enabled(support_rec, "support") == []
assert engine.done(support_rec) is True

# 4. Customer receives Approve and reaches completion locally as well
customer_rec = engine.apply(
    customer_rec,
    engine.receive(customer_rec, engine.sent_message(step["outcome"])),
)
assert engine.done(customer_rec) is True
```

### Engine outcomes

`engine.decide(record, transaction)` and `engine.receive(record, sent)` never raise exceptions for protocol violations; they always return one of five structured outcomes:

| Outcome | Meaning |
|---|---|
| `"accepted"` | Valid move; pass to `engine.apply(record, outcome)` to advance the record. |
| `"duplicate"` | An identical message is already recorded; safe to treat as idempotent. |
| `"refused"` | Sender cannot send this message now (lists `reasons`: `unknown`, `already known`, `must be unknown`, `another enactment`, or `another seed`). |
| `"malformed"` | Structural or type mismatch (lists `problems` with path `at` and error code). |
| `"conflict"` | Record already binds a different value for a parameter under the same home keys. |

Exceptions (`InvalidRecord`, `InvalidTemplate`, `UnknownRole`, etc.) are raised only when caller-supplied arguments violate the engine's own API contract.

## 4. Generate JSON Schemas for LLMs and forms

`charter.adapters.schemas.Schemas` converts enabled templates from `engine.enabled(...)` into Draft 2020-12 JSON Schemas using a strict positive keyword subset compatible with constrained decoders and HTML form generators.

```python
from charter.adapters.schemas import Schemas

schemas = Schemas(protocol)
templates = engine.enabled(support_rec_before_decision, "support")

# Schema for the `out` fields of one template (ideal for a form or single tool call)
approve_out_schema = schemas.supply(templates[0])

# Combined `anyOf` schema covering every currently enabled move for this role
# (ideal for an LLM choosing which message to send and filling its values in one pass)
all_moves_schema = schemas.transaction(templates)
```

`Schemas` constrains syntactic shape. `Engine.decide` remains authoritative for key uniqueness and knowledge rules.

## 5. Format diagnostics for invalid transactions

The core engine reports `malformed` problems as language-neutral codes and JSON paths. To display human-readable sentences to users or feed error text back to an LLM actor, use `Diagnostics`:

```python
from charter.adapters.texts import Diagnostics

bad_tx = {
    "protocol": protocol.content_hash,
    "message": "RequestReturn",
    "keys": {},
    "out": {"returnId": 12345},  # wrong type (int instead of String) and missing `item`
}
outcome = engine.decide(engine.initial_record({}), bad_tx)
if outcome["outcome"] == "malformed":
    for line in Diagnostics(protocol, bad_tx, outcome).sentences():
        print("-", line)
```

## 6. Automate pure role mappers with `Driver`

For tests, simulations, or single-process pipelines, `charter.driver.Driver` wires `Engine.enabled` and `Engine.step` to role-scoped pure mapper functions. Each mapper receives only its role's enabled templates and returns a transaction (or `None` to pass):

```python
from charter.driver import Driver

def customer_mapper(templates):
    for tpl in templates:
        if tpl["message"] == "RequestReturn":
            return engine.fill(tpl, {"returnId": "RET-42", "item": "Winter coat"})
    return None

def support_mapper(templates):
    for tpl in templates:
        if tpl["message"] == "Approve":
            return engine.fill(tpl, {"decision": "approved", "label": "DHL-99182"})
    return None

driver = Driver([
    (protocol, "customer", customer_mapper),
    (protocol, "support", support_mapper),
])

final_record = engine.initial_record({})
for step in driver.run(final_record, limit=10):
    final_record = step["record"]
    print(step["outcome"]["message"], "-> done:", engine.done(final_record))
```

## Next steps

- Read the [AIL Language Guide](language.md) for parameter types, annotations, multi-round keys, and verifier diagnostics.
- Browse the [API Reference](../api/index.md) for every public module, class, and `TypedDict`.
- For production multi-agent hosting with a durable SQLite/Kafka log, LLM actors, human browser forms, and an ontology knowledge base, see [Tinderbox](https://verilon.ai/docs/tinderbox/).
