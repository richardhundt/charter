"""Explicit-state LoST model checker and top-level safety/liveness verdict dispatcher.

Explores asynchronous protocol executions (with messages in flight) strictly
according to the per-role history rules in :mod:`charter.verifier.history`
(records 0014–0016), using :func:`~charter.verifier.history.enabled_candidates`
and :func:`~charter.verifier.history.insert` directly. :func:`verdicts` decides
both safety and liveness using bounds from :func:`charter.verifier.rounds.rounds`,
dispatching covered protocols to :mod:`charter.verifier.constraints` (record
0021) and falling back to :func:`search` otherwise. Conformance vectors live in
``tests/wire/vectors/search.json``, ``tests/wire/vectors/safety.json``, and
``tests/wire/vectors/liveness.json``. Rule numbers refer to the 0.4 draft
(``docs/agent-protocol-language-spec-v0.4-draft.md``); "the study" refers to
``docs/theory/how_many_siblings_are_enough.md``.

State representation:
    A state pairs each role's history (set of message instances) with the set
    of in-flight instances (each implicitly addressed to its message's
    receiver). States with identical sets are merged regardless of path. All
    roles share immutable initial knowledge containing every ``@external``
    parameter bound to ``synthetic_value(type, name, 0)`` (R-13.2-1, R-13.2-2),
    with nothing initially in flight.

Transitions (evaluated per state in order):
    * *Send*: for each role in protocol order and each candidate from
      ``enabled_candidates``, supplies synthetic ``out`` values, inserts into
      the sender's history, and places the instance in flight (R-13.3-1).
      Duplicate sends already in the sender's history are skipped (LoST
      Algorithm 3 lines 17–20, Algorithm 1 line 5; R-10.7-2, R-11.7-1).
      Refused insertions emit nothing (R-13.3-1).
    * *Receive*: delivers each in-flight instance (in first-interned order) to
      its receiver's history and removes it from flight (R-13.4-1, R-13.4-2,
      R-13.7-1). Refused receipts are dropped without modifying the receiver's
      history (R-13.4-4).

Deterministic synthetic values:
    * Non-key ``out`` parameter: ``synthetic_value(type, p, i)`` where ``i`` is
      the message's ordinal index among producers of ``p``.
    * Minted key: ``synthetic_value(type, k, n)`` using the smallest ``n``
      unused by any state instance agreeing on the message's parent keys
      (R-11.2-1, R-14.3-1). Finite keys with no remaining values under their
      parent cannot be minted.
    * Single enactment: entry keys (minted without input keys, section 11.6)
      take at most one value; nested keys take at most ``rounds`` values per
      parent binding (messages throttled by ``rounds`` are recorded in
      :attr:`Outcome.held_back`).

Symmetry reduction (``reduced=True``):
    For ``Basis.PROVED`` protocols with a single nested (*inner*) key (multi-key
    chains use constraints, record 0024), states differing only by a permutation
    of round key values are equivalent (the study, "Are rounds
    interchangeable?"). Each round is summarized by its per-role and in-flight
    sorted instance codes (message index + synthetic-value ordinals for
    non-inner parameters); rounds are relabeled by ascending shape into a
    canonical state, and per-step renamings are recorded so witness traces
    reconstruct consistent chronological round names.

Safety checks:
    * Duplicate non-key production (R-17A-1; the study, "Words used"): a send
      binding non-key ``p`` ``out`` conflicts if any stored instance (including
      initial knowledge) already carries ``p`` under the same home keys
      (R-11.5-1, R-11.5-2), regardless of value equality.
    * Dual-role key minting (R-17A-8, record 0018): before assigning fresh key
      values (including for throttled or exhausted sends), checks every
      enabled minting candidate against instances of other roles minting the
      same key ``k``; if substituting the other instance's minted key values
      yields an enabled coincidence candidate for the sender, reports a minting
      conflict.

    Paths do not expand past a conflict; the first conflict breadth-first is
    reported while all conflict-free paths are explored exhaustively up to
    ``max_states``. Any refusal prior to a conflict contradicts draft safety
    assumptions (paragraphs after R-13.3-1 and R-13.4-5) and is recorded in
    :attr:`Outcome.refusals`.

Liveness graph (``graph=True``):
    Records all transition edges and per-state flags (done per R-9.10-4,
    limited by round cap, idle, and round count). On completion, classifies
    states via backward reachability (:class:`Graph`):

    * *good*: can reach a done state in zero or more steps (R-17A-3).
    * *open*: can reach a limited state (unexplored beyond the round cap).
    * *exact failure*: non-initial state that is neither good nor open; because
      the state graph is acyclic, an exact failure guarantees a reachable
      *stuck* (R-9.10-3) idle state with no successor (:attr:`Graph.exact`).
    * *failure through the bound* (proved basis): non-initial, non-good state
      with ``k`` rounds satisfying ``max(1, k) + D <= rounds`` (the study,
      "Liveness: the bound, proved", Claim B).

    The initial state is never treated as a liveness failure. :func:`search`
    returns raw exploration data without issuing verdicts; :func:`verdicts`
    applies the verdict rules (R-17A-5, R-17A-6).
"""

from __future__ import annotations

from array import array
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

from charter.verifier.history import (
    INITIAL,
    Candidate,
    History,
    Instance,
    Refusal,
    Refused,
    enabled_candidates,
    enactments,
    insert,
    is_done,
    is_enabled,
    never_together,
    unbound_parameters,
    unextended,
)
from charter.model.identity import canonical_json
from charter.model.models import Adornment, ParamType
from charter.model.protocol import Protocol
from charter.verifier.rounds import Basis, Broken, KeyCount, Rounds, round_keys
from charter.verifier.rounds import rounds as number_of_rounds
from charter.verifier.runs import (
    Conflict as Conflict,
    Move as Move,
    Step as Step,
    Unbound as Unbound,
    Witness as Witness,
)
from charter.verifier.constraints.autonomy import certificate, disturbance
from charter.verifier.constraints.histories import liveness as by_histories
from charter.verifier.constraints.machine import Covered, coverage
from charter.verifier.constraints.safety import safety as by_constraints, series
from charter.verifier.constraints.sets import chain_liveness, degrees, one_child, one_enactment, one_round
from charter.verifier.synthetic import domain_size, synthetic_value


@dataclass(frozen=True)
class RefusedStep:
    """History-store refusal encountered on a conflict-free trace.

    Attributes:
        step: Refused send or receive step.
        role: Role whose store rejected ``step``.
        code: Refusal reason code.
        detail: Conflicting message, parameter, or relation name.
        run: Trace prefix leading up to ``step``.
    """

    step: Step
    role: str
    code: Refusal
    detail: str
    run: tuple[Step, ...]


@dataclass(frozen=True)
class Graph:
    """Liveness classification of every state in a completed search.

    Counts reflect symmetry equivalence classes under round renaming (matching
    :attr:`Outcome.classes`).

    Attributes:
        done: Number of done state classes.
        good: Number of state classes that can reach a done state.
        limited: Number of state classes where a send was throttled by the round limit.
        open: Number of state classes that can reach a limited state.
        not_good: Tuple indexed by round count ``k`` giving non-good non-initial
            state classes (all counted at index 0 for non-proved bases).
        edges: Total transitions recorded in the state graph.
        exact: First stuck state witness in BFS order if an exact failure exists.
        bound: First bound-based liveness failure witness (proved basis only).
    """

    done: int
    good: int
    limited: int
    open: int
    not_good: tuple[int, ...]
    """Non-good non-initial state class counts indexed by round count ``k``."""
    edges: int
    """Total directed transitions recorded."""
    exact: Witness | None
    """First stuck exact-failure witness in BFS order, or ``None``."""
    bound: Witness | None
    """First bound-based failure witness in BFS order (proved basis), or ``None``."""


