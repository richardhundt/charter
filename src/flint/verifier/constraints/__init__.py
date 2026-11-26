"""The verifier by constraints, for the protocols it covers (record 0021).

The proofs are ``docs/theory/verifying_by_constraints_proofs.md``.
:mod:`.machine` says which protocols are covered and holds the events and
their order (A1) and the replay of a run; :mod:`.safety` decides the first
conflict (A3) with the filter by possible predecessors; :mod:`.sets` decides
liveness by the sets of sent messages, for one key level and from one round
(A5 to A8), and answers a question of completion from a fixed history;
:mod:`.autonomy` says whether a round can change what the task may send;
:mod:`.histories` decides liveness by the walk over send and receive
histories where it cannot tell, with :mod:`.answers` saying what a round can
still teach the task and sharing the answers of bases that cannot be told
apart.  :func:`flint.verifier.search.verdicts` takes both verdicts from here for
a covered protocol.  The Rust plane has the same package
(``flint_wire::constraints``).
"""
