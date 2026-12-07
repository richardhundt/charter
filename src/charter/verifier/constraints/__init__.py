"""Constraint-based safety and liveness verifier for covered protocols (record 0021).

Proofs reside in ``docs/theory/verifying_by_constraints_proofs.md``.
:func:`charter.verifier.search.verdicts` dispatches both safety and liveness
decisions to this package whenever a protocol is covered:

* :mod:`.machine`: protocol coverage checks, event-constraint compilation (A1),
  and reference-semantics run replay.
* :mod:`.safety`: first-conflict safety verification (A3) with possible-predecessor
  pruning.
* :mod:`.sets`: sent-set liveness verification for single-level, one-round,
  chain, and two-kind protocols (A5–A8), plus anchored completion queries.
* :mod:`.autonomy`: static certification of whether rounds (or chain
  descendants) can affect parent-level enabling.
* :mod:`.histories` and :mod:`.answers`: history-cut liveness search with round
  retirement and shared completion-query caching for uncertified single-round
  protocols.
"""
