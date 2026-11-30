"""The search under LoST, with messages in flight, and the safety verdict.

Records 0014 to 0016 state the language's rules over each role's own
history; :mod:`flint.verifier.history` writes them once.  This module explores a
protocol as those rules run it and reports the first send of a second value
(R-17A-1), with the run that reaches it.  It adds no rule of its own: what a
role may send is :func:`~flint.verifier.history.enabled_candidates`, and what a
store takes is :func:`~flint.verifier.history.insert`.  :func:`safety_under_lost`
searches as many rounds as :func:`flint.verifier.rounds.rounds` says and gives
the safety verdict; for a protocol the constraints cover
(:mod:`flint.verifier.constraints`, record 0021) the verdict is theirs, and
this search is not made.  The vectors are ``tests/wire/vectors/search.json``
and ``tests/wire/vectors/safety.json``.
Numbers are those of the 0.4 draft
(``docs/agent-protocol-language-spec-v0.4-draft.md``); "the study" is
``docs/theory/how_many_siblings_are_enough.md``.

**A state** is every role's history, as a set of instances, and the set of
instances in flight.  An instance in flight goes to its message's receiver,
so the instance names it.  Two states with the same sets are one state,
whatever path reached them.  Every role's initial knowledge is the same and
never changes: every ``@external`` binding of the protocol, each with the
value :func:`~flint.verifier.synthetic.synthetic_value` makes first for its type
(R-13.2-1, R-13.2-2).  Nothing is in flight at the start.

**Two kinds of step**, from each state in this order:

* *send*: for each role in the protocol's order, each of its enabled
  candidates in the order ``enabled_candidates`` gives them, with the ``out``
  values supplied below; the instance is inserted into the sender's history
  and is then in flight (R-13.3-1).  If the insertion is refused, nothing is
  sent (R-13.3-1);
* *receive*: each instance in flight, in the order the search first made
  them, is inserted into its receiver's history and leaves flight (R-13.4-1,
  R-13.4-2, R-13.7-1).  A refused instance leaves flight and the receiver's
  history is unchanged (R-13.4-4).

A history lists its instances in the order the search first made them, so
``enabled_candidates`` answers in the same order on both planes.  A message
with no ``out`` parameter stays enabled after it is sent, but an instance
already in its sender's history is not a step: the sender's insertion is a
duplicate, so nothing is forwarded (LoST Algorithm 3 lines 17 to 20,
Algorithm 1 line 5; R-10.7-2, R-11.7-1).

**Values.**  A value is the same whichever path reaches the instance:

* a non-key ``out`` parameter takes ``synthetic_value(type, p, i)``, where
  ``i`` is the place of the sending message among the messages that bind
  ``p`` ``out``, in the protocol's order.  Two messages that bind one
  parameter supply different values where its type has more than one;
* a minted key takes ``synthetic_value(type, k, n)``, where ``n`` is the
  least for which no instance in the state carries that value of ``k`` and
  agrees with the binding of the keys the message takes (its parent
  binding) on the keys both carry (R-11.2-1).  So the value is new to its
  sender (R-14.3-1), also for a key minted under two sets of keys.  For a
  type with finitely many values, a key with every value used under its
  parent cannot be minted there, and that send does not exist.

So no value but a minted key's depends on the round it is sent in, and the
values of a key minted under one set of keys only are always its first ``n``
under each binding of them.

**One enactment.**  A key an entry message mints (one that takes no key,
section 11.6) takes one value: entry messages that mint the same key are
alternatives, each its own start, and entry messages that mint different
keys are parts of one enactment.  A key minted by a message that takes keys
takes at most ``rounds`` values under each binding of those keys; a send
kept back by that limit is named in :attr:`Outcome.held_back`.

**Rounds as one state under renaming.**  When the protocol's basis is
:attr:`~flint.verifier.rounds.Basis.PROVED` with one key minted under another
(one entry key, one key minted under it: the *inner key*; a chain of more
keys is the constraints', record 0024), two states that differ only in
which round is called what are one state (the study, "Are rounds
interchangeable?"): nothing compares one round's value of the inner key
with another's.  With
``reduced`` the search keeps one state of each such class, its *canonical
form*:

* an instance's *code* is its message's place in the protocol's order, then,
  for each parameter it carries a value of other than the inner key, in the
  message's order, the least ``n`` for which ``synthetic_value(type, p, n)``
  is that value;
* a round's *shape* is, for each role in the protocol's order, the sorted
  codes of the instances it holds that carry the round's value, then the
  sorted codes of those in flight.  Shapes are compared as sequences, item by
  item, a shorter one first when it is the start of the other;
* the canonical form gives the round with the least shape the first value of
  the inner key, the next the second, and so on.  Rounds with the same shape
  hold the same things, so which of them comes first does not change the
  state; the sort keeps them in the order of their values.

A minted key takes the next value unused under its parent, as above.  Every
other basis is searched without renaming.  With ``rounds = 1`` there is one
round and nothing is renamed.

**The run** of a conflict or a refusal is one real run: each round keeps one
name from start to end, the order in which the run first sends it (the first
round it starts takes the inner key's first value).  The search records, at
each step, how the canonical form renamed the rounds, and the run is rebuilt
through those renamings.  Instances, home bindings and key bindings it reports
are in the run's names.

**Safety** (R-17A-1; the study, "Words used").  A send that binds a non-key
parameter ``out`` is a conflict when an instance some role holds, its
initial knowledge included, carries that parameter under the same binding of
its home.  The home of the parameter is the sending message's key (R-11.5-1);
an instance is compared on the home keys it carries (every message that
carries the parameter carries them all, R-11.5-2).  Every instance in flight
is in its sender's history, so the histories cover them.  The test is the
second binding, not a difference of values.

**Two roles that mint one key** (R-17A-8, record 0018).  For an enabled
candidate of a role that mints a key ``k``, and an instance some role holds,
sent by another role, of a message that mints ``k``: let the candidate's
coincidence be the candidate with, for every key it mints that the instance
carries, the instance's value.  The send is a conflict when the instance has
the candidate's values for the keys the candidate takes that both carry, and
the coincidence is enabled for the sender
(:func:`~flint.verifier.history.is_enabled`, R-14.3-1): the sender may then pick those values, and one binding of ``k``
would have two producers.  A sender that holds the other role's value, or
whose other minted keys could not take the instance's values, is not in
conflict.  Two messages of one role that mint one key are never such a
conflict, and a key minted by messages of one role only is not tested.  The
test is made for every enabled candidate that mints, before a value is
supplied, so also for one the search does not send: one the round limit
keeps back, a second entry message, one whose finite key has no value left.
A mint conflict needs the other role's round to exist, not a new one.  The
conflict names ``k``, the binding of the keys the message takes as its
home, the other role's instance as the first, the candidate's sender, and as
the second the coincidence: the candidate with the instance's values of the
keys it mints.  Its other ``out`` parameters have no value, as a
candidate's need not (R-4.8-4).  The run ends with the send of that second.

The search does not explore past a conflict of either kind on that path, and
it reports the first one breadth-first.  It explores every other path to the
end, so when it finishes the number of states does not depend on the order
of the search.

**A refusal with no conflict before it.**  No state past a conflict is
explored, so any refusal the search meets is one the draft's reasoning says a
safe protocol never has (the paragraphs after R-13.3-1 and R-13.4-5).  Each is kept with its run.

**The guard.**  ``max_states`` limits the states the search holds; when one
more would pass it, the search stops and :attr:`Outcome.finished` is false.

:func:`search` reports nothing as safe.  :func:`safety_under_lost` does, by
the rules on its doc (R-17A-5).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from flint.verifier.history import (
    INITIAL,
    Candidate,
    History,
    Instance,
    Refusal,
    Refused,
    enabled_candidates,
    insert,
    is_enabled,
)
from flint.model.identity import canonical_json
from flint.model.models import Adornment, ParamType
from flint.model.protocol import Protocol
from flint.verifier.rounds import Basis, Broken, KeyCount, Rounds, round_keys
from flint.verifier.rounds import rounds as number_of_rounds
from flint.verifier.runs import (
    Conflict as Conflict,
    Move as Move,
    Step as Step,
)
from flint.verifier.constraints.machine import Covered, coverage
from flint.verifier.constraints.safety import safety as by_constraints, series
from flint.verifier.synthetic import domain_size, synthetic_value


@dataclass(frozen=True)
class RefusedStep:
    """An insertion refused on a path with no conflict: *step* is the send
    or receipt refused, by *role*'s store, after *run*."""

    step: Step
    role: str
    code: Refusal
    detail: str
    run: tuple[Step, ...]