@dataclass(frozen=True)
class Outcome:
    """Raw output of a single bounded LoST state-space search (:func:`search`).

    Does not assign safety or liveness verdicts; see :func:`verdicts`.

    Attributes:
        conflict: First safety conflict found breadth-first, or ``None``.
        finished: ``True`` if the reachable state space finished within ``max_states``.
        held_back: Message names throttled by the round cap on at least one path
            (excludes sends prevented by finite key exhaustion).
        states: Total states explored, including the initial state.
        classes: Distinct symmetry classes under round renaming (equals ``states``
            if ``reduced=True`` or the basis is not proved).
        sent: Message names sent on at least one path (including conflicting sends).
        refusals: Conflict-free store refusals encountered in discovery order.
        graph: Liveness :class:`Graph` if ``graph=True`` and ``finished=True``, else ``None``.
    """

    conflict: Conflict | None
    """First conflict found breadth-first, or ``None``."""
    finished: bool
    """Whether exploration finished without hitting ``max_states``."""
    held_back: frozenset[str]
    """Messages throttled by the round limit on some path."""
    states: int
    """Total states explored (including the initial state)."""
    classes: int
    """Distinct state classes under round renaming."""
    sent: frozenset[str]
    """Messages sent on at least one path (including conflicting sends)."""
    refusals: tuple[RefusedStep, ...]
    """Conflict-free store refusals in discovery order."""
    graph: Graph | None
    """Liveness graph analysis if requested and finished, else ``None``."""


_State = tuple[tuple[frozenset[int], ...], frozenset[int]]


def search(protocol: Protocol, *, rounds: int, max_states: int, reduced: bool, graph: bool = False) -> Outcome:
    """Run bounded BFS over one enactment of ``protocol`` under LoST semantics.

    Args:
        protocol: Protocol definition to explore.
        rounds: Maximum minted values per parent binding for each nested key (>= 1).
        max_states: Maximum distinct states to store before aborting (>= 1).
        reduced: If ``True`` and ``protocol`` has a proved single-round-key
            basis, merge states equivalent under round renaming.
        graph: If ``True``, record transitions and compute liveness :class:`Graph`.

    Returns:
        An :class:`Outcome` summarizing conflicts, exploration counts, refusals,
        and optional liveness graph.

    Raises:
        ValueError: If ``rounds < 1`` or ``max_states < 1``.
    """
    if rounds < 1:
        raise ValueError(f"rounds must be at least 1, not {rounds}")
    if max_states < 1:
        raise ValueError(f"max_states must be at least 1, not {max_states}")
    return _Search(protocol, rounds, max_states, reduced, graph).run()


def _freeze(v: Any) -> Any:
    if isinstance(v, dict):
        return tuple(sorted((k, _freeze(x)) for k, x in v.items()))
    if isinstance(v, list):
        return tuple(_freeze(x) for x in v)
    return v


