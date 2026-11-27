"""Generated covered protocols, and the writer of ``vectors/generated.json``
(record 0021, issue 109 step 5).

:func:`charter` draws one protocol from an integer seed, with
``random.Random(seed)`` and nothing else, as charter source text.  The shapes
are those the constraints cover (:func:`flint.verifier.constraints.machine.coverage`):
one key level, or one entry key ``id`` with one key ``r`` under it.  What one
protocol draws:

* two to four roles;
* one key level (one time in five) or two;
* the entry key minted by one entry message ``Open`` (by two, one time in
  five) or ``@external`` (three times in ten);
* with two levels, one message ``Start`` that mints ``r`` under ``id`` (two,
  one time in four), and ``r`` of type ``String`` or of an enumeration of two
  or three values;
* up to three task-level parameters ``o`` and up to two round-level ones
  ``i``, each ``@private`` or ``@nilable`` at times; up to two ``@external``
  parameters ``e``, kept only with an ``@external`` entry key (record 0042,
  :func:`without`); at times a parameter ``k0`` bound by a message ``K``
  that carries no key;
* three to eight messages in all, task-level ``T`` and round-level ``R``,
  each parameter ``in``, ``out`` or ``nil`` at random, and with three roles or
  more at times two rival producers ``X`` of the first task-level parameter.

Record 0013 holds by construction: a task-level parameter is bound only by
messages of the task level, a round-level one only by messages that carry
the round key.  Not every draw compiles or is covered; the vector holds only
seeds whose protocol does.  An ``@external`` parameter is only ever ``in``
(record 0026): where the draw gives ``nil`` for one it gives ``in``, from the
same random numbers.

:func:`outside` draws the family of record 0023's shape, from its own seeds:
an ``@external`` key ``t`` and a key ``r`` minted under it, every message
carrying both.

What a seed draws must not change: every check made with a seed rests on it.

``python tests/wire/generated.py`` writes ``vectors/generated.json`` for
:data:`SEEDS` and ``vectors/generated_outside.json`` for
:data:`OUTSIDE_SEEDS`: each seed's protocol and the verdicts
:func:`flint.verifier.search.verdicts` gives it at :data:`BUDGET`.  The Python
plane checks the files in ``test_generated.py``, the Rust plane in
``crates/flint-wire/tests/safety.rs`` and ``liveness.rs``.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from pathlib import Path
from typing import Any

from flint.ail import compile_charter
from flint.verifier.search import verdicts

VECTOR = Path(__file__).parent / "vectors" / "generated.json"
ROLES = "abcd"
BUDGET = 20_000
"""The budget :func:`verdicts` is given for every seed."""

SEEDS: tuple[int, ...] = (
    1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 27, 28, 29,
    31, 33, 34, 35, 37, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 55, 56, 57,
    58, 59, 60, 61, 62, 63, 64, 65, 66, 68, 69, 70, 71, 72, 74, 75, 76, 77, 80, 82, 89, 98, 99,
    100, 112, 207, 250, 268, 518, 830, 1297,
)
"""The seeds of the vector (chosen as ``vectors/generated.json``'s spec says)."""

OUTSIDE_VECTOR = Path(__file__).parent / "vectors" / "generated_outside.json"
OUTSIDE_SEEDS: tuple[int, ...] = (
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 24, 25, 26, 27, 42, 47,
    55, 58, 75, 91, 97, 102, 110, 112, 130, 136, 173, 177, 191, 193,
)
"""The seeds of record 0023's family (chosen as ``vectors/generated_outside.json``'s
spec says)."""


def without(messages: list[tuple[str, str, str, list[str]]], dropped: set[str]) -> list[tuple[str, str, str, list[str]]]:
    """*messages* without the ``in`` of the parameters *dropped*.  A protocol
    with an ``@external`` parameter has an ``@external`` key (record 0042), so
    a draw whose entry key is minted drops the ``@external`` parameters it
    drew, after drawing, from the same random numbers.  The verifier gave
    every role every external value from the start, so their ``in`` never
    disabled a message: the protocol enables what it enabled before."""
    return [(m, s, r, [x for x in body if x.split()[1].rstrip(";") not in dropped]) for m, s, r, body in messages]


def charter(seed: int) -> str:
    """The charter source of the protocol *seed* draws, named ``G``."""
    rng = random.Random(seed)
    roles = ROLES[: rng.choice([2, 3, 3, 3, 4])]
    ext_key = rng.random() < 0.3
    levels = 1 if rng.random() < 0.2 else 2
    finite = rng.choice([0, 0, 0, 2, 3]) if levels == 2 else 0
    task = [f"o{i}" for i in range(rng.choice([0, 1, 1, 2, 2, 3]))]
    rnd = [f"i{i}" for i in range(rng.choice([0, 1, 1, 2]) if levels == 2 else 0)]
    ext = [f"e{i}" for i in range(rng.choice([0, 0, 1, 1, 2]))]
    keyless = rng.random() < 0.08
    free = ["k0"] if keyless else []
    marks: dict[str, str] = {}
    for x in task + rnd:
        u = rng.random()
        if u < 0.15:
            marks[x] = " @private"
        elif u < 0.35:
            marks[x] = " @nilable"
    count = rng.randint(3, 8)

    def pair() -> tuple[str, str]:
        s = rng.choice(roles)
        return s, rng.choice([x for x in roles if x != s])

    def drawn(names: list[str], cut_in: float, cut_nil: float, external: bool) -> list[str]:
        """``in`` or ``nil`` for some of *names*, as the outside parameters
        and ``k0`` are drawn; an *external* one is ``in`` where the draw gives
        ``nil`` (record 0026)."""
        out: list[str] = []
        for x in names:
            u = rng.random()
            if u < cut_in or (external and u < cut_nil):
                out.append(f"in {x};")
            elif u < cut_nil:
                out.append(f"nil {x};")
        return out

    def adorn(names: list[str], pin: float, pout: float, pnil: float) -> list[str]:
        out: list[str] = []
        for x in names:
            u = rng.random()
            if u < pin:
                out.append(f"in {x};")
            elif u < pin + pout:
                out.append(f"out {x};")
            elif u < pin + pout + pnil:
                out.append(f"nil {x};")
        return out

    def outside() -> list[str]:
        return drawn(ext, 0.3, 0.34, True) + drawn(free, 0.25, 0.35, False)

    messages: list[tuple[str, str, str, list[str]]] = []
    if not ext_key:
        for j in range(2 if rng.random() < 0.2 else 1):
            s, r = pair()
            messages.append((f"Open{j}", s, r, ["out id;", *adorn(task, 0.05, 0.4, 0.1), *outside()]))
    if levels == 2:
        for j in range(2 if rng.random() < 0.25 else 1):
            s, r = pair()
            body = ["in id;", "out r;", *adorn(task, 0.25, 0.0, 0.15), *adorn(rnd, 0.05, 0.35, 0.1), *outside()]
            messages.append((f"Start{j}", s, r, body))
    if keyless:
        s, r = pair()
        messages.append(("K", s, r, ["out k0;"]))
    while len(messages) < count:
        s, r = pair()
        n = len(messages)
        if levels == 1 or rng.random() < 0.4:
            messages.append((f"T{n}", s, r, ["in id;", *adorn(task, 0.3, 0.3, 0.15), *outside()]))
        else:
            body = ["in id;", "in r;", *adorn(task, 0.3, 0.0, 0.15), *adorn(rnd, 0.3, 0.3, 0.15), *outside()]
            messages.append((f"R{n}", s, r, body))
    rival = rng.random() < 0.25 and bool(task) and len(roles) >= 3
    if rival:
        for s in rng.sample(list(roles), 2):
            r = rng.choice([x for x in roles if x != s])
            messages.append((f"X{len(messages)}", s, r, ["in id;", f"out {task[0]};", *adorn(task[1:], 0.3, 0.0, 0.15)]))

    def name(adornment: str) -> str:
        return adornment.split()[1].rstrip(";")

    produced = {name(x) for *_, body in messages for x in body if x.startswith("out ")}
    used_ext = {name(x) for *_, body in messages for x in body} & set(ext)
    if not ext_key:
        messages, used_ext = without(messages, used_ext), set()
    keep = [x for x in task + rnd + free if x in produced or rng.random() < 0.05]
    names = set(keep) | used_ext | {"id", "r"}
    messages = [(m, s, r, [x for x in body if name(x) in names]) for m, s, r, body in messages]
    carried = {name(x) for *_, body in messages for x in body}
    keep = [x for x in keep if x in carried]

    rtype = "String" if not finite else " | ".join(f'"v{i}"' for i in range(1, finite + 1))
    bindings = [f"id: String @key{' @external' if ext_key else ''};"]
    if levels == 2:
        bindings.append(f"r: {rtype} @key;")
    bindings += [f"{x}: String{marks.get(x, '')};" for x in keep]
    bindings += [f"{x}: String @external;" for x in sorted(used_ext)]
    lines = [
        "protocol G {",
        f"  roles {{ {' '.join(f'{x}: Agent;' for x in roles)} }}",
        f"  bindings {{ {' '.join(bindings)} }}",
        "  messages {",
        *(f"    {s} -> {r}.{m} {{ {' '.join(body)} }}" for m, s, r, body in messages),
        "  }",
        "}",
    ]
    return "\n".join(lines) + "\n"


def outside(seed: int) -> str:
    """The charter source of the protocol of record 0023's shape *seed* draws,
    named ``G``: two to four roles; an ``@external`` key ``t`` and a key ``r``
    minted under it, of type ``String`` or of an enumeration of one to three
    values; one message ``Start`` that takes ``t`` and mints ``r`` (two, one
    time in three); one to three parameters ``i``, each ``@private`` or
    ``@nilable`` at times; up to two ``@external`` parameters ``e``; two to
    six messages in all, each carrying both keys, each parameter ``in``,
    ``out`` or ``nil`` at random (an ``@external`` one ``in``), and with three roles or more at times two
    rival producers ``X`` of ``i0``.  Every parameter's home is both keys, so
    record 0013 holds by construction.  Drawn from its own seeds, apart from
    :func:`charter`'s."""
    rng = random.Random(seed)
    roles = ROLES[: rng.choice([2, 2, 3, 3, 4])]
    finite = rng.choice([0, 0, 0, 1, 2, 3])
    rnd = [f"i{i}" for i in range(rng.choice([1, 2, 2, 3]))]
    ext = [f"e{i}" for i in range(rng.choice([0, 1, 1, 2]))]
    marks: dict[str, str] = {}
    for x in rnd:
        u = rng.random()
        if u < 0.15:
            marks[x] = " @private"
        elif u < 0.4:
            marks[x] = " @nilable"
    count = rng.randint(2, 6)

    def pair() -> tuple[str, str]:
        s = rng.choice(roles)
        return s, rng.choice([x for x in roles if x != s])

    def adorn(names: list[str], pin: float, pout: float, pnil: float) -> list[str]:
        out: list[str] = []
        for x in names:
            u = rng.random()
            if u < pin:
                out.append(f"in {x};")
            elif u < pin + pout:
                out.append(f"out {x};")
            elif u < pin + pout + pnil:
                out.append(f"nil {x};")
        return out

    messages: list[tuple[str, str, str, list[str]]] = []
    for j in range(2 if rng.random() < 1 / 3 else 1):
        s, r = pair()
        messages.append((f"Start{j}", s, r, ["in t;", "out r;", *adorn(rnd, 0.0, 0.4, 0.15), *adorn(ext, 0.4 + 0.0 + 0.1, 0.0, 0.0)]))
    while len(messages) < count:
        s, r = pair()
        body = ["in t;", "in r;", *adorn(rnd, 0.3, 0.3, 0.2), *adorn(ext, 0.3 + 0.0 + 0.1, 0.0, 0.0)]
        messages.append((f"R{len(messages)}", s, r, body))
    if rng.random() < 0.25 and len(roles) >= 3:
        for s in rng.sample(list(roles), 2):
            r = rng.choice([x for x in roles if x != s])
            messages.append((f"X{len(messages)}", s, r, ["in t;", "in r;", "out i0;"]))

    def name(adornment: str) -> str:
        return adornment.split()[1].rstrip(";")

    produced = {name(x) for *_, body in messages for x in body if x.startswith("out ")}
    used_ext = {name(x) for *_, body in messages for x in body} & set(ext)
    keep = [x for x in rnd if x in produced]
    names = set(keep) | used_ext | {"t", "r"}
    messages = [(m, s, r, [x for x in body if name(x) in names]) for m, s, r, body in messages]

    rtype = "String" if not finite else " | ".join(f'"v{i}"' for i in range(1, finite + 1))
    bindings = ["t: String @key @external;", f"r: {rtype} @key;"]
    bindings += [f"{x}: String{marks.get(x, '')};" for x in keep]
    bindings += [f"{x}: String @external;" for x in sorted(used_ext)]
    lines = [
        "protocol G {",
        f"  roles {{ {' '.join(f'{x}: Agent;' for x in roles)} }}",
        f"  bindings {{ {' '.join(bindings)} }}",
        "  messages {",
        *(f"    {s} -> {r}.{m} {{ {' '.join(body)} }}" for m, s, r, body in messages),
        "  }",
        "}",
    ]
    return "\n".join(lines) + "\n"


CHAIN_LEVELS = ("id", "r", "q", "u")
"""The keys of a drawn chain, the task's first."""


def chained(seed: int) -> str:
    """The charter source of the chain *seed* draws, named ``G`` (record 0024,
    issue 114 step 1): three or four roles; three keys ``id``, ``r``, ``q``
    (four, with ``u``, one time in three), ``id`` minted by an entry message
    ``Open`` or ``@external`` (three times in ten), each key below it of type
    ``String`` or, one time in three, of an enumeration of two or three
    values; at each depth ``d`` below the task one message ``M`` that takes
    the keys above and mints the key of ``d`` (two, at times, from different
    senders), and up to two parameters of each depth, ``@private`` or
    ``@nilable`` at times; up to one ``@external`` parameter ``e``, kept only
    with ``id`` ``@external`` (record 0042, :func:`without`); three to
    six further messages, each at a depth drawn, taking every key to it, with
    the parameters of its depth ``in``, ``out`` or ``nil`` and those above
    ``in`` or ``nil``; with three roles or more at times two rival producers
    ``X`` of a parameter.  A parameter is bound only at its own depth and
    read only at its depth or below, so record 0013 holds by construction.
    Drawn from its own seeds, apart from :func:`charter`'s and
    :func:`outside`'s."""
    rng = random.Random(seed)
    roles = ROLES[: rng.choice([3, 3, 4])]
    depth = 3 if rng.random() < 1 / 3 else 2
    keys = CHAIN_LEVELS[: depth + 1]
    ext_key = rng.random() < 0.3
    finite = {k: rng.choice([2, 3]) if rng.random() < 1 / 3 else 0 for k in keys[1:]}
    params = [[f"{'oijl'[d]}{n}" for n in range(rng.choice([0, 1, 1, 2]))] for d in range(depth + 1)]
    ext = [f"e{n}" for n in range(rng.choice([0, 0, 1]))]
    marks: dict[str, str] = {}
    for x in (x for level in params for x in level):
        u = rng.random()
        if u < 0.1:
            marks[x] = " @private"
        elif u < 0.3:
            marks[x] = " @nilable"

    def pair() -> tuple[str, str]:
        s = rng.choice(roles)
        return s, rng.choice([x for x in roles if x != s])

    def body(d: int, mint: bool) -> list[str]:
        """The parameters of a message at depth *d*: the keys, those of the
        depths above ``in`` or ``nil``, its own ``in`` (none for a mint),
        ``out`` or ``nil``, the outside ones ``in``."""
        out = [f"in {k};" for k in keys[: d if mint else d + 1]]
        if mint:
            out.append(f"out {keys[d]};")
        for level in params[:d]:
            for x in level:
                u = rng.random()
                if u < 0.2:
                    out.append(f"in {x};")
                elif u < 0.28:
                    out.append(f"nil {x};")
        for x in params[d]:
            u = rng.random()
            if u < (0 if mint else 0.2):
                out.append(f"in {x};")
            elif u < 0.6:
                out.append(f"out {x};")
            elif u < 0.68:
                out.append(f"nil {x};")
        for x in ext:
            if rng.random() < 0.35:
                out.append(f"in {x};")
        return out

    messages: list[tuple[str, str, str, list[str]]] = []
    if not ext_key:
        s, r = pair()
        messages.append(("Open", s, r, body(0, True)))
    for d in range(1, depth + 1):
        for n in range(2 if rng.random() < 0.2 else 1):
            s, r = pair()
            messages.append((f"M{d}{n}", s, r, body(d, True)))
    for _ in range(rng.randint(3, 6)):
        s, r = pair()
        d = rng.randint(0, depth)
        messages.append((f"T{len(messages)}", s, r, body(d, False)))
    rivals = [(d, level[0]) for d, level in enumerate(params) if level]
    if rivals and rng.random() < 0.25:
        d, x = rng.choice(rivals)
        for s in rng.sample(list(roles), 2):
            r = rng.choice([y for y in roles if y != s])
            messages.append((f"X{len(messages)}", s, r, [*(f"in {k};" for k in keys[: d + 1]), f"out {x};"]))

    def name(adornment: str) -> str:
        return adornment.split()[1].rstrip(";")

    produced = {name(x) for *_, b in messages for x in b if x.startswith("out ")}
    used_ext = {name(x) for *_, b in messages for x in b} & set(ext)
    if not ext_key:
        messages, used_ext = without(messages, used_ext), set()
    keep = [x for level in params for x in level if x in produced]
    names = set(keep) | used_ext | set(keys)
    messages = [(m, s, r, [x for x in b if name(x) in names]) for m, s, r, b in messages]

    def datatype(k: str) -> str:
        return " | ".join(f'"v{n}"' for n in range(1, finite[k] + 1)) if finite.get(k) else "String"

    bindings = [f"id: String @key{' @external' if ext_key else ''};"]
    bindings += [f"{k}: {datatype(k)} @key;" for k in keys[1:]]
    bindings += [f"{x}: String{marks.get(x, '')};" for x in keep]
    bindings += [f"{x}: String @external;" for x in sorted(used_ext)]
    lines = [
        "protocol G {",
        f"  roles {{ {' '.join(f'{x}: Agent;' for x in roles)} }}",
        f"  bindings {{ {' '.join(bindings)} }}",
        "  messages {",
        *(f"    {s} -> {r}.{m} {{ {' '.join(b)} }}" for m, s, r, b in messages),
        "  }",
        "}",
    ]
    return "\n".join(lines) + "\n"


SIBLING_TYPES = ('"v1"', '"v1" | "v2"', '"v1" | "v2" | "v3"', "String")
"""The types a drawn kind's key takes: an enumeration of one to three values,
or ``String``."""


def siblings(seed: int) -> str:
    """The charter source of two kinds of round under one task that *seed*
    draws, named ``G`` (record 0025, issue 135 step 1), drawn as
    ``experiments/key_shapes/wide_corpus.py``'s ``siblings`` draws: three or
    four roles; a task key ``t``, minted by an entry message ``Open`` or
    ``@external`` (one time in two); two keys ``r`` and ``s``, each of a type
    of :data:`SIBLING_TYPES`; at times (one in three) a task-level
    ``request``, produced by ``Open`` or, with ``t`` external, by
    ``Supply``; ``Row`` takes ``t`` and the request and mints ``r``,
    ``Column`` takes ``t`` (and the request, one time in two) and mints
    ``s``; then for one kind, drawn, one of: a second minter of its key from
    another role, two rival producers of a fact of its rounds, a ``Close``
    whose fact an ``Answer`` must not know, an ``Answer``, a ``Forward`` of
    the request to another role, or nothing; every role no message names is
    sent a ``Notify`` of ``t`` and ``r``.  Record 0013 holds by
    construction.  Drawn from its own seeds, apart from the other
    families'."""
    rng = random.Random(seed)
    roles = ROLES[: rng.choice([3, 4])]
    a, b, c, *rest = rng.sample(roles, len(roles))
    d = rest[0] if rest else a
    external = rng.random() < 0.5
    bindings = [f"t: String @key{' @external' if external else ''};"]
    bindings += [f"{k}: {rng.choice(SIBLING_TYPES)} @key;" for k in ("r", "s")]
    messages: list[str] = []
    named: set[str] = set()

    def send(sender: str, receiver: str, name: str, *params: str) -> None:
        messages.append(f"    {sender} -> {receiver}.{name} {{ {' '.join(params)} }}")
        named.update((sender, receiver))

    shared: tuple[str, ...] = ()
    if rng.random() < 1 / 3:
        bindings.append("request: String;")
        shared = ("request",)
    if not external:
        send(a, b, "Open", "out t;", *(f"out {x};" for x in shared))
    elif shared:
        send(a, b, "Supply", "in t;", "out request;")
    row_sender, col_sender = rng.choice((a, b)), rng.choice((a, b))
    row_receiver = rng.choice([x for x in roles if x != row_sender])
    col_receiver = rng.choice([x for x in roles if x != col_sender])
    send(row_sender, row_receiver, "Row", "in t;", *(f"in {x};" for x in shared), "out r;")
    col_shared = shared if rng.random() < 0.5 else ()
    send(col_sender, col_receiver, "Column", "in t;", *(f"in {x};" for x in col_shared), "out s;")
    k, sender, receiver = rng.choice((("r", row_sender, row_receiver), ("s", col_sender, col_receiver)))
    keys = ("in t;", f"in {k};")
    mode = rng.randrange(6)
    if mode == 0:
        send(receiver, sender, "OtherMint", "in t;", f"out {k};")
    elif mode == 1:
        bindings.append("done: String;")
        send(sender, receiver, "First", *keys, "out done;")
        send(receiver, sender, "Rival", *keys, "out done;")
    elif mode == 2:
        bindings += ["closed: String @nilable;", "answer: String;"]
        send(receiver, sender, "Close", *keys, "out closed;")
        send(receiver, sender, "Answer", *keys, "nil closed;", "out answer;")
    elif mode == 3:
        bindings.append("answer: String;")
        send(receiver, sender, "Answer", *keys, *(f"in {x};" for x in shared), "out answer;")
    elif mode == 4 and shared:
        send(sender, rng.choice([x for x in (c, d) if x != sender]), "Forward", *keys, "in request;")
    for role in [x for x in roles if x not in named]:
        send(row_receiver, role, f"Notify{role.upper()}", "in t;", "in r;")
    lines = [
        "protocol G {",
        f"  roles {{ {' '.join(f'{x}: Agent;' for x in roles)} }}",
        f"  bindings {{ {' '.join(bindings)} }}",
        "  messages {",
        *messages,
        "  }",
        "}",
    ]
    return "\n".join(lines) + "\n"


def expect(seed: int, draw: Callable[[int], str] = charter) -> dict[str, Any]:
    """The vector's case for *seed*: its protocol, as *draw* draws it, and the
    verdicts :func:`verdicts` gives it at :data:`BUDGET`."""
    text = draw(seed)
    safety, liveness = verdicts(compile_charter(text)["G"], max_states=BUDGET)
    return {
        "seed": seed,
        "protocol": {"charter": text.splitlines()},
        "safety": {"verdict": str(safety.verdict), "by": str(safety.by)},
        "liveness": {
            "verdict": str(liveness.verdict),
            "rests": None if liveness.rests is None else str(liveness.rests),
            "reason": None if liveness.reason is None else str(liveness.reason),
            "by": str(liveness.by),
        },
    }


SPEC = (
    "Covered protocols drawn by tests/wire/generated.py, one per seed, and the verdicts "
    "flint.verifier.search.verdicts gives each at the budget (record 0021, issue 109 step 5). "
    "Written by `python tests/wire/generated.py`, never by hand. The seeds are the smallest of 1 to "
    "3,000 whose protocol compiles, is covered, and stays within the budget, that give every way "
    "and outcome at least four times where the generator gives that many."
)


OUTSIDE_SPEC = (
    "Protocols of record 0023's shape drawn by tests/wire/generated.py's outside, one per seed, and the "
    "verdicts flint.verifier.search.verdicts gives each at the budget. Written by `python tests/wire/generated.py`, "
    "never by hand. The seeds are the smallest of 1 to 1,000 that give each outcome (safe and live, safe and not "
    "live by the bound, safe and not live exact, unsafe), with an unlimited and with a finite round key, six times "
    "where the generator gives that many; not live exact comes only with a finite key."
)


CHAIN_VECTOR = Path(__file__).parent / "vectors" / "chains.json"
CHAIN_LIMIT = 5_000
"""The states the machine and the rules may each hold for one case of
``vectors/chains.json``."""
CHAIN_PICK = 2_500
"""The states within which a drawn chain's capacities are taken."""
CHAIN_CAPACITIES: dict[int, tuple[tuple[int, ...], ...]] = {
    2: ((2, 1), (1, 2), (2, 2), (1, 3), (3, 1), (2, 3), (3, 2)),
    3: ((2, 1, 1), (1, 2, 1), (1, 1, 2), (2, 2, 1), (2, 1, 2), (1, 2, 2), (2, 2, 2)),
}
"""The capacities tried for a drawn chain, by its number of round keys, in
order: the first three within :data:`CHAIN_PICK` are pinned."""
CHAIN_SEEDS: tuple[int, ...] = (
    9, 11, 27, 30, 31, 34, 38, 40, 44, 49, 54, 55, 56, 57, 63, 64, 70, 71, 75, 77, 79, 80, 81, 83, 85, 89, 90,
    91, 94, 95, 98, 100, 102, 121, 172, 180, 183, 197, 217, 242,
)
"""The seeds of the chain family (chosen as ``vectors/chains.json``'s spec says)."""

NAMED_CHAINS: dict[str, tuple[dict[str, Any], tuple[tuple[int, ...], ...]]] = {
    "ThreeLevels": ({"vector": "rounds.json"}, ((1, 1), (1, 2), (2, 1), (1, 3))),
    "DoneStuck": ({"vector": "history.json"}, ((1, 1), (1, 2), (2, 1), (2, 2), (3, 2))),
    "NewPrefix": (
        {
            "charter": [
                "protocol NewPrefix {",
                "  roles { a: Agent; b: Agent; }",
                "  bindings { t: String @key; r: String @key; q: String @key; }",
                "  messages {",
                "    a -> b.Open { out t; }",
                "    a -> b.Round { in t; out r; }",
                "    a -> b.Leaf { in t; in r; out q; }",
                "  }",
                "}",
            ]
        },
        ((1, 1), (1, 2), (2, 1), (2, 2), (2, 3)),
    ),
    "HiddenBad": (
        {
            "charter": [
                "protocol HiddenBad {",
                "  roles { a: Agent; b: Agent; }",
                "  bindings { t: String @key; r: String @key; q: String @key; d: String; }",
                "  messages {",
                "    a -> b.Open { out t; }",
                "    a -> b.Round { in t; out r; }",
                "    a -> b.Good { in t; in r; out q; out d; }",
                "    a -> b.Bad { in t; in r; out q; }",
                "  }",
                "}",
            ]
        },
        ((1, 1), (1, 2), (2, 1), (2, 2)),
    ),
    "FiniteUnderTwo": (
        {
            "charter": [
                "protocol FiniteUnderTwo {",
                "  roles { a: Agent; b: Agent; }",
                "  bindings { t: String @key; r: String @key; s: Boolean @key; bit: String; }",
                "  messages {",
                "    a -> b.Open { out t; }",
                "    a -> b.Round { in t; out r; }",
                "    a -> b.Start { in t; in r; out s; }",
                "    b -> a.Step { in t; in r; in s; out bit; }",
                "  }",
                "}",
            ]
        },
        ((1, 1), (1, 2), (2, 1), (2, 2)),
    ),
    "Development": ({"vector": "rounds.json"}, ((1,), (2,))),
    "StopOther": ({"vector": "rounds.json"}, ((1,), (2,))),
    "CompletionAlone": ({"vector": "liveness.json"}, ((1,), (2,))),
    "SiblingKeys": ({"vector": "history.json"}, ((1, 1), (2, 1), (1, 2), (2, 2), (3, 3))),
    "Listing14": (
        {
            "charter": [
                "protocol Listing14 {",
                "  roles { seller: Agent; buyer: Agent; }",
                "  bindings {",
                "    id: String @external @key; qID: String @key; aID: String @key;",
                "    qItem: String; qPrice: String; aItem: String; aPrice: String;",
                "  }",
                "  messages {",
                "    seller -> buyer.Quote { in id; out qID; out qItem; out qPrice; }",
                "    buyer -> seller.Accept { in id; out aID; out aItem; out aPrice; }",
                "  }",
                "}",
            ]
        },
        ((1, 1), (2, 2)),
    ),
    "SiblingGate": (
        {
            "charter": [
                "protocol SiblingGate {",
                "  roles { a: Agent; b: Agent; }",
                "  bindings { t: String @key; r: String @key; s: String @key; lock: String @nilable; }",
                "  messages {",
                "    a -> b.Open { out t; }",
                "    a -> b.Quote { in t; out r; }",
                "    a -> b.Accept { in t; out s; nil lock; }",
                "    a -> b.Close { in t; out lock; }",
                "  }",
                "}",
            ]
        },
        ((1, 1), (2, 1), (1, 2), (2, 2)),
    ),
    "TwoKinds": ({"vector": "chain_safety.json"}, ((1, 1), (2, 2))),
    "RelayRows": (
        {
            "charter": [
                "protocol RelayRows {",
                "  roles { a: Agent; b: Agent; c: Agent; }",
                "  bindings {",
                "    t: String @key @external; r: String @key; s: String @key;",
                "    p1: String; p2: String; z: String; u: String; u2: String; q: String;",
                "  }",
                "  messages {",
                "    a -> c.Supply { in t; out p1; out p2; }",
                "    c -> a.MintR { in t; in p1; in p2; out r; }",
                "    c -> b.Tell { in t; in r; }",
                "    b -> c.R1 { in t; in r; in p1; out z; }",
                "    b -> c.R2 { in t; in r; in p2; out z; }",
                "    a -> b.MintS { in t; out s; }",
                "    a -> b.C1 { in t; in s; in p1; out u; }",
                "    a -> b.C2 { in t; in s; in p2; out u2; }",
                "    a -> c.Rival { in t; in s; out q; }",
                "    b -> a.Act { in t; in s; in p1; in p2; nil u; nil u2; out q; }",
                "  }",
                "}",
            ]
        },
        ((1, 1),),
    ),
}
"""The named chains of ``vectors/chains.json``, and the protocols of two kinds
of round under one task (record 0025: ``SiblingKeys``, BSPL's Listing 14 with
its ``id`` supplied, ``SiblingGate``, ``TwoKinds`` and ``RelayRows``, the
texts of ``experiments/key_shapes/fixed_corpus.py`` and ``check_shapes.py``),
each with its protocol (or the vector that holds it) and the capacities it is
held to: each round key's, in :func:`tests.wire.checks.chain`'s order."""

SIBLING_CAPACITIES: tuple[tuple[int, int], ...] = ((1, 1), (2, 1), (1, 2), (2, 2))
"""The capacities of a drawn protocol of two kinds, ``r``'s and ``s``'s, each
pinned where it fits the key's type."""
SIBLING_SEEDS: tuple[int, ...] = (
    1, 2, 3, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31,
    32, 33, 34, 36, 37, 38, 39, 40, 43, 44, 46,
)
"""The seeds of the family of two kinds (chosen as ``vectors/chains.json``'s
spec says)."""

CHAIN_SPEC = (
    "The machine with nested rounds of record 0024 (issue 114 step 1) at fixed capacities, read by "
    "tests/wire/test_chains.py and crates/flint-wire/tests/chains.rs. Each case names a chain of keys and its "
    "levels: each round key, the first under the task, with how many children every parent has of it. 'expect' "
    "gives the numbers of the graph of the machine at those capacities, as tests/wire/checks.py's machine_graph "
    "walks it: the states reached, those at which some enabled candidate is a conflict, those done, and those from "
    "which a done state can be reached. The Python plane also walks the rules as code (rules_graph) and requires the "
    "same sets of states. 'cases' are named chains: ThreeLevels, DoneStuck, the proofs' NewPrefix and HiddenBad, "
    "FiniteUnderTwo (a finite key under two parents), and three tasks with rounds, a chain of depth one. 'generated' "
    "are chains drawn by tests/wire/generated.py's chained from its own seeds: the smallest of 1 to 700 whose "
    "protocol compiles, passes record 0013, is a chain the rounds module reads without a breach, whose deepest level "
    "a run reaches with one child at every level, and of whose capacities in CHAIN_CAPACITIES at least two stay "
    "within 2,500 states; the first 28 of three keys and the first 12 of four, each at the first three such "
    "capacities. Cases of two kinds of round under one task (record 0025, issue 135 step 1) name 'kinds' in place "
    "of 'levels': the two round keys in the protocol's order of keys, each with how many children the task has of "
    "it. The named ones are SiblingKeys, Listing14 (BSPL's Listing 14 with its id supplied), SiblingGate, TwoKinds "
    "and RelayRows. 'siblings' are protocols of two kinds drawn by tests/wire/generated.py's siblings from its own "
    "seeds: the smallest 40 of 1 to 200 at which at least two of SIBLING_CAPACITIES fit the types of the keys and "
    "every one that fits stays within 'limit' states, each at every capacity that fits. 'limit' is the states each "
    "walk may hold. Written by `python -m tests.wire.checks`, never by hand."
)


CHAIN_SAFETY_VECTOR = Path(__file__).parent / "vectors" / "chain_safety.json"
CHAIN_SAFETY_BUDGET = 50_000
"""The candidate supports each point of a series of ``vectors/chain_safety.json``
may try: a deployment's (:data:`flint.verifier.search.MAX_STATES`)."""

RELAY_ROWS_BUDGET = 300_000
"""The candidate supports ``RelayRows`` may try at a point.  The search for a
conflict tries the pairs of messages in the protocol's order, which is the
order of names, and counts over all pairs.  In that order the conflict of
``RelayRows`` at (2, 2) is found after 255,213 candidate supports: a pair
with no conflict comes first.  At the budget of a deployment the search
stops before it finds the conflict, and the verdict is ``bounded``."""

CHAIN_SAFETY_PROTOCOLS: dict[str, dict[str, Any]] = {
    **{
        name: {"vector": "rounds.json"}
        for name in json.loads((Path(__file__).parent / "vectors" / "rounds.json").read_text())["protocols"]
    },
    "DoneStuck": {"vector": "history.json"},
    "NewPrefix": {"vector": "chains.json"},
    "HiddenBad": {"vector": "chains.json"},
    "FiniteUnderTwo": {"vector": "chains.json"},
    "NeedThree": {
        "charter": [
            "protocol NeedThree {",
            "  roles { a: Agent; b: Agent; c: Agent; }",
            "  bindings { t: String @key @external; r: String @key; q: String @key;",
            "    p1: String; p2: String; p3: String; z: String; g: String; }",
            "  messages {",
            "    a -> b.Round { in t; out r; out p1; out p2; out p3; }",
            "    a -> b.Step { in t; in r; out q; }",
            "    b -> c.B1 { in t; in r; in q; in p1; out z; }",
            "    b -> c.B2 { in t; in r; in q; in p2; out z; }",
            "    b -> c.B3 { in t; in r; in q; in p3; out z; }",
            "    c -> a.Act { in t; in r; in p1; in p2; in p3; out g; }",
            "    a -> b.Rival { in t; in r; out g; }",
            "  }",
            "}",
        ]
    },
    "MintTwice": {
        "charter": [
            "protocol MintTwice {",
            "  roles { a: Agent; b: Agent; }",
            "  bindings { t: String @key; r: String @key; q: String @key; }",
            "  messages {",
            "    a -> b.Open { out t; }",
            "    a -> b.Round { in t; out r; }",
            "    a -> b.StepA { in t; in r; out q; }",
            "    b -> a.StepB { in t; in r; out q; }",
            "  }",
            "}",
        ]
    },
    "MintTwiceOne": {
        "charter": [
            "protocol MintTwiceOne {",
            "  roles { a: Agent; b: Agent; }",
            '  bindings { t: String @key; r: String @key; q: "v1" @key; }',
            "  messages {",
            "    a -> b.Open { out t; }",
            "    a -> b.Round { in t; out r; }",
            "    a -> b.StepA { in t; in r; out q; }",
            "    b -> a.StepB { in t; in r; out q; }",
            "  }",
            "}",
        ]
    },
    "OutOfOrder": {
        "charter": [
            "protocol OutOfOrder {",
            "  roles { a: Agent; b: Agent; }",
            "  bindings { q: String @key; r: String @key; t: String @key; x: String; }",
            "  messages {",
            "    a -> b.Open { out t; }",
            "    a -> b.Round { in t; out r; }",
            "    a -> b.Step { in t; in r; out q; }",
            "    b -> a.Done { in t; in r; in q; out x; }",
            "  }",
            "}",
        ]
    },
    "GivenDeepValue": {
        "charter": [
            "protocol GivenDeepValue {",
            "  roles { a: Agent; b: Agent; }",
            "  bindings { q: String @key; r: String @key; t: String @key @external; e: String @external; x: String; }",
            "  messages {",
            "    a -> b.Round { in t; out r; }",
            "    a -> b.Step { in t; in r; out q; }",
            "    b -> a.Done { in t; in r; in q; in e; out x; }",
            "  }",
            "}",
        ]
    },
    "TwoKinds": {
        "charter": [
            "protocol TwoKinds {",
            "  roles { a: Agent; b: Agent; }",
            "  bindings { t: String @key; r: String @key; s: String @key; }",
            "  messages {",
            "    a -> b.Open { out t; }",
            "    a -> b.Row { in t; out r; }",
            "    b -> a.Column { in t; out s; }",
            "  }",
            "}",
        ]
    },
    "NullRelay": {
        "charter": [
            "protocol NullRelay {",
            "  roles { a: Agent; b: Agent; }",
            "  bindings { t: String @key; r: String @key; s: String @key; lock: String; p: Boolean?; q: String; }",
            "  messages {",
            "    a -> b.Open { out t; out lock; }",
            "    a -> b.P0 { in t; nil lock; out p; }",
            "    a -> b.P1 { in t; nil lock; out p; }",
            "    a -> b.P2 { in t; out p; }",
            "    a -> b.Round { in t; out r; }",
            "    a -> b.Leaf { in t; in r; out s; }",
            "    a -> b.X { in t; in r; in s; out q; }",
            "    b -> a.Y { in t; in r; in s; in p; out q; }",
            "  }",
            "}",
        ]
    },
    "ThreeKinds": {
        "charter": [
            "protocol ThreeKinds {",
            "  roles { a: Agent; b: Agent; }",
            "  bindings { t: String @key; r: String @key; q: String @key; s: String @key; }",
            "  messages {",
            "    a -> b.Open { out t; }",
            "    a -> b.R { in t; out r; }",
            "    a -> b.Q { in t; out q; }",
            "    a -> b.S { in t; out s; }",
            "  }",
            "}",
        ]
    },
    "SiblingKeys": {"vector": "history.json"},
    "Listing14": {"vector": "chains.json"},
    "SiblingGate": {"vector": "chains.json"},
    "RelayRows": {"vector": "chains.json"},
    "RelayStop": {
        "charter": [
            "protocol RelayStop {",
            "  roles { a: Agent; b: Agent; c: Agent; }",
            "  bindings {",
            "    t: String @key @external; r: String @key; s: String @key;",
            "    p1: String; p2: String; z: String; u: String @nilable; u2: String @nilable;",
            "    k: String @nilable; v: String;",
            "  }",
            "  messages {",
            "    a -> c.Supply { in t; out p1; out p2; }",
            "    c -> a.MintR { in t; in p1; in p2; out r; }",
            "    c -> b.Tell { in t; in r; }",
            "    b -> c.R1 { in t; in r; in p1; out z; }",
            "    b -> c.R2 { in t; in r; in p2; out z; }",
            "    a -> b.MintS { in t; out s; }",
            "    a -> b.C1 { in t; in s; in p1; out u; }",
            "    a -> b.C2 { in t; in s; in p2; out u2; }",
            "    b -> a.Stop { in t; in s; in p1; in p2; nil u; nil u2; out k; }",
            "    a -> b.Fin { in t; in s; nil k; out v; }",
            "  }",
            "}",
        ]
    },
    "AliasTeacher": {
        "charter": [
            "protocol AliasTeacher {",
            "  roles { a: Agent; c: Agent; d: Agent; }",
            '  bindings { t: String @key; r: "one" @key; s: "one" @key; p: String; }',
            "  messages {",
            "    a -> d.Open { out t; out p; }",
            "    a -> d.RowA { in t; out r; }",
            "    a -> c.Column { in t; in p; out s; }",
            "    c -> d.RowB { in t; out r; }",
            "  }",
            "}",
        ]
    },
    "AliasBlocker": {
        "charter": [
            "protocol AliasBlocker {",
            "  roles { a: Agent; c: Agent; d: Agent; }",
            '  bindings { t: String @key; r: "one" @key; s: "one" @key; p: String; }',
            "  messages {",
            "    a -> d.Open { out t; out p; }",
            "    a -> d.RowA { in t; out r; }",
            "    a -> c.Column { in t; in p; out s; }",
            "    c -> d.RowB { in t; nil p; out r; }",
            "  }",
            "}",
        ]
    },
}
"""The protocols of ``vectors/chain_safety.json``: every protocol of
``vectors/rounds.json``, the named chains, and four of record 0024's tests of
the shape: keys bound in another order than the chain's (``OutOfOrder``, and
``GivenDeepValue``, the same with its task key ``@external`` and an
``@external`` value read at its deepest level, record 0042), two
kinds of round under one task (``TwoKinds``, not a chain) and three kinds
under one task (``ThreeKinds``, neither a chain nor two kinds; until
2026-11-26 this place was ``NeverMinted``, a first key neither minted nor
``@external``, which the model now refuses); and
``NullRelay``, a null input value relayed to a conflict (issue 114).  Then
the protocols of two kinds of round under one task of record 0025 (issue 135
step 2): ``SiblingKeys``, BSPL's Listing 14 with its ``id`` supplied,
``SiblingGate``, ``RelayRows`` and ``RelayStop`` of section 4.1 of
``docs/theory/key_shapes_proofs.md``, and a column receipt that is the rival
row minter's only teacher of the task key (``AliasTeacher``), which a ``nil``
on a parameter it carries makes the rival unable to send (``AliasBlocker``);
section 2.4's control, as ``experiments/key_shapes/sibling_support_check.py``
writes it."""

CHAIN_SAFETY_CASES: tuple[tuple[str, str, int, str], ...] = (
    ("ThreeLevels", "ThreeLevels", CHAIN_SAFETY_BUDGET,
     "unsafe: record 0024's confirmation, a conflict on g from one round with two steps"),
    ("ThreeLevels at a small budget", "ThreeLevels", 100, "the budget stops the first point: not finished"),
    ("DoneStuck", "DoneStuck", CHAIN_SAFETY_BUDGET, "safe within its bounds: one sender for every parameter"),
    ("NewPrefix", "NewPrefix", CHAIN_SAFETY_BUDGET, "safe within its bounds (part 2, section 2.5)"),
    ("HiddenBad", "HiddenBad", CHAIN_SAFETY_BUDGET, "safe within its bounds (part 2, section 2.5)"),
    ("FiniteUnderTwo", "FiniteUnderTwo", CHAIN_SAFETY_BUDGET, "safe: a finite key of two values under two parents"),
    ("NeedThree", "NeedThree", CHAIN_SAFETY_BUDGET,
     "unsafe: the second reader's chain, no conflict at one round with two steps, a conflict on g at three"),
    ("MintTwice", "MintTwice", CHAIN_SAFETY_BUDGET, "unsafe: two roles mint q under one round (R-17A-8)"),
    ("MintTwiceOne", "MintTwiceOne", CHAIN_SAFETY_BUDGET,
     "unsafe: two roles mint q under one round, q of one value, none left after the first (part 2, A3)"),
    ("OutOfOrder", "OutOfOrder", CHAIN_SAFETY_BUDGET, "safe: the chain t, r, q, its keys bound in another order"),
    ("GivenDeepValue", "GivenDeepValue", CHAIN_SAFETY_BUDGET,
     "safe: OutOfOrder with its task key @external and an @external value read at its deepest level"),
    ("KeyKnowledge", "KeyKnowledge", CHAIN_SAFETY_BUDGET, "depth one: today's series, unsafe at two rounds"),
    ("Development", "Development", CHAIN_SAFETY_BUDGET, "depth one: today's series, safe at four rounds"),
    ("StopOther", "StopOther", CHAIN_SAFETY_BUDGET, "depth one: today's series, safe at five rounds"),
    ("NullRelay", "NullRelay", CHAIN_SAFETY_BUDGET,
     "unsafe on q: Y relays p, whose value from its third producer P2 is null, while X is in flight (issue 114)"),
    ("SiblingKeys", "SiblingKeys", CHAIN_SAFETY_BUDGET, "two kinds: safe at its bounds (3, 3)"),
    ("Listing14", "Listing14", CHAIN_SAFETY_BUDGET, "two kinds: safe at its bounds (1, 1), its id supplied"),
    ("SiblingGate", "SiblingGate", CHAIN_SAFETY_BUDGET, "two kinds: safe at its bounds (3, 3)"),
    ("TwoKinds", "TwoKinds", CHAIN_SAFETY_BUDGET, "two kinds: safe at its bounds (3, 3)"),
    ("RelayRows", "RelayRows", RELAY_ROWS_BUDGET,
     "two kinds: none at (1, 1), a conflict on q at (2, 2), both kinds raised together (section 4.1)"),
    ("AliasTeacher", "AliasTeacher", CHAIN_SAFETY_BUDGET,
     "two kinds: the column receipt teaches the rival row minter t, a conflict on r (section 2.4)"),
    ("AliasBlocker", "AliasBlocker", CHAIN_SAFETY_BUDGET,
     "two kinds: the same receipt carries p, which the rival has nil, so the pair is dismissed (section 2.4)"),
)
"""The named cases of ``vectors/chain_safety.json``: name, protocol, budget, why."""

CHAIN_SAFETY_FIXED: tuple[tuple[str, tuple[int, int], int, str], ...] = (
    ("RelayRows", (1, 1), CHAIN_SAFETY_BUDGET, "none with one row and one column, no support tried"),
    ("RelayRows", (2, 1), CHAIN_SAFETY_BUDGET, "none with one column, no support tried"),
    ("RelayRows", (1, 2), 200_000, "none with one row, after every support of the pair"),
    ("RelayRows", (2, 2), RELAY_ROWS_BUDGET, "a conflict on q in 255,213 supports (section 4.1)"),
)
"""The cases of ``vectors/chain_safety.json`` at fixed capacities of two kinds:
protocol, the capacities of its two kinds, budget, why.  ``RelayRows`` at
(1, 3) to (1, 5) does not decide within 200,000 supports and is no case; the
series does not visit those points."""

CHAIN_LIVENESS_VECTOR = Path(__file__).parent / "vectors" / "chain_liveness.json"
CHAIN_LIVENESS_BUDGET = 50_000
"""The sets each point of a chain's liveness may examine in
``vectors/chain_liveness.json``: a deployment's
(:data:`flint.verifier.search.MAX_STATES`)."""

CHAIN_LIVENESS_PROTOCOLS: dict[str, dict[str, Any]] = {
    "DoneStuck": {"vector": "history.json"},
    "NewPrefix": {"vector": "chains.json"},
    "HiddenBad": {"vector": "chains.json"},
    "FiniteUnderTwo": {"vector": "chains.json"},
    "OutOfOrder": {"vector": "chain_safety.json"},
    "GivenDeepValue": {"vector": "chain_safety.json"},
    "KillDeep": {
        "charter": [
            "protocol KillDeep {",
            "  roles { a: Agent; b: Agent; c: Agent; }",
            "  bindings { t: String @key @external; r: String @key; q: String @key; f: String; k: String @nilable; }",
            "  messages {",
            "    b -> a.Round { in t; out r; }",
            "    a -> b.Step { in t; in r; out q; }",
            "    a -> c.Last { in t; in r; in q; nil k; out f; }",
            "    c -> a.Kill { in t; in r; out k; }",
            "  }",
            "}",
        ]
    },
    "Development": {"vector": "rounds.json"},
    "StopOther": {"vector": "rounds.json"},
    "SiblingKeys": {"vector": "history.json"},
    "Listing14": {"vector": "chains.json"},
    "SiblingGate": {"vector": "chains.json"},
    "RelayStop": {"vector": "chain_safety.json"},
    "RowBlocks": {
        "charter": [
            "protocol RowBlocks {",
            "  roles { a: Agent; b: Agent; c: Agent; }",
            "  bindings { t: String @key; r: String @key; s: String @key; lock: String @nilable; }",
            "  messages {",
            "    a -> b.Open { out t; }",
            "    a -> c.Lock { in t; out lock; }",
            "    c -> b.Quote { in t; in lock; out r; }",
            "    b -> a.Accept { in t; out s; nil lock; }",
            "  }",
            "}",
        ]
    },
}
"""The protocols of ``vectors/chain_liveness.json``: the named chains of
issue 114 step 3, ``KillDeep`` (the second reader's chain whose failing state
needs two steps under one round: one to teach ``c`` the round, one that
``Kill`` then blocks), and two tasks with rounds, a chain of depth one.  Then
the protocols of two kinds of round under one task of record 0025 (issue 135
step 3): ``SiblingKeys``, BSPL's Listing 14 with its ``id`` supplied,
``SiblingGate`` (a task-level ``Close`` blocks every column), ``RelayStop`` of
section 4.1 of ``docs/theory/key_shapes_proofs.md``, and ``RowBlocks``, in
which one kind of round blocks the other for good, the record's confirmation:
the row's mint ``Quote`` relays the task-level ``lock`` to ``b``, whose column
mint ``Accept`` has ``nil lock``, so once a row reaches ``b`` no column can
begin, and the task, which needs one of each (record 0022), never completes."""

CHAIN_LIVENESS_CASES: tuple[tuple[str, str, int, str], ...] = (
    ("DoneStuck", "DoneStuck", CHAIN_LIVENESS_BUDGET, "not live, exact"),
    ("NewPrefix", "NewPrefix", CHAIN_LIVENESS_BUDGET, "live: a done set is not cut (part 2, section 2.5)"),
    ("HiddenBad", "HiddenBad", CHAIN_LIVENESS_BUDGET, "not live by the bound: a leaf Bad never completes"),
    ("FiniteUnderTwo", "FiniteUnderTwo", CHAIN_LIVENESS_BUDGET, "a finite key under two parents"),
    ("OutOfOrder", "OutOfOrder", CHAIN_LIVENESS_BUDGET, "live, with counts of 1 and 2"),
    ("GivenDeepValue", "GivenDeepValue", CHAIN_LIVENESS_BUDGET, "live, as OutOfOrder, its task and e given"),
    ("KillDeep", "KillDeep", CHAIN_LIVENESS_BUDGET, "not live by the bound, the failing state two steps under one round"),
    ("HiddenBad at a small budget", "HiddenBad", 100, "the budget stops the series: not finished"),
    ("Development", "Development", CHAIN_LIVENESS_BUDGET, "depth one"),
    ("StopOther", "StopOther", CHAIN_LIVENESS_BUDGET, "depth one"),
    ("SiblingKeys", "SiblingKeys", CHAIN_LIVENESS_BUDGET, "two kinds: live through its search degrees (5, 5)"),
    ("Listing14", "Listing14", CHAIN_LIVENESS_BUDGET, "two kinds: live at its one point (1, 1), its id supplied"),
    ("SiblingGate", "SiblingGate", CHAIN_LIVENESS_BUDGET, "two kinds: not live, the task-level Close blocks every column"),
    ("RowBlocks", "RowBlocks", CHAIN_LIVENESS_BUDGET, "two kinds: not live, a row blocks every column for good"),
)
"""The named cases of ``vectors/chain_liveness.json``: name, protocol, budget, why."""

CHAIN_LIVENESS_JUDGEMENTS: tuple[tuple[str, tuple[int, ...], tuple[int, ...]], ...] = (
    ("DoneStuck", (1, 1), (1, 1)),
    ("DoneStuck", (2, 1), (3, 1)),
    ("NewPrefix", (1, 1), (2, 2)),
    ("NewPrefix", (2, 2), (2, 3)),
    ("HiddenBad", (1, 1), (1, 2)),
    ("HiddenBad", (1, 2), (2, 3)),
    ("FiniteUnderTwo", (1, 1), (2, 2)),
    ("FiniteUnderTwo", (1, 2), (3, 2)),
    ("KillDeep", (1, 1), (1, 1)),
    ("KillDeep", (1, 2), (1, 2)),
    ("KillDeep", (1, 2), (1, 3)),
    ("RelayStop", (1, 2), (1, 2)),
    ("RelayStop", (2, 2), (2, 2)),
)
"""The judgements at explicit capacities of ``vectors/chain_liveness.json``:
protocol, report capacities, search capacities.  ``RelayStop`` has no failing
state with one row, at (1, 2), and one with two rows, at (2, 2) (section 4.1)."""

CHAIN_LIVENESS_DRAWN_BUDGET = 5_000
"""The sets each point may examine for a drawn chain of
``vectors/chain_liveness.json``, so that the Python plane computes them all
within its time; the measurements at a deployment's budget are made apart."""

CHAIN_LIVENESS_SPEC = (
    "The liveness of a chain of keys by the sets (record 0024, issue 114 step 3), read by "
    "tests/wire/test_chain_liveness.py and crates/flint-wire/tests/chain_liveness.rs. Each case, and each safe "
    "chain drawn from the seeds of chains.json ('generated', at 'generated_budget' sets a point), gives the whole "
    "result of flint.verifier.constraints.sets.chain_liveness: the chain, the count D of each level, the report and the "
    "search degrees, every point as [report, search, sets examined, finished], the witness with its replayed run, "
    "whether the failure is exact, and the capacities its run is named in. 'judgements' give "
    "flint.verifier.constraints.sets.chain_judgement at explicit report and search capacities. The results were "
    "computed by the Python plane and must come out the same on both. Cases of two kinds of round under one task "
    "(record 0025, issue 135 step 3) name 'kinds' in place of 'chain', with the count d_j of each kind of section 4.1 "
    "of docs/theory/key_shapes_proofs.md, senders included, and the degrees of each kind: SiblingKeys, Listing14 "
    "(BSPL's Listing 14 with its id supplied), SiblingGate, and RowBlocks, in which one kind of round blocks the "
    "other for good; RelayStop is judged at explicit capacities. 'siblings' are the protocols of two kinds drawn "
    "from the sibling seeds of chains.json that chain_safety.json finds safe, at 'generated_budget' sets. Written "
    "by `python -m tests.wire.checks liveness`, never by hand."
)


ONE_CHILD_VECTOR = Path(__file__).parent / "vectors" / "one_child.json"
ONE_CHILD_BUDGET = 50_000
"""The sets a named case, or a protocol with a round key, of
``vectors/one_child.json`` may examine over whatever is run: a deployment's
(:data:`flint.verifier.search.MAX_STATES`)."""
ONE_CHILD_DRAWN_BUDGET = CHAIN_LIVENESS_DRAWN_BUDGET
"""The sets a drawn chain may examine, as in ``vectors/chain_liveness.json``,
so that the series is compared at the same budget."""


def _grounds(name: str, leaf_guard: str, step_type: str = "String") -> dict[str, list[str]]:
    """The author's pair of chains for the ground of a failure (issue 114
    step 4): copied as text from her controls."""
    return {
        "charter": [
            f"protocol {name} {{",
            "  roles { a: Agent; b: Agent; }",
            f"  bindings {{ t: String @key; r: Boolean @key; s: {step_type} @key; lock: String; z: String; }}",
            "  messages {",
            "    a -> b.Open { out t; out lock; }",
            "    a -> b.Row { in t; out r; }",
            f"    a -> b.Leaf {{ in t; in r; {leaf_guard}out s; }}",
            "    a -> b.Finish { in t; in r; in s; nil lock; out z; }",
            "  }",
            "}",
        ]
    }


ONE_CHILD_PROTOCOLS: dict[str, dict[str, Any]] = {
    "DoneStuck": {"vector": "history.json"},
    "NewPrefix": {"vector": "chains.json"},
    "HiddenBad": {"vector": "chains.json"},
    "FiniteUnderTwo": {"vector": "chains.json"},
    "OutOfOrder": {"vector": "chain_safety.json"},
    "GivenDeepValue": {"vector": "chain_safety.json"},
    "KillDeep": {"vector": "chain_liveness.json"},
    "DeepStop": {
        "charter": [
            "protocol DeepStop {",
            "  roles { a: Agent; b: Agent; c: Agent; }",
            '  bindings { t: String @key; r: "only" @key; s: String @key;',
            "             p1: String; p2: String; z: String; k: String @nilable; v: String; }",
            "  messages {",
            "    a -> c.Open { out t; out p1; out p2; }",
            "    a -> b.Round { in t; out r; }",
            "    a -> b.Step { in t; in r; out s; }",
            "    a -> b.U1 { in t; in r; in s; in p1; out z; }",
            "    a -> b.U2 { in t; in r; in s; in p2; out z; }",
            "    b -> a.Stop { in t; in p1; in p2; out k; }",
            "    a -> b.Fin { in t; nil k; out v; }",
            "  }",
            "}",
        ]
    },
    "Mixed": {
        "charter": [
            "protocol Mixed {",
            "  roles { a: Agent; b: Agent; }",
            '  bindings { t: String @key; r: Boolean @key; s: "only" @key;',
            "             v: String; u: String @nilable; }",
            "  messages {",
            "    a -> b.Open { out t; }",
            "    a -> b.Bad { in t; out r; }",
            "    a -> b.Good { in t; out r; out v; }",
            "    a -> b.Cleanup { in t; in r; nil v; out u; }",
            "    a -> b.Leaf { in t; in r; out s; }",
            "  }",
            "}",
        ]
    },
    "Exact": _grounds("Exact", "nil lock; "),
    "ByBound": _grounds("ByBound", ""),
    "BothFinite": _grounds("BothFinite", "", "Boolean"),
    "FirstOnly": {
        "charter": [
            "protocol FirstOnly {",
            "  roles { a: Agent; b: Agent; c: Agent; }",
            "  bindings { t: String @key @external; r: String @key; q: String @key; f: String; g: String; }",
            "  messages {",
            "    b -> a.Round { in t; out r; }",
            "    a -> b.Step { in t; in r; out q; }",
            "    a -> c.Last { in t; in r; in q; out f; }",
            "    c -> a.Close { in t; in r; out g; }",
            "  }",
            "}",
        ]
    },
    "Development": {"vector": "rounds.json"},
    "StopOther": {"vector": "rounds.json"},
}
"""The protocols of ``vectors/one_child.json``: the named chains of issue 114
step 3; the proofs' author's controls for step 4, copied from her
``experiments/key_shapes/chain_one_child.py`` as text (``DeepStop``,
``Mixed``, and her pair ``Exact`` and ``ByBound`` with ``BothFinite``);
``FirstOnly``, a chain certified at its first level only that one child of
the task decides; and two tasks with rounds, a chain of depth one."""

ONE_CHILD_CASES: tuple[tuple[str, str, int, str], ...] = (
    ("DoneStuck", "DoneStuck", ONE_CHILD_BUDGET, "every level certified; not live, exact, one child of each parent"),
    ("NewPrefix", "NewPrefix", ONE_CHILD_BUDGET, "every level certified and live"),
    ("HiddenBad", "HiddenBad", ONE_CHILD_BUDGET, "every level certified; not live by the bound, at (3, 3)"),
    ("FiniteUnderTwo", "FiniteUnderTwo", ONE_CHILD_BUDGET, "every level certified and live, a finite key"),
    ("OutOfOrder", "OutOfOrder", ONE_CHILD_BUDGET, "every level certified and live"),
    ("GivenDeepValue", "GivenDeepValue", ONE_CHILD_BUDGET, "every level certified and live, as OutOfOrder"),
    ("KillDeep", "KillDeep", ONE_CHILD_BUDGET,
     "the first level certified, refused at Kill on its input r; one child of the task fails, the series decides"),
    ("DeepStop", "DeepStop", ONE_CHILD_BUDGET, "no level certified: the certificate stops at the task, on Stop"),
    ("Mixed", "Mixed", ONE_CHILD_BUDGET,
     "every level certified; not live, exact at (2, 1), the state shown the bad path cloned, not the series'"),
    ("Exact", "Exact", ONE_CHILD_BUDGET, "every level certified; not live, exact at (2, 2)"),
    ("ByBound", "ByBound", ONE_CHILD_BUDGET, "every level certified; not live by the bound, at (2, 3)"),
    ("BothFinite", "BothFinite", ONE_CHILD_BUDGET, "every level certified, both keys finite; not live, exact at (2, 2)"),
    ("FirstOnly", "FirstOnly", ONE_CHILD_BUDGET, "the first level certified, refused at Close on r; live by one child of the task"),
    ("Development", "Development", ONE_CHILD_BUDGET,
     "depth one, not certified (Close, sent by the Reviewer, who learns taskId only through a round): the series, which does not finish"),
    ("StopOther", "StopOther", ONE_CHILD_BUDGET, "depth one, not certified: the series"),
    ("KillDeep at a small budget", "KillDeep", 20, "the budget stops one child of the task: not finished"),
    ("Mixed at a small budget", "Mixed", 5, "the budget stops one path: not finished"),
)
"""The named cases of ``vectors/one_child.json``: name, protocol, budget, why."""

ONE_CHILD_SPEC = (
    "The liveness of a chain of keys, the certificate first (record 0024, issue 114 step 4; part 2, section 2.5 of "
    "docs/theory/key_shapes_proofs.md, 'Autonomy and one child'), read by tests/wire/test_one_child.py and "
    "crates/flint-wire/tests/one_child.rs. Each case, each safe chain drawn from the seeds of chains.json "
    "('generated', at 'generated_budget' sets), and each covered protocol with a round key of liveness.json, "
    "generated.json and generated_outside.json ('depth_one', at 'depth_one_budget' sets) gives the whole result of "
    "flint.verifier.constraints.sets.one_child: the certificate (the levels tested, the levels certified from the top, "
    "and the message and parameter where it stops), the way that decided ('one path', 'one child of the task' or "
    "'series'), and what it found in the form of chain_liveness.json: the chain, the count D of each level, the "
    "report and search degrees, every walk as [capacities, within, sets examined, finished], the witness with its "
    "replayed run, whether the failure is exact, and the deciding capacities. A protocol with a round key gives its "
    "certificate, and the whole result where it certifies and is safe, otherwise null. The results were computed "
    "by the Python plane and must come out the same on both. Written by `python -m tests.wire.checks one-child`, "
    "never by hand."
)


CHAIN_SAFETY_SPEC = (
    "The safety of a chain of keys by constraints (record 0024, issue 114 step 2), read by "
    "tests/wire/test_chain_safety.py and crates/flint-wire/tests/chain_safety.rs. 'chains' gives, for every "
    "protocol of 'protocols', the keys below the first that flint.verifier.rounds.rounds names as a chain, in their "
    "order, empty when the keys do not form one. Each case, and each chain drawn from the seeds of chains.json "
    "('generated'), gives the whole result of flint.verifier.constraints.safety.series at 'max_states' candidate "
    "supports a point: the chain, the count D of each level, the bound min(n, 1 + D) of each, every point of the "
    "series as [capacities, candidate supports tried, finished], and the conflict with its replayed and reduced run, "
    "each child named in the order the run first sends at its parent. The counts and the runs were computed by "
    "the Python plane and must come out the same on both. For two kinds of round under one task (record 0025, issue "
    "135 step 2), 'kinds' gives, for every protocol, the two keys flint.verifier.rounds.rounds names as kinds, empty "
    "when there are none, and 'kind_counts' the count d of each, the count rounds gives its key; a case of two kinds "
    "names 'kinds' in place of 'chain', and its bounds are min(n, 1 + d), both kinds raised together. 'fixed' gives "
    "flint.verifier.constraints.safety.safety at fixed capacities of two kinds: the candidate supports tried, whether it "
    "finished, and the conflict. 'siblings' gives the series of each protocol of two kinds drawn from the seeds of "
    "chains.json's 'siblings'. Written by `python -m tests.wire.checks safety`, never by hand."
)


def write() -> None:
    """Write :data:`VECTOR` for :data:`SEEDS` and :data:`OUTSIDE_VECTOR` for
    :data:`OUTSIDE_SEEDS`."""
    out = {"spec": SPEC, "budget": BUDGET, "cases": [expect(seed) for seed in SEEDS]}
    VECTOR.write_text(json.dumps(out, indent=1) + "\n")
    out = {"spec": OUTSIDE_SPEC, "budget": BUDGET, "cases": [expect(seed, outside) for seed in OUTSIDE_SEEDS]}
    OUTSIDE_VECTOR.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    write()
