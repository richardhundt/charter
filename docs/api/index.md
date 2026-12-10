# Python API Reference

`charter-protocol` is organized into layered packages with strict one-way dependencies. Runtime consumers normally need only `charter.protocol` and `charter.engine` (plus optional `charter.adapters`). Authoring and build pipelines also use `charter.ail` and `charter.verifier`.

| Package | Role | Depends on |
|---|---|---|
| [`charter.ail`](ail.md) | AIL `.charter` parser, compiler, and pretty-printer (`Charters`, `Compiler`, `Printer`). | `model`, `protocol` |
| [`charter.protocol`](protocol.md) | Protocol document envelope, content-hash validation, and `CONF-4` safety-enforcing loader (`ProtocolDocument`, `load`, `load_text`, `check`). | `model` |
| [`charter.engine`](engine.md) | Pure, stateless peer-model enactment engine (`Engine`, outcomes, `TypedDict`s, errors). | `model` |
| [`charter.verifier`](verifier.md) | Static LoST safety and completion verifier (`verdict`, `completes`, `verdicts`). | `model`, `engine`, `protocol` |
| [`charter.adapters`](adapters.md) | Optional Draft 2020-12 JSON Schema generator (`Schemas`, `message_schema`, `json_schema`) and malformed-transaction prose formatter (`Diagnostics`). | `model`, `engine`, `ail` |
| [`charter.driver`](driver.md) | Minimal transducer driver wiring `Engine` to pure role mapper functions (`Driver`). | `model`, `engine` |
| [`charter.model`](model.md) | Immutable protocol model, type checker, canonical JSON serialization, and value normalization (`Protocol`, `ParamType`, `RuleBroken`). | Standard library only |

## Quick import cheat sheet

```python
# Authoring & verification (build / CI time)
from charter.ail import Charters, Printer, CharterError
from charter.protocol import ProtocolDocument
from charter.verifier.verdict import verdict

# Runtime execution (production services)
from charter.protocol import load, load_text, check, check_text
from charter.engine import Engine, EngineError, InvalidRecord, UnknownRole

# Optional adapters & pure driver
from charter.adapters.schemas import Schemas
from charter.adapters.json_schema import json_schema, message_schema
from charter.adapters.texts import Diagnostics
from charter.driver import Driver
```