class _Search:
    protocol: Protocol
    rounds: int
    max_states: int
    reduced: bool
    roles: list[str]
    keys: frozenset[str]
    types: dict[str, ParamType]
    receiver: dict[str, int]
    taken: dict[str, list[str]]
    sender: dict[str, str]
    place: dict[tuple[str, str], int]
    producers: dict[str, int]
    minters: dict[str, frozenset[str]]
    initial: dict[str, Any]
    inner: str | None
    count: int | None
    messages: dict[str, int]
    instances: list[Instance]
    ids: dict[Any, int]
    round: list[int | None]
    code: list[tuple[int, ...]]
    moved: dict[tuple[int, int], int]
    states: dict[_State, int]
    order: list[_State]
    came_from: list[tuple[int, Step, tuple[int, ...] | None] | None]
    conflict: Conflict | None
    held_back: set[str]
    sent: set[str]
    refusals: list[RefusedStep]
    graph: bool
    targets: array[int]
    offsets: array[int]
    done: bytearray
    limited: bytearray
    idle: bytearray
    rounds_of: list[int]
    kept_back: bool

    def __init__(self, protocol: Protocol, rounds: int, max_states: int, reduced: bool, graph: bool) -> None:
        self.protocol = protocol
        self.rounds = rounds
        self.max_states = max_states
        self.reduced = reduced
        self.roles = [r.name for r in protocol.roles]
        self.keys = frozenset(p.name for p in protocol.key_parameters())
        self.types = {p.name: p.type for p in protocol.parameters}
        self.receiver = {m.name: self.roles.index(m.receiver) for m in protocol.messages}
        self.taken = {
            m.name: [mp.name for mp in m.parameters if mp.adornment is Adornment.IN and mp.name in self.keys]
            for m in protocol.messages
        }
        self.sender = {m.name: m.sender for m in protocol.messages}
        self.place = {}
        self.producers = {}
        self.minters = {}
        for p in protocol.parameters:
            producers = [
                m.name for m in protocol.messages
                if any(mp.name == p.name and mp.adornment is Adornment.OUT for mp in m.parameters)
            ]
            self.producers[p.name] = len(producers)
            for i, name in enumerate(producers):
                self.place[(p.name, name)] = i
            if p.name in self.keys and len({self.sender[m] for m in producers}) > 1:
                self.minters[p.name] = frozenset(producers)
        self.initial = {
            p.name: synthetic_value(p.type, p.name, 0)
            for p in protocol.parameters if p.external
        }
        number = number_of_rounds(protocol)
        one = number.basis is Basis.PROVED and len(number.keys) == 1
        self.inner = number.keys[0].key if one else None
        self.count = number.keys[0].count if one else None
        self.messages = {m.name: i for i, m in enumerate(protocol.messages)}
        self.instances = []
        self.ids = {}
        self.round = []
        self.code = []
        self.moved = {}
        self.states = {}
        self.order = []
        self.came_from = []
        self.conflict = None
        self.held_back = set()
        self.sent = set()
        self.refusals = []
        # CSR adjacency list for liveness graph: successors of state i are targets[offsets[i]:offsets[i + 1]].
        self.graph = graph
        self.targets = array("q")
        self.offsets = array("q", [0])
        self.done = bytearray()
        self.limited = bytearray()
        self.idle = bytearray()
        self.rounds_of = []
        self.kept_back = False

    def run(self) -> Outcome:
        start: _State = (tuple(frozenset() for _ in self.roles), frozenset())
        self.states[start] = 0
        self.order.append(start)
        self.came_from.append(None)
        queue = deque([0])
        finished = True
        while queue and finished:
            i = queue.popleft()
            for step, state in self._successors(i):
                renamed: tuple[int, ...] | None = None
                if self.reduced and self.inner is not None:
                    state, renamed = self._canonical(state)
                j = self.states.get(state)
                if j is None:
                    if len(self.order) >= self.max_states:
                        finished = False
                        break
                    j = len(self.order)
                    self.states[state] = j
                    self.order.append(state)
                    self.came_from.append((i, step, renamed))
                    queue.append(j)
                if self.graph:
                    self.targets.append(j)
            else:
                if self.graph:
                    self.offsets.append(len(self.targets))
        classes = len(self.order)
        canon: list[_State] | None = None
        if not self.reduced and self.inner is not None:
            canon = [self._canonical(s)[0] for s in list(self.order)]
            classes = len(set(canon))
        return Outcome(
            conflict=self.conflict,
            finished=finished,
            held_back=frozenset(self.held_back),
            states=len(self.order),
            classes=classes,
            sent=frozenset(self.sent),
            refusals=tuple(self.refusals),
            graph=self._judge(canon) if self.graph and finished else None,
        )

    # -- liveness graph analysis ----------------------------------------------

    @staticmethod
    def _classes(flags: bytearray | list[bool], canon: list[_State] | None) -> int:
        """Count flagged states (or distinct canonical equivalence classes when ``canon`` is provided)."""
        if canon is None:
            return sum(1 for flag in flags if flag)
        return len({canon[i] for i in range(len(flags)) if flags[i]})

    def _judge(self, canon: list[_State] | None) -> Graph:
        """Classify all states in the completed state graph for liveness."""
        n = len(self.order)
        if len(self.offsets) != n + 1:
            raise RuntimeError(f"{len(self.offsets) - 1} of {n} states expanded in a finished search")
        before = self._predecessors()
        good = self._back(self.done, before)
        opened = self._back(self.limited, before)

        not_good: list[set[int]] = []
        for i in range(1, n):  # Initial state (0) is never a liveness failure.
            if not good[i]:
                while len(not_good) <= self.rounds_of[i]:
                    not_good.append(set())
                not_good[self.rounds_of[i]].add(i)
        if canon is not None:
            counts = tuple(len({canon[i] for i in s}) for s in not_good)
        else:
            counts = tuple(len(s) for s in not_good)
        failing = [i for i in range(1, n) if not good[i] and not opened[i]]
        exact: Witness | None = None
        if failing:
            stuck = next(
                (i for i in failing if self.idle[i] and self.offsets[i] == self.offsets[i + 1]), None
            )
            if stuck is None:
                raise RuntimeError(f"an exact failure at state {failing[0]} and no stuck state after it")
            exact = self._witness(stuck, stuck=True)
        bound: Witness | None = None
        if self.count is not None:
            d = self.count
            first = next(
                (i for i in range(1, n) if not good[i] and max(1, self.rounds_of[i]) + d <= self.rounds), None
            )
            if first is not None:
                bound = self._witness(first, stuck=False)
        return Graph(
            done=self._classes(self.done, canon),
            good=self._classes(good, canon),
            limited=self._classes(self.limited, canon),
            open=self._classes(opened, canon),
            not_good=counts,
            edges=len(self.targets),
            exact=exact,
            bound=bound,
        )

    def _predecessors(self) -> tuple[array[int], array[int]]:
        """Transpose the CSR edge list so predecessors of ``j`` are ``sources[starts[j]:starts[j + 1]]``."""
        n = len(self.order)
        starts = array("q", bytes(8 * (n + 1)))
        for t in self.targets:
            starts[t + 1] += 1
        for j in range(n):
            starts[j + 1] += starts[j]
        at = array("q", starts[:n])
        sources = array("q", bytes(8 * len(self.targets)))
        for i in range(n):
            for e in range(self.offsets[i], self.offsets[i + 1]):
                t = self.targets[e]
                sources[at[t]] = i
                at[t] += 1
        return starts, sources

    def _back(self, seeds: bytearray, before: tuple[array[int], array[int]]) -> bytearray:
        """Compute backward reachability from ``seeds`` over the transposed edge list ``before``."""
        starts, sources = before
        reached = bytearray(seeds)
        todo = [i for i, s in enumerate(seeds) if s]
        while todo:
            j = todo.pop()
            for e in range(starts[j], starts[j + 1]):
                i = sources[e]
                if not reached[i]:
                    reached[i] = 1
                    todo.append(i)
        return reached

    def _histories(self, held: tuple[frozenset[int], ...]) -> dict[str, History]:
        """Build a role-sorted history vector for a state's held instance sets."""
        return {
            role: History(tuple(self.instances[j] for j in sorted(h)), self.initial)
            for role, h in sorted(zip(self.roles, held, strict=True))
        }

    def _witness(self, i: int, *, stuck: bool) -> Witness:
        run, names = self._run_to(i)
        histories = self._histories(self.order[i][0])
        unbound = tuple(
            Unbound(self._named(e, names), tuple(missing))
            for e in enactments(self.protocol, histories)
            if (missing := unbound_parameters(self.protocol, histories, e))
        )
        return Witness(
            run=run,
            stuck=stuck,
            rounds=(self.rounds_of[i],) if self.inner is not None else None,
            unbound=unbound,
            unextended=tuple(self._named(b, names) for b in unextended(self.protocol, histories)),
        )

    # -- symmetry reduction by round renaming ---------------------------------

    def _round_value(self, n: int) -> Any:
        assert self.inner is not None
        return synthetic_value(self.types[self.inner], self.inner, n)

    def _round_of(self, value: Any) -> int:
        """Return the synthetic ordinal ``0 .. rounds-1`` corresponding to inner-key ``value``."""
        frozen = _freeze(value)
        for n in range(self.rounds):
            if _freeze(self._round_value(n)) == frozen:
                return n
        raise ValueError(f"{self.inner} = {value!r} is none of its first {self.rounds} values")

    def _code(self, t: Instance) -> tuple[int, ...]:
        """Compute the symmetry-invariant integer tuple encoding instance ``t`` (omitting the inner key)."""
        m = self.protocol.messages[self.messages[t.message]]
        code = [self.messages[t.message]]
        for mp in m.parameters:
            p = mp.name
            if p == self.inner or p not in t.values:
                continue
            frozen = _freeze(t.values[p])
            n = next(
                (n for n in range(max(1, self.producers[p])) if _freeze(synthetic_value(self.types[p], p, n)) == frozen),
                None,
            )
            if n is None:
                raise ValueError(f"{t.message}: {p} = {t.values[p]!r} is no value the search supplies")
            code.append(n)
        return tuple(code)

    def _canonical(self, state: _State) -> tuple[_State, tuple[int, ...] | None]:
        """Canonicalize ``state`` by sorting rounds by ascending shape, returning ``(canonical_state, renaming)``."""
        held, flight = state
        used = {self.round[n] for h in held for n in h} - {None}
        if len(used) < 2:
            return state, None
        count = len(used)
        if used != set(range(count)):
            raise ValueError(f"the rounds held are not the first {count} values of {self.inner}")

        shapes = [self._shape(x, state) for x in range(count)]
        order = sorted(range(count), key=shapes.__getitem__)
        renaming = [0] * count
        for new, old in enumerate(order):
            renaming[old] = new
        if renaming == list(range(count)):
            return state, None
        rename = {n: self._move(n, renaming) for h in held for n in sorted(h)}
        after = tuple(frozenset(rename[n] for n in h) for h in held)
        return (after, frozenset(rename[n] for n in flight)), tuple(renaming)

    def _shape(self, x: int, state: _State) -> tuple[tuple[tuple[int, ...], ...], ...]:
        """Compute the comparison key for round ``x`` across all roles and in-flight instances."""
        held, flight = state
        per_role = tuple(tuple(sorted(self.code[n] for n in h if self.round[n] == x)) for h in held)
        return (*per_role, tuple(sorted(self.code[n] for n in flight if self.round[n] == x)))

    def _move(self, n: int, renaming: list[int]) -> int:
        """Return the interned ID of instance ``n`` with its inner key relabeled via ``renaming``."""
        x = self.round[n]
        if x is None or renaming[x] == x:
            return n
        found = self.moved.get((n, renaming[x]))
        if found is None:
            t = self.instances[n]
            assert self.inner is not None
            found = self._intern(Instance(t.message, {**t.values, self.inner: self._round_value(renaming[x])}))
            self.moved[(n, renaming[x])] = found
        return found

    def _named(self, values: Mapping[str, Any], names: list[int]) -> dict[str, Any]:
        """Translate inner-key values in ``values`` from canonical indices back to chronological trace names."""
        out = dict(values)
        if self.inner is not None and self.inner in out:
            x = self._round_of(out[self.inner])
            out[self.inner] = self._round_value(names[x] if x < len(names) else x)
        return out

    def _run_to(self, i: int) -> tuple[tuple[Step, ...], list[int]]:
        """Reconstruct the chronological trace to state ``i`` and the final canonical-to-trace round mapping."""
        links: list[tuple[Step, tuple[int, ...] | None]] = []
        link = self.came_from[i]
        while link is not None:
            i, step, renaming = link
            links.append((step, renaming))
            link = self.came_from[i]
        names: list[int] = []
        steps: list[Step] = []
        for step, renaming in reversed(links):
            steps.append(Step(step.move, step.message, self._named(step.keys, names)))
            if renaming is not None:
                before = [0] * len(renaming)
                for old, new in enumerate(renaming):
                    before[new] = old
                names = [names[x] if x < len(names) else x for x in before]
        return tuple(steps), names

    # -- transition generation ------------------------------------------------

    def _intern(self, t: Instance) -> int:
        key = (t.message, _freeze(dict(t.values)))
        found = self.ids.get(key)
        if found is None:
            found = len(self.instances)
            self.ids[key] = found
            self.instances.append(t)
            if self.inner is not None:
                carries = self.inner in t.values
                self.round.append(self._round_of(t.values[self.inner]) if carries else None)
                self.code.append(self._code(t) if carries else ())
        return found

    def _step(self, move: Move, t: Instance) -> Step:
        return Step(move, t.message, {k: v for k, v in t.values.items() if k in self.keys})

    def _successors(self, i: int) -> list[tuple[Step, _State]]:
        held, flight = self.order[i]
        histories = [History(tuple(self.instances[j] for j in sorted(h)), self.initial) for h in held]
        found: list[tuple[Step, _State]] = []
        self.kept_back = False
        for r, role in enumerate(self.roles):
            for c in enabled_candidates(self.protocol, histories[r], role):
                minted = self._minted(c, role, histories)
                if minted is not None:
                    self.sent.add(c.message)
                    if self.conflict is None:
                        key, first, second = minted
                        home = {k: c.inputs[k] for k in self.taken[c.message]}
                        self._report(i, key, home, first, second, role)
                    continue
                values = self._values(c, held)
                if values is None:
                    continue
                t = Instance(c.message, values)
                if t in histories[r].instances:
                    continue  # Duplicate instances are not forwarded (R-10.7-2).
                step = self._step(Move.SEND, t)
                conflict = self._conflict(t, histories)
                if conflict is not None:
                    self.sent.add(c.message)
                    if self.conflict is None:
                        self._report(i, *conflict, t, None)
                    continue
                try:
                    insert(self.protocol, histories[r], t)
                except Refused as refused:
                    self._refused(i, step, role, refused)
                    continue
                self.sent.add(c.message)
                n = self._intern(t)
                after = tuple(h | {n} if k == r else h for k, h in enumerate(held))
                found.append((step, (after, flight | {n})))
        for n in sorted(flight):
            t = self.instances[n]
            r = self.receiver[t.message]
            step = self._step(Move.RECEIVE, t)
            try:
                insert(self.protocol, histories[r], t)
            except Refused as refused:
                self._refused(i, step, self.roles[r], refused)
                found.append((step, (held, flight - {n})))
                continue
            after = tuple(h | {n} if k == r else h for k, h in enumerate(held))
            found.append((step, (after, flight - {n})))
        if self.graph:
            self.done.append(is_done(self.protocol, self._histories(held)))
            self.limited.append(self.kept_back)
            self.idle.append(not flight)
            used = {self.round[n] for h in held for n in h} - {None} if self.inner is not None else set()
            self.rounds_of.append(len(used))
        return found

    def _report(
        self, i: int, parameter: str, home: Mapping[str, Any], first: Instance, second: Instance, sender: str | None
    ) -> None:
        """Record the first conflict reached upon sending ``second`` from state ``i`` using chronological round names."""
        run, names = self._run_to(i)
        step = self._step(Move.SEND, second)
        self.conflict = Conflict(
            parameter,
            self._named(home, names),
            Instance(first.message, self._named(first.values, names)),
            Instance(second.message, self._named(second.values, names)),
            (*run, Step(step.move, step.message, self._named(step.keys, names))),
            sender,
        )

    def _refused(self, i: int, step: Step, role: str, refused: Refused) -> None:
        run, names = self._run_to(i)
        named = Step(step.move, step.message, self._named(step.keys, names))
        self.refusals.append(RefusedStep(named, role, refused.code, refused.detail, run))

    def _values(self, c: Candidate, held: tuple[frozenset[int], ...]) -> dict[str, Any] | None:
        """Populate synthetic ``out`` values for ``c``, or return ``None`` if a minted key is capped or exhausted."""
        values = dict(c.inputs)
        taken = self.taken[c.message]
        for p in c.outputs:
            t = self.types[p]
            if p not in self.keys:
                values[p] = synthetic_value(t, p, self.place[(p, c.message)])
                continue
            seen = self._used(p, {k: c.inputs[k] for k in taken}, held)
            used = len(seen)
            size = domain_size(t)
            if used >= (self.rounds if taken else 1):
                if taken and (size is None or used < size):
                    self.held_back.add(c.message)
                    self.kept_back = True
                return None
            if size is not None and used >= size:
                return None
            values[p] = next(v for n in range(used + 1) if (v := synthetic_value(t, p, n)) not in seen)
        return values

    def _used(self, key: str, parent: Mapping[str, Any], held: tuple[frozenset[int], ...]) -> list[Any]:
        """Return distinct values of ``key`` present in ``held`` under bindings agreeing with ``parent``."""
        seen: list[Any] = []
        for n in frozenset().union(*held):
            v = self.instances[n].values
            if key in v and all(v[k] == x for k, x in parent.items() if k in v) and v[key] not in seen:
                seen.append(v[key])
        return seen

    def _minted(self, c: Candidate, role: str, histories: list[History]) -> tuple[str, Instance, Instance] | None:
        """Detect a dual-role key-minting conflict (R-17A-8) for candidate ``c``, returning ``(key, first, coincidence)``."""
        mine = histories[self.roles.index(role)]
        for k in c.outputs:
            minters = self.minters.get(k)
            if minters is None:
                continue
            for h in histories:
                for s in h.instances:
                    if s.message not in minters or self.sender[s.message] == role:
                        continue
                    if not all(s.values[x] == v for x, v in c.inputs.items() if x in self.keys and x in s.values):
                        continue
                    picked = {o: s.values[o] for o in c.outputs if o in self.keys and o in s.values}
                    second = Instance(c.message, {**c.inputs, **picked})
                    if is_enabled(self.protocol, mine, second):
                        return k, s, second
        return None

    def _conflict(self, t: Instance, histories: list[History]) -> tuple[str, dict[str, Any], Instance] | None:
        """Detect a duplicate non-key production (R-17A-1) for ``t``, returning ``(parameter, home, first)``."""
        m = next(x for x in self.protocol.messages if x.name == t.message)
        home = {k: v for k, v in t.values.items() if k in self.keys}  # R-11.5-1
        for mp in m.parameters:
            p = mp.name
            if mp.adornment is not Adornment.OUT or p in self.keys:
                continue
            for h in histories:
                carried = [Instance(INITIAL, h.initial), *h.instances] if h.initial else list(h.instances)
                for s in carried:
                    if p in s.values and s != t and all(s.values[k] == v for k, v in home.items() if k in s.values):
                        return p, home, s
        return None