@dataclass(frozen=True)
class Outcome:
    """What the search found.  It says safe nowhere: see the module's doc."""

    conflict: Conflict | None
    """The first conflict, breadth-first, or none."""
    finished: bool
    """Every state was explored; false when the guard stopped the search."""
    held_back: frozenset[str]
    """The messages the round limit kept from being sent on some path; not a
    send whose finite key has no value left under its parent."""
    states: int
    """How many states the search held, the initial state included."""
    classes: int
    """How many of those are different under renaming the rounds: the same
    as :attr:`states` when the search reduced or the basis is not proved."""
    sent: frozenset[str]
    """The messages sent on some path, a conflicting send included."""
    refusals: tuple[RefusedStep, ...]
    """Every insertion refused on a path with no conflict, in the order met."""


_State = tuple[tuple[frozenset[int], ...], frozenset[int]]


def search(protocol: Protocol, *, rounds: int, max_states: int, reduced: bool) -> Outcome:
    """Explore one enactment of *protocol*, each key minted under another
    taking at most *rounds* values under each binding of its parent, until
    every state is explored or *max_states* are held.  With *reduced*, and a
    proved basis, states that differ only by the names of rounds are one."""
    if rounds < 1:
        raise ValueError(f"rounds must be at least 1, not {rounds}")
    if max_states < 1:
        raise ValueError(f"max_states must be at least 1, not {max_states}")
    return _Search(protocol, rounds, max_states, reduced).run()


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

    def __init__(self, protocol: Protocol, rounds: int, max_states: int, reduced: bool) -> None:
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
        )


    # -- rounds under renaming ------------------------------------------------

    def _round_value(self, n: int) -> Any:
        assert self.inner is not None
        return synthetic_value(self.types[self.inner], self.inner, n)

    def _round_of(self, value: Any) -> int:
        """Which value of the inner key *value* is: the values used are always
        its first ones (the module's doc)."""
        frozen = _freeze(value)
        for n in range(self.rounds):
            if _freeze(self._round_value(n)) == frozen:
                return n
        raise ValueError(f"{self.inner} = {value!r} is none of its first {self.rounds} values")

    def _code(self, t: Instance) -> tuple[int, ...]:
        """The instance's code (the module's doc)."""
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
        """The canonical form of *state*, and the renaming that gives it (the
        new place of each round, by its old place), or none when nothing is
        renamed."""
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
        """The shape of the round *x* in *state*: for each role, the codes
        of the instances of that round it holds, and those in flight."""
        held, flight = state
        per_role = tuple(tuple(sorted(self.code[n] for n in h if self.round[n] == x)) for h in held)
        return (*per_role, tuple(sorted(self.code[n] for n in flight if self.round[n] == x)))

    def _move(self, n: int, renaming: list[int]) -> int:
        """Instance *n* with its round renamed."""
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
        """*values* with the inner key in the run's names: *names* gives the
        run's name of each round by its place in the state."""
        out = dict(values)
        if self.inner is not None and self.inner in out:
            x = self._round_of(out[self.inner])
            out[self.inner] = self._round_value(names[x] if x < len(names) else x)
        return out

    def _run_to(self, i: int) -> tuple[tuple[Step, ...], list[int]]:
        """The run to state *i* in the run's names, and the run's name of
        each round by its place in state *i*."""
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

    # -- the steps ------------------------------------------------------------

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
                    continue  # a duplicate is not forwarded (R-10.7-2)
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
        return found

    def _report(
        self, i: int, parameter: str, home: Mapping[str, Any], first: Instance, second: Instance, sender: str | None
    ) -> None:
        """Keep the conflict met at the send of *second* from state *i*, in
        the run's names."""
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
        """The candidate's values with its ``out`` values supplied, or none
        when a key it mints has no value left: the one value of an entry
        key, the round limit, or every value of a finite type."""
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
                return None
            if size is not None and used >= size:
                return None
            values[p] = next(v for n in range(used + 1) if (v := synthetic_value(t, p, n)) not in seen)
        return values

    def _used(self, key: str, parent: Mapping[str, Any], held: tuple[frozenset[int], ...]) -> list[Any]:
        """The values of *key* the instances held carry that agree with
        *parent* on the keys both carry."""
        seen: list[Any] = []
        for n in frozenset().union(*held):
            v = self.instances[n].values
            if key in v and all(v[k] == x for k, x in parent.items() if k in v) and v[key] not in seen:
                seen.append(v[key])
        return seen

    def _minted(self, c: Candidate, role: str, histories: list[History]) -> tuple[str, Instance, Instance] | None:
        """The first key *c* mints, in the message's order, and the first
        instance another role sent that mints it, for which *c* with that
        instance's values of the keys *c* mints is enabled for *role*
        (R-17A-8; the module's doc): the key, that instance, and that
        candidate."""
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
        """The first parameter *t* binds ``out`` that an instance held
        already carries under the same binding of its home, with that
        binding and that instance."""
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


