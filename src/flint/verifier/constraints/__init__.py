"""The verifier by constraints, for the protocols it covers (record 0021).

The proofs are ``docs/theory/verifying_by_constraints_proofs.md``.
:mod:`.machine` says which protocols are covered and holds the events and
their order (A1) and the replay of a run; :mod:`.safety` decides the first
conflict (A3) with the filter by possible predecessors; :mod:`.autonomy`
says whether a round can change what the task may send.
:func:`flint.verifier.search.safety_under_lost` takes the safety verdict
from here for a covered protocol, and :mod:`flint.verifier.completion`
decides completion on one record on the machine of :mod:`.machine`.

Until 2026-11-30 the package also decided liveness under LoST (the modules
``sets``, ``histories`` and ``answers``).  No verdict of Flint used it, and
it was removed; commit ``d3a0d5e`` is the last that has it.
"""