# -- verdicts -------------------------------------------------------------------


class Verdict(StrEnum):
    """Safety verdict produced by :func:`verdicts` (R-17A-1, R-17A-5)."""

    SAFE = "safe"
    """Proven conflict-free across arbitrary numbers of rounds."""
    UNSAFE = "unsafe"
    """Counterexample conflict trace found."""
    BOUNDED = "bounded"
    """Inconclusive (never implies safe); see :attr:`Safety.reason`."""


class Reason(StrEnum):
    """Explanation for a ``BOUNDED`` safety or liveness verdict."""

    BUDGET = "budget"
    """Exploration exhausted ``max_states`` before completing."""
    ARGUED_NUMBER = "argued number"
    """No counterexample up to an informally argued (unproved) bound."""
    NO_NUMBER = "no number"
    """No theoretical round bound applies (structural breach, or limited one-enactment search)."""
    NOT_SAFE = "not safe"
    """Liveness skipped or invalidated because safety found a conflict."""


class SafetyBy(StrEnum):
    """Verification backend that decided a safety verdict (defines the unit of :attr:`Searched.states`)."""

    SEARCH = "search"
    """Explicit-state BFS (:attr:`Searched.states` counts stored states)."""
    CONSTRAINTS = "constraints"
    """Constraint solver (record 0021; :attr:`Searched.states` counts candidate supports tried)."""