# -- the verdict ----------------------------------------------------------------


class Verdict(StrEnum):
    """What the safety verdict of :func:`safety_under_lost` says (R-17A-1, R-17A-5)."""

    SAFE = "safe"
    """No conflict in any number of rounds of a task."""
    UNSAFE = "unsafe"
    """A conflict, with the run that reaches it."""
    BOUNDED = "bounded"
    """Neither shown: :attr:`Safety.reason` says why.  It never means safe."""


class Reason(StrEnum):
    """Why a safety verdict is bounded."""

    BUDGET = "budget"
    """A search did not finish within ``max_states``."""
    ARGUED_NUMBER = "argued number"
    """Nothing found up to a number the study argues and does not prove: the
    argued basis only (three keys that are neither a chain nor two kinds of
    round, a kind with rounds under it, an entry key nothing mints)."""
    NO_NUMBER = "no number"
    """The study gives no number: no conflict in one and two rounds."""


class SafetyBy(StrEnum):
    """Which way decided a safety verdict, and so what the counts of its
    searches are counts of."""

    SEARCH = "search"
    """The search: each :class:`Searched` counts the states it held."""
    CONSTRAINTS = "constraints"
    """The constraints (record 0021): each counts the candidate supports
    tried (:mod:`flint.verifier.constraints.safety`)."""


