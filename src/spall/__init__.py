"""Flint Wire — BSPL protocol engine for multi-agent coordination."""

from spall.charter import CharterError, compile_charter, load_charter_file, to_charter
from spall.enactment_id import enactment_id_for, parse_enactment_id
from spall.errors import (
    InvalidValues,
    MissingKey,
    NotEnabled,
    WireError,
)
from spall.identity import canonical_form, content_hash
from spall.models import (
    Ambiguous,
    EnabledMessage,
    MessageDefinition,
    NoneEnabled,
    ParameterDefinition,
    Protocol,
    Selection,
    Unique,
    Unmet,
)
from spall.verify import verify
from spall.loader import load_protocol_file

__all__ = [
    "enactment_id_for",
    "parse_enactment_id",
    "WireError",
    "NotEnabled",
    "MissingKey",
    "InvalidValues",
    "EnabledMessage",
    "Selection",
    "Unique",
    "Ambiguous",
    "NoneEnabled",
    "Unmet",
    "Protocol",
    "MessageDefinition",
    "ParameterDefinition",
    "verify",
    "load_protocol_file",
    "compile_charter",
    "load_charter_file",
    "to_charter",
    "CharterError",
    "canonical_form",
    "content_hash",
]
