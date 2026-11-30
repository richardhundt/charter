"""Finite-model to charter translation from the platform ordered-grid experiment.
Use grid.py --charter different to print one generated charter.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass


EQUAL = "EEE"
SIGNS = (EQUAL, *("".join(s) for s in itertools.product("LG", repeat=3)))
REVERSE = str.maketrans("LG", "GL")
type Table = frozenset[tuple[int, int, str]]


@dataclass(frozen=True)
class Formula:
    """Unary 1-types are 0..types-1. A table contains the pairs where its matrix is true.

    The first type is x, the second y. EEE is equality. Otherwise each L or G
    compares x with y in one of the three orders. The matrix of each existential
    clause is interpreted as forall x exists y. The universe must be nonempty.
    """

    types: int
    universal: Table
    witnesses: tuple[Table, ...]

    def __post_init__(self) -> None:
        if self.types < 1:
            raise ValueError("expected at least one unary type")
        for table in (self.universal, *self.witnesses):
            for x, y, sign in table:
                if not (0 <= x < self.types and 0 <= y < self.types and sign in SIGNS):
                    raise ValueError((x, y, sign))
                if sign == EQUAL and x != y:
                    raise ValueError("equal elements must have equal unary type")


def charter(formula: Formula, *, certificate_only: bool = False) -> str:
    """Default: nonlive iff there is a finite model. Certificate-only: Good(Init) iff one exists."""
    obligations = [("r", "MatchR"), ("s", "MatchS")]
    obligations.extend(("r", f"W{i}") for i in range(len(formula.witnesses)))
    roles = ["author", "sink", "coordinator", "rescuer", *(f"v{name}" for _, name in obligations)]
    fields: set[str] = set()
    messages: list[str] = []

    def message(name, receiver="sink", *, sender="author", keys=(), inputs=(), outputs=(), absent=()):
        groups = (("in", ("t", *keys, *inputs)), ("out", outputs), ("nil", absent))
        parts = []
        for adornment, names in groups:
            for param in names:
                parts.append(f"{adornment} {param};")
                fields.add(param)
        messages.append(f"  {sender} -> {receiver}.{name} {{ {' '.join(parts)} }}")

    open_phase = ("sealed",)
    cell = ("r", "s")
    message("Init", outputs=("rowPermit", "colPermit", "alarm"))
    message("Request", "author", sender="coordinator", inputs=("rowPermit", "colPermit"), outputs=("request",))
    message("Seal", inputs=("request", "alarm"), outputs=("sealed",))
    message("Abort", absent=open_phase, outputs=("done",))
    message("Rescue", "author", sender="rescuer", inputs=("alarm",), outputs=("rescue",))
    message("Finish", inputs=("rescue",), outputs=("done",))
    message("Fill", keys=cell, inputs=("done",), outputs=("filled",))
    for axis, permit in (("r", "rowPermit"), ("s", "colPermit")):
        tickets = [f"ticket{name}" for scope, name in obligations if scope == axis]
        message(f"Mint{axis}", "coordinator", inputs=(permit,), outputs=(axis, *tickets), absent=open_phase)
        for type_id in range(formula.types):
            message(f"Type{axis}{type_id}", keys=(axis,), outputs=(f"type{axis}", f"type{axis}{type_id}"),
                    absent=open_phase)
        for dimension in range(3):
            for phase in range(4):
                previous = (f"{axis}{dimension}p{phase - 1}",) if phase else ()
                message(f"Mark{axis}{dimension}p{phase}", keys=(axis,), inputs=previous,
                        outputs=(f"{axis}{dimension}p{phase}",), absent=open_phase)

    for dimension in range(3):
        for sign, earlier, later in (("L", "r", "s"), ("G", "s", "r")):
            message(f"Order{dimension}{sign}", keys=cell, inputs=(f"{earlier}{dimension}p3",),
                    outputs=(f"order{dimension}{sign}",),
                    absent=(*open_phase, f"{later}{dimension}p0"))
        for phase in range(3):
            previous = (f"window{dimension}p{phase - 1}",) if phase else ()
            output = f"order{dimension}E" if phase == 2 else f"window{dimension}p{phase}"
            message(f"Window{dimension}p{phase}", keys=cell,
                    inputs=(f"r{dimension}p{phase}", f"s{dimension}p{phase}", *previous),
                    outputs=(output,),
                    absent=(*open_phase, f"r{dimension}p{phase + 1}", f"s{dimension}p{phase + 1}"))

    for x, y, sign in sorted(formula.universal):
        if (y, x, sign.translate(REVERSE)) not in formula.universal:
            continue
        hits = [f"hitW{i}" for i, matrix in enumerate(formula.witnesses) if (x, y, sign) in matrix]
        if sign == EQUAL:
            hits.extend(("hitMatchR", "hitMatchS"))
        evidence = [f"order{i}{direction}" for i, direction in enumerate(sign)]
        message(f"Cert{x}T{y}{sign}", keys=cell, inputs=(f"typer{x}", f"types{y}", *evidence),
                outputs=("pairValid", *hits), absent=open_phase)
    # Even a false matrix must compile with an out declaration for its evidence.
    # At author, an input alarm implies its earlier Init, which also supplies rowPermit.
    message("ImpossibleCertificate", keys=cell, inputs=("alarm",), absent=("rowPermit",),
            outputs=("pairValid", *(f"hit{name}" for _, name in obligations)))

    def defect(name, keys, missing):
        message(name, "rescuer", keys=keys, inputs=("sealed", "alarm"), absent=(missing,))

    defect("MissingPair", cell, "pairValid")
    for axis in ("r", "s"):
        defect(f"MissingType{axis}", (axis,), f"type{axis}")
        for dimension in range(3):
            defect(f"MissingEnd{axis}{dimension}", (axis,), f"{axis}{dimension}p3")
    for axis, name in obligations:
        message(f"Show{name}", f"v{name}", keys=cell,
                inputs=(f"hit{name}", f"ticket{name}"), absent=open_phase)
        message(f"Ack{name}", "author", sender=f"v{name}", keys=(axis,), inputs=(f"ticket{name}",),
                outputs=(f"ack{name}",))
        defect(f"Missing{name}", (axis,), f"ack{name}")

    required = {"done", "filled"}
    if certificate_only:
        required.update(("pairValid", "provedr", "proveds"))
        for axis in ("r", "s"):
            needs = [f"type{axis}", *(f"{axis}{d}p3" for d in range(3))]
            needs.extend(f"ack{name}" for scope, name in obligations if scope == axis)
            message(f"Prove{axis}", keys=(axis,), inputs=needs, outputs=(f"proved{axis}",))
    bindings = ["  t: String @external @key;", "  r: String @key;", "  s: String @key;"]
    bindings.extend(f"  {field}: String;" for field in sorted(required))
    bindings.extend(f"  {field}: String @private;" for field in sorted(fields - {"t", "r", "s"} - required))
    return "\n".join(("protocol OrderedGrid {", " roles {", *(f"  {role}: Agent;" for role in roles),
                     " }", " bindings {", *bindings, " }", " messages {", *messages, " }", "}")) + "\n"


def example(name: str) -> Formula:
    universe = frozenset((0, 0, sign) for sign in SIGNS)
    if name == "singleton":
        return Formula(1, frozenset({(0, 0, EQUAL)}), ())
    if name == "different":
        return Formula(1, universe, (universe - {(0, 0, EQUAL)},))
    if name == "successor":
        return Formula(1, universe, (frozenset(case for case in universe if case[2][0] == "L"),))
    if name == "impossible":
        return Formula(1, frozenset(), ())
    if name in ("two_types", "one_way"):
        diagonal = frozenset({(0, 0, EQUAL), (1, 1, EQUAL)})
        opposite = frozenset({(0, 1, "LGL"), (1, 0, "GLG")})
        allowed = opposite if name == "two_types" else frozenset({(0, 1, "LGL")})
        return Formula(2, diagonal | allowed, (diagonal, opposite))
    raise ValueError(name)