@dataclass(frozen=True)
class Searched:
    """One search the verdict of :func:`safety_under_lost` rests on: its round limit,
    what it counted (the states it held, or what the way that decided the
    verdict counts), and whether it finished."""

    rounds: tuple[int, ...]
    """The round limit, a count for each round key
    (:func:`~flint.verifier.rounds.round_keys`) in the protocol's order of keys:
    empty for one key level."""
    states: int
    finished: bool


@dataclass(frozen=True)
class Safety:
    """The safety verdict, and what it rests on."""

    verdict: Verdict
    reason: Reason | None
    """Why the verdict is bounded; none otherwise."""
    basis: Basis
    """From :func:`~flint.verifier.rounds.rounds`."""
    needed: tuple[int, ...] | None
    """The rounds safety needs, a count for each round key
    (:func:`~flint.verifier.rounds.round_keys`): the number of each, 1 for each
    when the basis is not needed (empty for one key level), none when there
    is no number."""
    breaches: tuple[Broken, ...]
    """The conditions :func:`~flint.verifier.rounds.rounds` found broken."""
    searches: tuple[Searched, ...]
    """Each search made, in order of its round limit."""
    searched: tuple[int, ...]
    """The rounds the last finished search covered, a count for each round
    key: the most covered to the end, as the searches rise; 0 for each for
    none.  For a chain, the capacities of the last point walked to the end."""
    conflict: Conflict | None
    """The conflict, with its run, when the verdict is unsafe."""
    by: SafetyBy
    """Which way decided it."""


def _rounds_there_are(protocol: Protocol, c: KeyCount) -> int:
    """The rounds of key *c* there are to search: its number, or its type's
    number of values when that is fewer."""
    size = domain_size(next(p.type for p in protocol.parameters if p.name == c.key))
    return c.safety if size is None else min(size, c.safety)


def _in_order(chain: Sequence[str], counts: Sequence[int], keys: Sequence[str]) -> tuple[int, ...]:
    """*counts*, one for each key of *chain* in the chain's order, by depth,
    given in the order of *keys*, the protocol's round keys
    (:func:`~flint.verifier.rounds.round_keys`): the one place a chain's lists
    are mapped by key name.  Rust: ``flint_wire::search::in_order``."""
    if sorted(chain) != sorted(keys):
        raise AssertionError(f"the chain {tuple(chain)} is not of the round keys {tuple(keys)}")
    by_key = dict(zip(chain, counts, strict=True))
    return tuple(by_key[k] for k in keys)