class LivenessBy(StrEnum):
    """Verification backend that decided a liveness verdict (record 0021; defines :attr:`Searched.states`)."""

    SEARCH = "search"
    """Explicit-state BFS (:attr:`Searched.states` counts stored states)."""
    ONE_ENACTMENT = "one enactment"
    """Single-level sent-set search (:mod:`charter.verifier.constraints.sets`; counts examined sets)."""
    ONE_ROUND = "one round"
    """Autonomy-certified one-round sent-set search (:mod:`charter.verifier.constraints.autonomy`; counts examined sets)."""
    HISTORIES = "histories"
    """History-cut walk for uncertified single-round-key protocols (:mod:`charter.verifier.constraints.histories`; counts cuts + sets)."""
    ONE_PATH = "one path"
    """Fully certified chain on one child per parent (record 0024, :class:`~charter.verifier.constraints.sets.ChainBy`; counts examined sets)."""
    ONE_CHILD_OF_THE_TASK = "one child of the task"
    """Task-certified chain with one task child and full lower degrees (counts examined sets)."""
    SERIES = "series"
    """Lazy capacity series for chains or two sibling kinds (record 0025, :func:`~charter.verifier.constraints.sets.chain_liveness`; counts examined sets)."""


@dataclass(frozen=True)
class Searched:
    """Record of one bounded pass contributing to a safety or liveness verdict.

    Attributes:
        rounds: Per-round-key capacities in protocol key order (:func:`~charter.verifier.rounds.round_keys`); empty for single-level protocols.
        states: Work units consumed (states, candidate supports, or sets/cuts per backend).
        finished: ``True`` if this pass completed within budget.
    """

    rounds: tuple[int, ...]
    """Per-round-key capacities in protocol key order (empty for one key level)."""
    states: int
    finished: bool


@dataclass(frozen=True)
class Safety:
    """Complete safety verdict and supporting search metadata.

    Attributes:
        verdict: ``SAFE``, ``UNSAFE``, or ``BOUNDED``.
        reason: Reason for ``BOUNDED``, else ``None``.
        basis: Proof basis from :func:`~charter.verifier.rounds.rounds`.
        needed: Per-round-key bounds required for safety (1 per key if ``NOT_NEEDED``, ``None`` if ``NONE``).
        breaches: Structural key-tree breaches reported by :func:`~charter.verifier.rounds.rounds`.
        searches: Completed and aborted passes in execution order.
        searched: Capacities of the last completed pass (0 per key if none completed).
        conflict: Minimized conflict witness if ``UNSAFE``, else ``None``.
        by: Verification backend that produced the verdict.
    """

    verdict: Verdict
    reason: Reason | None
    """Reason for ``BOUNDED`` verdict, or ``None``."""
    basis: Basis
    """Proof basis from :func:`~charter.verifier.rounds.rounds`."""
    needed: tuple[int, ...] | None
    """Per-round-key safety bounds in protocol key order, or ``None`` if unavailable."""
    breaches: tuple[Broken, ...]
    """Structural breaches found by :func:`~charter.verifier.rounds.rounds`."""
    searches: tuple[Searched, ...]
    """Passes executed in ascending capacity order."""
    searched: tuple[int, ...]
    """Capacities of the last finished pass (0 per key if none finished)."""
    conflict: Conflict | None
    """Conflict witness if ``verdict`` is ``UNSAFE``, else ``None``."""
    by: SafetyBy
    """Backend that decided the safety verdict."""


def _rounds_there_are(protocol: Protocol, c: KeyCount) -> int:
    """Return the effective safety bound for key ``c``, clamped to any finite domain size."""
    size = domain_size(next(p.type for p in protocol.parameters if p.name == c.key))
    return c.safety if size is None else min(size, c.safety)


def _in_order(chain: Sequence[str], counts: Sequence[int], keys: Sequence[str]) -> tuple[int, ...]:
    """Reorder depth-ordered ``counts`` for ``chain`` into protocol round-key order ``keys``."""
    if sorted(chain) != sorted(keys):
        raise AssertionError(f"the chain {tuple(chain)} is not of the round keys {tuple(keys)}")
    by_key = dict(zip(chain, counts, strict=True))
    return tuple(by_key[k] for k in keys)


def _children(witness: Witness, chain: Sequence[str], keys: Sequence[str]) -> tuple[int, ...]:
    """Compute per-round-key maximum distinct children under any parent in ``witness.run``, in protocol key order."""
    most: list[int] = []
    for depth, k in enumerate(chain):
        below = set(chain[depth:])
        children: dict[Any, set[Any]] = {}
        for step in witness.run:
            if k in step.keys:
                parent = _freeze({x: v for x, v in step.keys.items() if x not in below})
                children.setdefault(parent, set()).add(_freeze(step.keys[k]))
        most.append(max((len(c) for c in children.values()), default=0))
    return _in_order(chain, most, keys)


# -- liveness -------------------------------------------------------------------


class Life(StrEnum):
    """Liveness verdict produced by :func:`verdicts` (R-17A-3, R-17A-5)."""

    LIVE = "live"
    """Every reachable state can still reach a done state (via exhaustive search, Claim A bound, or constraints: records 0021, 0024, 0025)."""
    NOT_LIVE = "not live"
    """Counterexample state found from which no done state is reachable; see :attr:`Liveness.rests`."""
    BOUNDED = "bounded"
    """Inconclusive (never implies live); see :attr:`Liveness.reason`."""


class Rests(StrEnum):
    """Evidentiary basis for a ``NOT_LIVE`` verdict."""

    EXACT = "exact"
    """Exhaustively explored exact failure (terminal/stuck state)."""
    BY_THE_BOUND = "by the bound"
    """Established via the round bound (the study, "Liveness: the bound, proved", Claim B)."""


