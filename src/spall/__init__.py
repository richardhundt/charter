"""Spall: a constrained protocol language, a reference verifier for it, and a
pure engine that runs it with no data store.

The top level gathers the front end (the charter compiler and printer, the
protocol document and its loader), the verifier's verdict, and the engine's
functions.  The adapters and the driver are not here: a caller that wants one
imports it by name.
"""

from spall.charter import CharterError, compile_charter, load_charter_file, to_charter
from spall.engine import apply, decide, done, enabled, fill, initial_state, step
from spall.errors import (
    InvalidValues,
    NotEnabled,
    WireError,
)
from spall.identity import canonical_form, content_hash
from spall.models import (
    MessageDefinition,
    ParameterDefinition,
    Protocol,
)
from spall.verify import verify
from spall.verdict import verdict
from spall.document import (
    load,
    load_protocol_document,
    load_protocol_file,
    protocol_document,
    protocol_from_body,
    protocol_from_document,
)

__all__ = [
    "decide",
    "apply",
    "step",
    "initial_state",
    "enabled",
    "fill",
    "done",
    "WireError",
    "NotEnabled",
    "InvalidValues",
    "Protocol",
    "MessageDefinition",
    "ParameterDefinition",
    "verify",
    "load_protocol_file",
    "load_protocol_document",
    "protocol_document",
    "load",
    "verdict",
    "protocol_from_body",
    "protocol_from_document",
    "compile_charter",
    "load_charter_file",
    "to_charter",
    "CharterError",
    "canonical_form",
    "content_hash",
]