# -- the verdict, from one series of searches --------------------------------------


MAX_STATES = 50_000
"""The budget of states each search of a deployment holds, and of candidate
supports the constraints try at each round limit (record 0021): every caller
in a deployment passes it, on both planes.  Step 4 of issue 103 measured
35,962 states for ``Development`` at its four rounds, the largest proved
protocol in the repository.  Rust: ``flint_wire::search::MAX_STATES``."""


class NoVerdict(ValueError):
    """A search met a refusal with no conflict before it, which the draft says
    a safe protocol never has (the paragraphs after R-13.3-1 and R-13.4-5):
    no verdict was reached.  It names the protocol and the refusal, with the
    run to it.  A ``ValueError``, so a protocol being applied is refused
    with its text.  Rust: ``flint_wire::search::NoVerdict``,
    with the same text."""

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


def safety_under_lost(protocol: Protocol, *, max_states: int) -> Safety:
    """The safety verdict of *protocol* under LoST, each search holding at
    most *max_states*.

    **Safety** (R-17A-1), the rounds of its series given first:

    * A conflict found by any search is real whatever the basis: *unsafe*.
    * Basis *not needed*: one enactment.  Finished with no conflict: *safe*.
    * Basis *proved*: rounds 1, 2, up to the number, each searched with
      rounds treated as one state under renaming.  Finished at the number
      with no conflict: *safe*, for any number of rounds of a task (the
      study, "Enabling by absence": a run cut at its first conflict keeps it
      with at most the number of rounds).  A search that does not finish:
      *bounded*, "budget".
    * Basis *argued*: the same searches.  No conflict at the number:
      *bounded*, "argued number"; never *safe*.  Two kinds of round are
      *proved* (record 0025) and decided by the constraints, below.
    * Basis *none*: one and two rounds.  No conflict: *bounded*, "no
      number", with the breaches.

    At the number a send kept back by the round limit is expected and does
    not prevent *safe*: the study's deletion shows that a run needing more
    rounds reaches its first conflict with fewer.  A key of a finite type
    takes no more rounds than it has values, so the search stops there and
    covers every round there is.  The series ends at the first search that
    does not finish.

    **Safety by constraints** (record 0021).  For a protocol the constraints
    cover (:func:`~flint.verifier.constraints.machine.coverage`), the safety
    verdict is not the search's: the same round limits, 1 up to the number,
    are each decided by :func:`flint.verifier.constraints.safety.safety`, a
    conflict giving *unsafe*, the last limit with none *safe*, a limit that
    reaches the budget *bounded*, "budget".  Each of its
    :class:`Searched` counts the candidate supports tried, not states.  The
    search is made only for a protocol that is not covered.

    **A chain** (record 0024): a covered protocol with two round keys or more.
    Safety is :func:`flint.verifier.constraints.safety.series`, each of its
    points one :class:`Searched` (its capacities, the candidate supports
    tried, finished): a conflict is *unsafe*, every point finished with none
    *safe*, a point at its budget *bounded*, "budget"; :attr:`Safety.needed`
    is the series' bounds.  :attr:`Safety.searched` is the rounds of the last
    finished search.  The constraints answer in the chain's order, by depth;
    every list here is in the protocol's order of keys
    (:func:`~flint.verifier.rounds.round_keys`), mapped by key name.

    **Two kinds of round** (record 0025): a covered protocol whose
    :attr:`~flint.verifier.rounds.Rounds.kinds` are given, told from a chain by
    ``rounds``, not by the number of round keys.  Safety is the series as
    for a chain, both kinds raised together.

    A refusal with no conflict before it, in a search that is made, is one
    the draft says a safe protocol never has: :class:`NoVerdict`.

    Until 2026-11-30 this function was ``verdicts`` and also gave a verdict
    on liveness under LoST.  No verdict of Flint used it after completion
    was decided on one record (:mod:`flint.verifier.completion`), and it
    went with its searches.
    """
    return _Verdicts(protocol, max_states).decide()