@dataclass(frozen=True)
class Liveness:
    """Complete liveness verdict and supporting search metadata.

    Attributes:
        verdict: ``LIVE``, ``NOT_LIVE``, or ``BOUNDED``.
        rests: Ground for ``NOT_LIVE`` (``EXACT`` or ``BY_THE_BOUND``), else ``None``.
        reason: Reason for ``BOUNDED``, else ``None``.
        basis: Proof basis from :func:`~charter.verifier.rounds.rounds`.
        count: Per-round-key count ``D`` (or ``d_j``) for proved/argued bases, else ``None``.
        search_to: Per-round-key liveness search degree, or ``None``.
        report_to: Per-round-key liveness report degree, or ``None``.
        searches: Completed and aborted passes in execution order.
        searched: Capacities of the last finished pass (0 per key if none finished).
        judged: Highest per-key child counts within which all states were judged
            by a finished pass (0 if none judged through the bound), or ``None``.
        witness: Counterexample state and trace if ``NOT_LIVE``, else ``None``.
        by: Verification backend that decided (or would have decided) liveness.
    """

    verdict: Life
    rests: Rests | None
    """Ground for ``NOT_LIVE``, or ``None``."""
    reason: Reason | None
    """Reason for ``BOUNDED``, or ``None``."""
    basis: Basis
    """Proof basis from :func:`~charter.verifier.rounds.rounds`."""
    count: tuple[int, ...] | None
    """Per-round-key ``D`` count for proved or argued bases."""
    search_to: tuple[int, ...] | None
    """Per-round-key liveness search bound."""
    report_to: tuple[int, ...] | None
    """Per-round-key liveness report bound."""
    searches: tuple[Searched, ...]
    """Passes executed in order."""
    searched: tuple[int, ...]
    """Capacities of the last finished pass (0 per key if none finished)."""
    judged: tuple[int, ...] | None
    """Maximum per-key child counts judged across finished passes (proved basis), or ``None``."""
    witness: Witness | None
    """Counterexample witness if ``NOT_LIVE``, else ``None``."""
    by: LivenessBy
    """Backend that decided (or would have decided) liveness."""


# -- combined verdict orchestration ---------------------------------------------


MAX_STATES = 50_000
"""Default deployment verification budget (states for BFS; candidate supports/sets for constraints, record 0021).

Calibrated above the 35,962 states measured for ``Development`` at 4 rounds
(issue 103, step 4), the largest proved protocol in the repository.
"""


class NoVerdict(ValueError):
    """Raised when explicit-state search encounters a store refusal prior to any conflict.

    Such refusals contradict the draft's invariant for safe protocols
    (paragraphs after R-13.3-1 and R-13.4-5). Subclasses ``ValueError`` so
    protocol application rejects the protocol with this diagnostic.

    Attributes:
        protocol: Name of the protocol being verified.
        refused: First unexpected :class:`RefusedStep`.
    """

    protocol: str
    refused: RefusedStep

    def __init__(self, protocol: str, refused: RefusedStep) -> None:
        after = f"after {run_text(refused.run)}" if refused.run else "in the initial state"
        super().__init__(
            f"The verifier reached no verdict on protocol '{protocol}': {after} {refused.role} refused "
            f"{step_text(refused.step)} ({refused.code}: {refused.detail}) with no conflict before it"
        )
        self.protocol = protocol
        self.refused = refused


def verdicts(protocol: Protocol, *, max_states: int) -> tuple[Safety, Liveness]:
    """Compute LoST safety and liveness verdicts for ``protocol`` within ``max_states``.

    Dispatches covered protocols (:func:`~charter.verifier.constraints.machine.coverage`)
    to the constraint verifier (record 0021) and falls back to explicit-state
    BFS (:func:`search`) for uncovered protocols.

    Explicit-state fallback rules:
        * *Safety* (R-17A-1): any conflict yields ``UNSAFE``. ``NOT_NEEDED``
          searches 1 enactment; ``PROVED`` searches rounds ``1 .. safety_top``
          with symmetry reduction (the study, "Enabling by absence") and yields
          ``SAFE`` on completion; ``ARGUED`` yields ``BOUNDED``
          (``ARGUED_NUMBER``); ``NONE`` searches 1–2 rounds and yields
          ``BOUNDED`` (``NO_NUMBER``). Finite key bounds clamp to domain size.
        * *Liveness* (R-17A-3; proved in "Liveness: the bound, proved" and
          "The lemma, the renaming and the values, proved", record 0019):
            1. ``Basis.NONE``: ``NOT_LIVE`` (exact, empty run) if
               :func:`~charter.verifier.history.never_together` holds (record
               0022), else ``BOUNDED`` (``NO_NUMBER``).
            2. Any safety conflict: ``BOUNDED`` (``NOT_SAFE``).
            3. Any exact failure in a finished pass: ``NOT_LIVE`` (``EXACT``).
            4. ``Basis.NOT_NEEDED``: ``LIVE`` if no limited state, else
               ``BOUNDED`` (``NO_NUMBER``).
            5. ``Basis.PROVED``: rounds ``1 .. min(|k|, 1 + 2*D)``; exact
               failure, then bound failure (Claim B), else ``LIVE`` at the
               final limit (Claim A).
            6. ``Basis.ARGUED``: exact failures only, else ``BOUNDED``
               (``ARGUED_NUMBER``).
            7. Budget exhaustion: ``BOUNDED`` (``BUDGET``).

    Constraint-verifier dispatch (record 0021):
        * Single level / single round key: safety via
          :func:`~charter.verifier.constraints.safety.safety` for ``1 .. safety_top``;
          once ``SAFE``, liveness via :func:`~charter.verifier.constraints.sets.one_enactment`
          (no round key), :func:`~charter.verifier.constraints.sets.one_round` (if
          :func:`~charter.verifier.constraints.autonomy.disturbance` returns ``None``),
          or :func:`~charter.verifier.constraints.histories.liveness`.
        * Multi-key chain (record 0024): safety via
          :func:`~charter.verifier.constraints.safety.series`; once ``SAFE``,
          liveness via :func:`~charter.verifier.constraints.sets.one_child`
          (``ONE_PATH``, ``ONE_CHILD_OF_THE_TASK``, or ``SERIES``).
        * Two sibling kinds (record 0025): safety via
          :func:`~charter.verifier.constraints.safety.series` (both kinds raised
          together); once ``SAFE``, liveness via
          :func:`~charter.verifier.constraints.sets.chain_liveness` (``SERIES``).

    All per-key vectors in the returned verdicts are mapped from depth order to
    protocol key order (:func:`~charter.verifier.rounds.round_keys`).

    Args:
        protocol: Protocol definition to verify.
        max_states: Per-pass budget (states for BFS; supports or sets/cuts for
            constraints).

    Returns:
        Tuple ``(safety, liveness)``.

    Raises:
        ValueError: If ``max_states < 1``.
        NoVerdict: If explicit-state search encounters an unexpected refusal
            before any safety conflict.
    """
    return _Verdicts(protocol, max_states).decide()


