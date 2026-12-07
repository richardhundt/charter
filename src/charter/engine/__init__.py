"""Protocol execution engine: ``decide``, ``receive``, and ``apply`` over a single record.

An :class:`Engine` is constructed from a single protocol and precomputes its rule
tables once. It holds no record or call state: every method is a pure function of
the protocol and its arguments, with no I/O or clock access.

Example::

    engine = Engine(protocol)
    record = engine.initial_record(seed)
    templates = engine.enabled(record, role)
    result = engine.step(record, engine.fill(templates[0], values))
    engine.done(result["record"])

    sent = engine.sent_message(result["outcome"])                 # sender output
    theirs = engine.apply(theirs, engine.receive(theirs, sent))   # receiver side

Data shapes are defined as typed dictionaries in :mod:`charter.engine.types`.
Exceptions raised for invalid caller inputs are defined in
:mod:`charter.engine.errors`; exceptions indicate contract violations, never
protocol outcomes.

Records
    A record has the shape ``{"protocol": ..., "seed": {...}, "entry": {...},
    "cells": [...]}``. It represents one caller's view of a single protocol
    enactment—either one agent's sent and received messages, or the combined
    messages of multiple agents.

    * ``protocol`` is the protocol's content hash, making each record
      self-identifying wherever it is stored or transmitted.
    * ``seed`` maps each external parameter to its value, known to all roles.
    * ``entry`` maps each non-external entry key to its value once the record
      contains at least one message.
    * ``cells`` is a list of ``{"keys": {...}, "values": {...}, "messages": [...]}``
      objects, one per distinct assignment of non-entry keys. Each cell stores
      every non-external value homed at those keys under its parameter name and
      the names of messages recorded at those keys. Each value is stored once at
      its home cell regardless of how many messages reference it; sender identity
      and timestamps are not stored.

    Cells are sorted by key count ascending, then by the canonical JSON of their
    keys, and message names within a cell are sorted by name. Consequently, two
    records containing the same messages are equal regardless of arrival order.

Slots
    Rule evaluation operates on **slots** rather than cells directly. A slot
    materializes a single recorded message with all of its values:
    ``{"message": ..., "keys": {...}, "in": {...}, "out": {...}}`` (carried keys,
    read non-keys, and produced non-keys). Slots are reconstructed from cells on
    each call (:mod:`charter.engine.reading`) and preserve cell order.

    No central store is required. Each agent maintains its own record, sending via
    ``decide`` and ingesting messages via ``receive``; messages may arrive late,
    out of order, or more than once. Combining multiple agents' messages in a
    single record models instantaneous delivery between them.

Transactions and sent messages
    * A **transaction** is the sender's input: ``{"protocol": ..., "message": ...,
      "keys": {...}, "out": {...}}``. ``keys`` supplies values for keys the
      message reads; ``out`` supplies values for everything the message produces
      (minted keys and produced non-keys). Non-keys that the message only reads
      are omitted and filled in from the sender's view. Following BSPL, a minted
      key appears under ``out`` in a transaction and under ``keys`` in an
      accepted outcome and sent message.
    * A **sent message** is the wire form passed from sender to receiver:
      ``{"protocol": ..., "message": ..., "keys": {...}, "in": {...}, "out": {...}}``.
      Constructed via :meth:`Engine.sent_message` from an ``accepted`` outcome.

Protocol identity and record validation
    An engine reads the ``content_hash`` attribute precomputed on every
    :class:`~charter.model.protocol.Protocol` (:mod:`charter.model.protocol`) and
    performs no hashing itself. A record targeting a different protocol or
    violating the record schema raises :class:`InvalidRecord`, naming the broken
    rule (``REC-1``–``REC-4``; ``REC-15`` for entry keys; ``REC-16``–``REC-19``
    for cells; ``REC-20`` for missing parameter values; ``REC-21`` for orphaned
    values; ``REC-22`` for ordering). Its :meth:`~InvalidRecord.answer` method
    returns the structured refusal ``{"record": "refused", "rules": [...]}``.
    Value types inside a record are not re-validated (``REC-9``): values are
    trusted as produced by prior accepted outcomes. A transaction targeting a
    different protocol returns a ``malformed`` outcome with ``another protocol``
    as its sole problem.

Core operations
    * ``engine.decide(record, transaction)`` returns one of five outcomes:

      * ``accepted``: The message is enabled and introduces no value conflict.
        Returns ``{"outcome": "accepted", "message": ..., "keys": {...},
        "in": {...}, "out": {...}}`` with all carried keys (read and minted),
        sender-observed ``in`` non-keys, and produced ``out`` non-keys. Across
        all engine structures, ``message`` is the message name.
      * ``duplicate``: An identical message is already recorded.
      * ``refused``: The sender cannot send the message now; lists every reason.
        Transaction refusal reasons are ``unknown``, ``already known``,
        ``must be unknown``, and ``another enactment``. Sent messages add a fifth
        reason: ``another seed``.
      * ``malformed``: The transaction has structural or type errors; lists every
        problem as ``{"problem": ..., "at": [...]}``, where ``at`` is a path of
        object keys (``str``) and list indices (``int``) from the root. The five
        problem codes are ``missing``, ``not expected``, ``wrong type``,
        ``another protocol``, and ``unknown message``. Problems carry no prose;
        human-readable messages are rendered outside the engine
        (``charter.adapters.texts``).
      * ``conflict``: The record holds a different value for at least one
        parameter under its home keys. Each collision is ``{"parameter": ...,
        "message": ..., "keys": {...}}`` identifying the conflicting slot without
        exposing the conflicting values. A single-sender record will not produce
        ``conflict`` on ``decide``, but the check guards record integrity across
        arbitrary protocols and shared records.

    * ``engine.receive(record, sent)`` evaluates an incoming sent message against
      a receiver's record, returning ``malformed``, ``refused`` (for another
      enactment or seed), ``duplicate``, ``conflict``, or ``accepted``. It does
      not check sender-side knowledge rules, which are enforced by the sender's
      engine.
    * ``engine.apply(record, outcome)`` returns a new record with the message and
      its values inserted if ``outcome`` is ``accepted``, or returns ``record``
      unchanged otherwise. ``engine.step(record, transaction)`` composes
      ``decide`` followed by ``apply``.
    * ``engine.enabled(record, role)`` returns templates of messages ``role`` may
      currently send: ``{"protocol": ..., "message": ..., "keys": {...},
      "in": {...}, "supply": [...]}``. Everything except ``supply`` (minted keys
      and produced non-keys) is fixed by the record; because minted keys can take
      any fresh value, templates are returned instead of concrete transactions.
      An unknown role raises :class:`UnknownRole`, whose
      :meth:`~UnknownRole.answer` returns ``{"role": "refused", "rules": ["TPL-1"]}``.
    * ``engine.fill(template, values)`` constructs a transaction from a template
      and supplied ``out`` values, allowing role implementations to provide only
      values rather than message framing. JSON Schema generation for templates
      lives in ``charter.adapters.schemas``, outside the engine.
    * ``engine.done(record)`` evaluates whether the enactment is currently
      complete. Completion is a level predicate over bound parameters, not a
      monotonic latch: accepting subsequent messages can cause it to become false
      again. The engine emits no completion events; external consumers observe
      the level on attachment and on state transitions.

Deterministic ordering
    Every list returned by the engine has a canonical order derived solely from
    parameter/message names and record contents, never from protocol declaration
    order. Name sorting uses :func:`charter.model.names.sorted_names`:

    * ``enabled`` templates: by message name, then by key-value combinations with
      keys ordered by name (last key varying fastest) and each key's candidate
      values ordered by first appearance in the role's view.
    * ``supply`` in a template: by name.
    * ``refused`` reasons: by parameter name.
    * ``malformed`` problems: top-level member errors first, then ``keys`` names,
      then ``out`` names (missing names before unexpected names, each by name),
      then type errors under ``keys`` followed by ``out`` (each by name; struct
      fields by name).
    * ``conflict`` collisions: by slot order, then by parameter name within a slot.
    * Record slots: by cell order, then by message name within a cell.

Semantics and dependencies
    Execution rules follow LoST: a role's view comprises the seed and the rows of
    messages it has sent or received (keys, read values, and produced values), so
    an agent's record corresponds directly to its LoST history. Formal arguments
    for these rules are documented in ``docs/theory/peer_records_proofs.md`` and
    ``docs/theory/enactment_key_proofs.md`` (manual proofs, not machine-checked).

    This package depends only on the protocol model, key integrity analysis,
    type checking, value equality, canonical JSON, and name ordering. It does not
    import reference rules, published schemas, or adapters.

Modules:
    * :mod:`charter.engine.engine`: :class:`Engine` implementation.
    * :mod:`charter.engine.rules`: Precomputed per-protocol rule tables.
    * :mod:`charter.engine.reading`: Record validation and slot/view queries.
    * :mod:`charter.engine.cells`: Cell addressing, ordering, and slot insertion.
    * :mod:`charter.engine.types`: TypedDict definitions and protocol constants.
    * :mod:`charter.engine.errors`: Engine exception hierarchy.
"""

