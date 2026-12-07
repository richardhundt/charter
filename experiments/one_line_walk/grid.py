"""Directed Charter E′ replays of the ordered rectangle construction, 342d923.

PYTHONPATH=/path/to/spall/src /path/to/spall/_venv/bin/python -B grid.py /path/to/platform/experiments/key_shapes
The generator is ordered_grid.py in that directory, or an adjacent copy. Each
run has at most 200 accepted slots per trace and a 25 s in-process alarm.
Use --charter with a case name to print the actual runnable charter.
"""
import argparse
import signal
import sys
from itertools import product
from pathlib import Path

from charter.ail import Charters
from charter.engine import Engine


def check(grid, example, size, *, certificate_only=False, missing=False):
    formula = grid.example(example)
    source = grid.charter(formula, certificate_only=certificate_only)
    proto, = Charters().compile(source).values()
    engine = Engine(proto)
    record = engine.initial_record({"t": "T"})
    messages = {m.name: m for m in proto.messages}
    outputs = {}
    for schema in proto.messages:
        for field in schema.parameters:
            if field.adornment == "out":
                outputs.setdefault(field.name, set()).add(schema.sender)
    assert all(len(producers) == 1 for producers in outputs.values())

    def ask(message, r=None, s=None):
        here = {"t": "T", "r": r, "s": s}
        inputs = {}
        produced = {}
        for field in messages[message].parameters:
            if field.adornment == "in" and field.name in here:
                inputs[field.name] = here[field.name]
            elif field.adornment == "out":
                produced[field.name] = here.get(field.name, field.name)
        x = {"protocol": record["protocol"], "message": message, "keys": inputs, "out": produced}
        return engine.decide(record, x)

    def send(message, r=None, s=None):
        nonlocal record
        reply = ask(message, r, s)
        assert reply["outcome"] == "accepted", (message, r, s, reply)
        assert len(record["slots"]) < 200
        record = engine.apply(record, reply)

    rows = [f"R{i}" for i in range(size)]
    columns = [f"S{i}" for i in range(size)]
    send("Init")
    if certificate_only:
        send("Abort")
    for r, s in zip(rows, columns, strict=True):
        send("Mintr", r)
        send("Mints", s=s)
        send("Typer0", r)
        send("Types0", s=s)
    send("Request")
    orders = [list(range(size)), list(reversed(range(size))), list(range(size))]
    for dimension, order in enumerate(orders):
        for place, i in enumerate(order):
            for phase in range(4):
                send(f"Markr{dimension}p{phase}", rows[i])
                send(f"Marks{dimension}p{phase}", s=columns[i])
                if phase < 3:
                    send(f"Window{dimension}p{phase}", rows[i], columns[i])
            for j in order[place + 1:]:
                send(f"Order{dimension}L", rows[i], columns[j])
                send(f"Order{dimension}G", rows[j], columns[i])
    seen = set()
    for i,j in product(range(size), repeat=2):
        sign = grid.EQUAL if i == j else "".join("L" if seq.index(i) < seq.index(j) else "G" for seq in orders)
        if (0,0,sign) not in formula.universal:
            continue
        send(f"Cert0T0{sign}", rows[i], columns[j])
        if i == j:
            send("ShowMatchR", rows[i], columns[j])
            send("AckMatchR", rows[i])
            send("ShowMatchS", rows[i], columns[j])
            send("AckMatchS", s=columns[j])
        for clause, matrix in enumerate(formula.witnesses):
            if (0,0,sign) in matrix and (i,clause) not in seen:
                send(f"ShowW{clause}", rows[i], columns[j])
                send(f"AckW{clause}", rows[i])
                seen.add((i,clause))
    if certificate_only:
        for r in rows:
            send("Prover", r)
        for s in columns:
            send("Proves", s=s)
        for r,s in product(rows,columns):
            send("Fill",r,s)
        assert engine.done(record)
        mode = "completed certificate"
    else:
        send("Seal")
        assert ask("Abort")["outcome"] == "refused"
        assert ask("Mintr", "NEW")["outcome"] == "refused"
        assert ask("Mints", s="NEW")["outcome"] == "refused"
        assert ask("Rescue")["outcome"] == "refused"
        assert ask("Finish")["outcome"] == "refused"
        assert not engine.done(record)
        defects = []
        for name, schema in messages.items():
            if name.startswith("Missing"):
                carries = {p.name for p in schema.parameters}
                for r,s in product(rows if "r" in carries else [None],columns if "s" in carries else [None]):
                    if ask(name,r,s)["outcome"] == "accepted":
                        defects.append((name,r,s))
        if missing:
            assert defects
            send(*defects[0])
            send("Rescue")
            send("Finish")
            for r,s in product(rows,columns):
                send("Fill",r,s)
            assert engine.done(record)
            mode = "rescued defective rectangle"
        else:
            assert not defects
            mode = "sealed certificate with no defects"
    print(f"{example}: {size}x{size}, {len(messages)} schemas, {len(record['slots'])} accepted slots; {mode}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator_directory", nargs="?", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--charter", choices=["singleton","different","impossible"])
    parser.add_argument("--certificate-only", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0,str(args.generator_directory))
    import ordered_grid as grid
    if args.charter:
        print(grid.charter(grid.example(args.charter), certificate_only=args.certificate_only))
    else:
        check(grid,"singleton",1)
        check(grid,"different",2)
        check(grid,"impossible",1,missing=True)
        check(grid,"different",2,certificate_only=True)


if __name__ == "__main__":
    signal.alarm(25)
    main()