class _Verdicts:
    """The safety verdict of one protocol being decided
    (:func:`safety_under_lost`).

    It holds what every step of the decision reads and adds to: the number
    of rounds, the searches made so far, and the verdict once it is
    reached.  :meth:`decide` takes the route that the shape of the
    protocol's keys asks for.
    """

    protocol: Protocol
    max_states: int
    number: Rounds
    counts: tuple[KeyCount, ...]
    keys: tuple[str, ...]
    """The round keys, in the protocol's order of keys."""
    count: int | None
    """The largest count of a round key; none when there is no round key."""
    safety_searches: list[Searched]
    safety: Safety | None
    needed: tuple[int, ...] | None
    safety_top: int
    safety_by: SafetyBy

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
        self.safety = None
        self.needed = None
        self.safety_top = 0
        self.safety_by = SafetyBy.SEARCH

    # -- small helpers ---------------------------------------------------------

    def _each(self, n: int) -> tuple[int, ...]:
        """*n* for every round key: a number the search takes for all."""
        return tuple(n for _ in self.keys)


    def _searched(self, searches: list[Searched]) -> tuple[int, ...]:
        """The rounds of the last finished search; 0 for each for none."""
        for made in reversed(searches):
            if made.finished:
                return made.rounds
        return self._each(0)

    def _safe(self, verdict: Verdict, reason: Reason | None = None, conflict: Conflict | None = None) -> Safety:
        """A safety verdict, with what was searched for it so far."""
        return Safety(
            verdict, reason, self.number.basis, self.needed, self.number.breaches, tuple(self.safety_searches),
            self._searched(self.safety_searches), conflict, self.safety_by,
        )


    # -- the decision ------------------------------------------------------------

    def decide(self) -> Safety:
        self._start_from_the_basis()
        covered = coverage(self.protocol)
        if isinstance(covered, Covered) and (self.number.kinds or len(self.number.chain) > 1):
            self._by_constraints_of_a_chain_or_two_kinds(covered)
        elif isinstance(covered, Covered):
            self._by_constraints_of_one_round_key(covered)
        self._by_search()
        assert self.safety is not None
        return self.safety

    def _start_from_the_basis(self) -> None:
        """What the basis of the number settles before any search: how
        many rounds each series goes up to."""
        protocol, number, counts = self.protocol, self.number, self.counts
        if number.basis is Basis.NOT_NEEDED:
            self.needed, self.safety_top = self._each(1), 1
        elif number.basis is Basis.NONE:
            self.safety_top = 2
        else:
            self.needed = tuple(c.safety for c in counts)
            self.safety_top = max(_rounds_there_are(protocol, c) for c in counts)

    def _by_constraints_of_a_chain_or_two_kinds(self, covered: Covered) -> None:
        """The verdict of a covered protocol whose round keys are a chain
        of two or more, or two kinds: by the series of the constraints."""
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


    def _by_constraints_of_one_round_key(self, covered: Covered) -> None:
        """The verdict of a covered protocol with one round key, or none:
        by the constraints at each number of rounds."""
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


    def _by_search(self) -> None:
        """The verdict, when it is still open, by the search under LoST:
        one search for each number of rounds."""
        n = 0
        while self.safety is None:
            n += 1
            found = search(self.protocol, rounds=n, max_states=self.max_states, reduced=True)
            if found.conflict is None and found.refusals:
                raise NoVerdict(self.protocol.name, found.refusals[0])
            self.safety_searches.append(Searched(self._each(n), found.states, found.finished))
            self.safety = self._safety_after(found, n)

    def _safety_after(self, found: Outcome, n: int) -> Safety | None:
        """The safety verdict after the search of *n* rounds, or none when
        the series goes on."""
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


# -- the texts of runs ------------------------------------------------------------


def bindings_text(values: Mapping[str, Any]) -> str:
    """A binding as the verifier's texts give it: ``k=v, …`` by name, each
    value its canonical JSON (RFC 8785).  Rust:
    ``flint_wire::search::bindings_text``."""
    return ", ".join(f"{k}={canonical_json(values[k]).decode()}" for k in sorted(values))


def step_text(step: Step) -> str:
    """A step as the verifier's texts give it: ``send Offer(id="id_0")``.
    Rust: ``flint_wire::search::step_text``."""
    return f"{step.move} {step.message}({bindings_text(step.keys)})"


def run_text(run: Sequence[Step]) -> str:
    """A run as the verifier's texts give it: its steps joined by `` > ``.
    Rust: ``flint_wire::search::run_text``."""
    return " > ".join(step_text(s) for s in run)