from charter.engine.engine import Engine
from charter.engine.errors import (
    EngineError,
    InvalidOutcome,
    InvalidRecord,
    InvalidSeed,
    InvalidTemplate,
    InvalidValues,
    UnknownRole,
)
from charter.engine.types import (
    ACCEPTED,
    ALREADY_KNOWN,
    ANOTHER_ENACTMENT,
    ANOTHER_PROTOCOL,
    ANOTHER_SEED,
    CONFLICT,
    DUPLICATE,
    MALFORMED,
    MISSING,
    MUST_BE_UNKNOWN,
    NOT_EXPECTED,
    OUTCOMES,
    PROBLEMS,
    REASONS,
    REFUSED,
    UNKNOWN,
    UNKNOWN_MESSAGE,
    WRONG_TYPE,
)

__all__ = [
    "ACCEPTED", "ALREADY_KNOWN", "ANOTHER_ENACTMENT", "ANOTHER_PROTOCOL", "ANOTHER_SEED", "CONFLICT", "DUPLICATE", "MALFORMED", "MISSING",
    "MUST_BE_UNKNOWN", "NOT_EXPECTED", "OUTCOMES", "PROBLEMS", "REASONS", "REFUSED", "UNKNOWN", "UNKNOWN_MESSAGE", "WRONG_TYPE",
    "Engine", "EngineError", "InvalidOutcome", "InvalidRecord", "InvalidSeed", "InvalidTemplate", "InvalidValues", "UnknownRole",
]