class _Verdicts:
    """Stateful orchestrator computing ``(Safety, Liveness)`` for a single protocol."""

    protocol: Protocol
    max_states: int
    number: Rounds
    counts: tuple[KeyCount, ...]
    keys: tuple[str, ...]
    """Protocol round keys in protocol key order."""
    count: int | None
    """Maximum ``D`` count across round keys, or ``None`` for single-level protocols."""
    safety_searches: list[Searched]
    liveness_searches: list[Searched]
    judged: list[tuple[int, ...]]
    to_search: tuple[int, ...] | None
    to_report: tuple[int, ...] | None
    safety: Safety | None
    liveness: Liveness | None
    needed: tuple[int, ...] | None
    safety_top: int
    liveness_top: int
    safety_by: SafetyBy
    liveness_by: LivenessBy

    def __init__(self, protocol: Protocol, max_states: int) -> None:
        if max_states < 1:
            raise ValueError(f"max_states must be at least 1, not {max_states}")
        self.protocol = protocol
        self.max_states = max_states
        self.number = number_of_rounds(protocol)
        self.counts = self.number.keys
        self.keys = round_keys(protocol)
        if self.counts and tuple(c.key for c in self.counts) != self.keys:
            raise AssertionError(f"the counts of {protocol.name} are not of its round keys {self.keys}")
        self.count = max((c.count for c in self.counts), default=None)
        self.safety_searches = []
        self.liveness_searches = []
        self.judged = []
        self.to_search = self._per_key([c.liveness_search for c in self.counts])
        self.to_report = self._per_key([c.liveness_report for c in self.counts])
        self.safety = None
        self.liveness = None
        self.needed = None
        self.safety_top = 0
        self.liveness_top = 0
        self.safety_by = SafetyBy.SEARCH
        self.liveness_by = LivenessBy.SEARCH

    # -- helpers ---------------------------------------------------------------

    @staticmethod
    def _per_key(numbers: list[int]) -> tuple[int, ...] | None:
        return tuple(numbers) if numbers else None

    def _each(self, n: int) -> tuple[int, ...]:
        """Broadcast scalar bound ``n`` across all round keys."""
        return tuple(n for _ in self.keys)

    @staticmethod
    def _most(lists: list[tuple[int, ...]]) -> tuple[int, ...] | None:
        """Compute element-wise maximum across per-key tuples, or ``None`` if empty."""
        return tuple(max(column) for column in zip(*lists, strict=True)) if lists else None

    def _searched(self, searches: list[Searched]) -> tuple[int, ...]:
        """Return capacities of the last finished pass, or zeros if none finished."""
        for made in reversed(searches):
            if made.finished:
                return made.rounds
        return self._each(0)

    def _safe(self, verdict: Verdict, reason: Reason | None = None, conflict: Conflict | None = None) -> Safety:
        """Construct a :class:`Safety` verdict from accumulated search state."""
        return Safety(
            verdict, reason, self.number.basis, self.needed, self.number.breaches, tuple(self.safety_searches),
            self._searched(self.safety_searches), conflict, self.safety_by,
        )

    def _live(
        self, verdict: Life, rests: Rests | None = None, reason: Reason | None = None, witness: Witness | None = None
    ) -> Liveness:
        """Construct a :class:`Liveness` verdict from accumulated search state."""
        return Liveness(
            verdict, rests, reason, self.number.basis, self._per_key([c.count for c in self.counts]), self.to_search,
            self.to_report, tuple(self.liveness_searches), self._searched(self.liveness_searches), self._most(self.judged),
            witness, self.liveness_by,
        )

    # -- decision routing --------------------------------------------------------

    def decide(self) -> tuple[Safety, Liveness]:
        self._start_from_the_basis()
        covered = coverage(self.protocol) if self.safety is None else None
        if isinstance(covered, Covered) and (self.number.kinds or len(self.number.chain) > 1):
            self._by_constraints_of_a_chain_or_two_kinds(covered)
        elif isinstance(covered, Covered):
            self._by_constraints_of_one_round_key(covered)
        self._by_search()
        assert self.safety is not None and self.liveness is not None
        if self.safety.conflict is not None and self.number.basis is not Basis.NONE:
            self.liveness = self._live(Life.BOUNDED, reason=Reason.NOT_SAFE)
        return self.safety, self.liveness

    def _start_from_the_basis(self) -> None:
        """Initialize safety/liveness round limits and handle ``Basis.NONE`` liveness upfront."""
        protocol, number, counts = self.protocol, self.number, self.counts
        if number.basis is Basis.NOT_NEEDED:
            self.needed, self.safety_top, self.liveness_top = self._each(1), 1, 1
        elif number.basis is Basis.NONE:
            self.safety_top = 2
            apart = never_together(protocol)
            if apart:
                nothing = Witness(run=(), stuck=False, rounds=None, unbound=(Unbound({}, apart),), unextended=())
                self.liveness = self._live(Life.NOT_LIVE, rests=Rests.EXACT, witness=nothing)
            else:
                self.liveness = self._live(Life.BOUNDED, reason=Reason.NO_NUMBER)
        else:
            self.needed = tuple(c.safety for c in counts)
            self.safety_top = max(_rounds_there_are(protocol, c) for c in counts)
            if number.basis is Basis.PROVED and len(counts) == 1:
                [c] = counts
                size = domain_size(next(p.type for p in protocol.parameters if p.name == c.key))
                self.liveness_top = c.liveness_search if size is None else min(size, c.liveness_search)
            else:
                self.liveness_top = max(c.liveness_search for c in counts)

    def _by_constraints_of_a_chain_or_two_kinds(self, covered: Covered) -> None:
        """Decide both verdicts for a covered multi-key chain or two-kind protocol via constraints."""
        protocol, max_states, keys = self.protocol, self.max_states, self.keys
        chain = covered.round_keys
        self.safety_by = SafetyBy.CONSTRAINTS
        shown = series(protocol, max_states=max_states)
        self.needed = _in_order(chain, shown.bounds, keys)
        for x in shown.limits:
            self.safety_searches.append(Searched(_in_order(chain, x.capacities, keys), x.tried, x.finished))
        if shown.conflict is not None:
            self.safety = self._safe(Verdict.UNSAFE, conflict=shown.conflict)
        elif not shown.finished:
            self.safety = self._safe(Verdict.BOUNDED, Reason.BUDGET)
        else:
            self.safety = self._safe(Verdict.SAFE)
        _, report, search_degrees = degrees(protocol)
        self.to_search, self.to_report = _in_order(chain, search_degrees, keys), _in_order(chain, report, keys)
        if self.safety.verdict is not Verdict.SAFE:
            self._liveness_not_asked_of_a_chain(chain)
        else:
            self._liveness_of_a_chain(chain)

    def _liveness_not_asked_of_a_chain(self, chain: tuple[str, ...]) -> None:
        """Record bounded liveness when chain/two-kind safety failed, while naming the prospective liveness method."""
        found = None if self.number.kinds else certificate(self.protocol, chain)
        self.liveness_by = (
            LivenessBy.SERIES if found is None
            else LivenessBy.ONE_PATH if found.disturbance is None
            else LivenessBy.ONE_CHILD_OF_THE_TASK if found.certified else LivenessBy.SERIES
        )
        assert self.safety is not None
        reason = Reason.NOT_SAFE if self.safety.verdict is Verdict.UNSAFE else Reason.BUDGET
        self.liveness = self._live(Life.BOUNDED, reason=reason)

    def _liveness_of_a_chain(self, chain: tuple[str, ...]) -> None:
        protocol, max_states, keys = self.protocol, self.max_states, self.keys
        if self.number.kinds:
            self.liveness_by, decided = LivenessBy.SERIES, chain_liveness(protocol, max_states=max_states)
        else:
            certified = one_child(protocol, max_states=max_states)
            self.liveness_by, decided = LivenessBy(certified.by.value), certified.liveness
        for point in decided.points:
            rounds = _in_order(chain, point.capacities, keys)
            self.liveness_searches.append(Searched(rounds, point.tried, point.finished))
            if point.finished:
                self.judged.append(_in_order(chain, point.within, keys))
        w = decided.witness
        if not decided.finished:
            self.liveness = self._live(Life.BOUNDED, reason=Reason.BUDGET)
        elif w is None:
            self.liveness = self._live(Life.LIVE)
        else:
            rests = Rests.EXACT if decided.exact else Rests.BY_THE_BOUND
            self.liveness = self._live(Life.NOT_LIVE, rests=rests, witness=replace(w, rounds=_children(w, chain, keys)))

    def _by_constraints_of_one_round_key(self, covered: Covered) -> None:
        """Decide both verdicts for a covered single-level or single-round-key protocol via constraints."""
        protocol, max_states = self.protocol, self.max_states
        inner = covered.round_keys[0] if covered.round_keys else None
        self.safety_by = SafetyBy.CONSTRAINTS
        for n in range(1, self.safety_top + 1):
            limit = by_constraints(protocol, inner, rounds=n, max_states=max_states)
            self.safety_searches.append(Searched(self._each(n), limit.tried, limit.finished))
            if limit.conflict is not None:
                self.safety = self._safe(Verdict.UNSAFE, conflict=limit.conflict)
            elif not limit.finished:
                self.safety = self._safe(Verdict.BOUNDED, Reason.BUDGET)
            elif n == self.safety_top:
                self.safety = self._safe(Verdict.SAFE)
            if self.safety is not None:
                break
        if inner is None:
            self.liveness_by = LivenessBy.ONE_ENACTMENT
        elif disturbance(protocol, inner) is None:
            self.liveness_by = LivenessBy.ONE_ROUND
        else:
            self.liveness_by = LivenessBy.HISTORIES
        assert self.safety is not None
        if self.safety.verdict is Verdict.UNSAFE:
            self.liveness = self._live(Life.BOUNDED, reason=Reason.NOT_SAFE)
        elif self.safety.verdict is Verdict.BOUNDED:
            self.liveness = self._live(Life.BOUNDED, reason=Reason.BUDGET)
        elif self.liveness_by is LivenessBy.HISTORIES:
            assert inner is not None
            self._liveness_by_histories(inner)
        else:
            self._liveness_by_one_enactment_or_one_round(inner)

    def _liveness_by_histories(self, inner: str) -> None:
        protocol, count = self.protocol, self.count
        assert count is not None
        walked = by_histories(protocol, inner, count, self.liveness_top, max_states=self.max_states)
        size = domain_size(next(p.type for p in protocol.parameters if p.name == inner))
        for x in walked.limits:
            self.liveness_searches.append(Searched(self._each(x.rounds), x.tried, x.finished))
            if x.finished:
                self.judged.append(self._each(x.rounds if size is not None and x.rounds >= size else max(x.rounds - count, 0)))
        if not walked.finished:
            self.liveness = self._live(Life.BOUNDED, reason=Reason.BUDGET)
        elif walked.witness is None:
            self.liveness = self._live(Life.LIVE)
        else:
            rests = Rests.EXACT if walked.exact else Rests.BY_THE_BOUND
            self.liveness = self._live(Life.NOT_LIVE, rests=rests, witness=walked.witness)

    def _liveness_by_one_enactment_or_one_round(self, inner: str | None) -> None:
        protocol, max_states = self.protocol, self.max_states
        if inner is None:
            found = one_enactment(protocol, max_states=max_states)
        else:
            assert self.count is not None
            found = one_round(protocol, inner, self.count, max_states=max_states)
        self.liveness_searches.append(Searched(self._each(1), found.tried, found.finished))
        if inner is not None and found.finished:
            self.judged.append(self._each(1))
        if not found.finished:
            self.liveness = self._live(Life.BOUNDED, reason=Reason.BUDGET)
        elif found.witness is None:
            self.liveness = self._live(Life.LIVE)
        else:
            rests = Rests.EXACT if found.exact else Rests.BY_THE_BOUND
            self.liveness = self._live(Life.NOT_LIVE, rests=rests, witness=found.witness)

    def _by_search(self) -> None:
        """Resolve any remaining undecided verdicts via explicit-state LoST BFS."""
        n = 0
        while self.safety is None or self.liveness is None:
            n += 1
            found = search(self.protocol, rounds=n, max_states=self.max_states, reduced=True, graph=self.liveness is None)
            if found.conflict is None and found.refusals:
                raise NoVerdict(self.protocol.name, found.refusals[0])
            made = Searched(self._each(n), found.states, found.finished)
            if self.safety is None:
                self.safety_searches.append(made)
                self.safety = self._safety_after(found, n)
            if self.liveness is None:
                self.liveness_searches.append(made)
                self.liveness = self._liveness_after(found, n)

    def _safety_after(self, found: Outcome, n: int) -> Safety | None:
        """Evaluate whether pass ``n`` settles safety, returning :class:`Safety` or ``None`` to continue."""
        basis = self.number.basis
        if found.conflict is not None:
            return self._safe(Verdict.UNSAFE, conflict=found.conflict)
        if not found.finished or n == self.safety_top:
            if basis is Basis.NONE:
                return self._safe(Verdict.BOUNDED, Reason.NO_NUMBER)
            if not found.finished:
                return self._safe(Verdict.BOUNDED, Reason.BUDGET)
            if basis is Basis.ARGUED:
                return self._safe(Verdict.BOUNDED, Reason.ARGUED_NUMBER)
            return self._safe(Verdict.SAFE)
        return None

    def _liveness_after(self, found: Outcome, n: int) -> Liveness | None:
        """Evaluate whether pass ``n`` settles liveness, returning :class:`Liveness` or ``None`` to continue."""
        basis = self.number.basis
        if found.conflict is not None:
            return self._live(Life.BOUNDED, reason=Reason.NOT_SAFE)
        graph = found.graph
        if graph is None:
            return self._live(Life.BOUNDED, reason=Reason.BUDGET)
        if basis is Basis.PROVED:
            assert self.count is not None
            self.judged.append(self._each(n if graph.limited == 0 else max(n - self.count, 0)))
        if graph.exact is not None:
            return self._live(Life.NOT_LIVE, rests=Rests.EXACT, witness=graph.exact)
        if basis is Basis.PROVED and graph.bound is not None:
            return self._live(Life.NOT_LIVE, rests=Rests.BY_THE_BOUND, witness=graph.bound)
        if n == self.liveness_top:
            if basis is Basis.ARGUED:
                return self._live(Life.BOUNDED, reason=Reason.ARGUED_NUMBER)
            if basis is Basis.NOT_NEEDED and graph.limited:
                return self._live(Life.BOUNDED, reason=Reason.NO_NUMBER)
            return self._live(Life.LIVE)
        return None


# -- trace formatting -----------------------------------------------------------


def bindings_text(values: Mapping[str, Any]) -> str:
    """Format a parameter binding mapping as sorted ``k=v`` pairs using RFC 8785 canonical JSON."""
    return ", ".join(f"{k}={canonical_json(values[k]).decode()}" for k in sorted(values))


def step_text(step: Step) -> str:
    """Format a single run step as ``<move> <Message>(<keys>)``."""
    return f"{step.move} {step.message}({bindings_text(step.keys)})"


def run_text(run: Sequence[Step]) -> str:
    """Format a sequence of run steps joined by `` > ``."""
    return " > ".join(step_text(s) for s in run)


def safety_under_lost(protocol: Protocol, *, max_states: int) -> Safety:
    """Return only the LoST :class:`Safety` verdict for ``protocol`` (shorthand for ``verdicts(...)[0]``)."""
    return verdicts(protocol, max_states=max_states)[0]
