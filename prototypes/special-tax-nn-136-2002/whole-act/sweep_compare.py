"""Compare the results of Catala and of L4 on the grid of inputs of sweep_gen.py.

Usage: python3 -I sweep_compare.py points.json sweep.catala.out sweep.l4.log

sweep.catala.out is the output of "catala interpret -W". sweep.l4.log is the output of l4_report.py
for "l4 run --json". The L4 model is exact, and Catala rounds money to a lipa. So the comparison
rounds the value of L4 to two decimals, half-up.
"""
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def catala(path):
    """Give the results of Catala as {scope.case: value}. A value is a Decimal or a bool."""
    out = {}
    scope = None
    for raw in open(path, encoding="utf-8"):
        line = ANSI.sub("", raw).rstrip("\n")
        if line.startswith("┌─[RESULT]─"):
            scope = line.split("─")[2].strip()
        elif line.startswith("└─"):
            scope = None
        case = re.match(r"^│ *(\w+) = (.*)$", line) if scope else None
        if case:
            value = case.group(2).strip()
            if value.startswith("$"):
                out[f"{scope}.{case.group(1)}"] = Decimal(value[1:].replace(",", ""))
            elif value in ("true", "false"):
                out[f"{scope}.{case.group(1)}"] = value == "true"
    return out


def l4(path):
    """Give the results of L4 as {label: value}. A value is a Fraction or a bool."""
    out = {}
    for line in open(path, encoding="utf-8"):
        label = re.match(r"(Sweep\w+\.\w+) = (.*)$", line.rstrip("\n"))
        if not label:
            continue
        value = label.group(2).strip()
        if value in ("TRUE", "FALSE"):
            out[label.group(1)] = value == "TRUE"
        else:
            try:
                out[label.group(1)] = Fraction(value)
            except (ValueError, ZeroDivisionError):
                out[label.group(1)] = value
    return out


def same(kind, a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if kind == "money" and isinstance(a, Decimal):
        return (Decimal(b.numerator) / Decimal(b.denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == a
    return Fraction(a) == b


def main():
    points = json.load(open(sys.argv[1], encoding="utf-8"))
    got_c = catala(sys.argv[2])
    got_l = l4(sys.argv[3])
    scopes = {}
    grid = {f"{s}.{c}" for s, c, _ in points}
    bad = 0
    for scope, case, kind in points:
        label = f"{scope}.{case}"
        a, b = got_c.get(label), got_l.get(label)
        row = scopes.setdefault(scope, [0, 0])
        row[0] += 1
        if a is None or b is None or isinstance(b, str) or not same(kind, a, b):
            bad += 1
            print(f"  DIFFERENT {label}: Catala {got_c.get(label, 'no value')}, L4 {got_l.get(label, 'no value')}")
        else:
            row[1] += 1
    for scope, (total, ok) in scopes.items():
        print(f"{scope:<16} points: {total:>4}   same value: {ok:>4}")
    print(f"points with the same value in Catala and in L4: {sum(r[1] for r in scopes.values())} of {len(points)}")
    extra_c = sorted(label for label in got_c if label.split(".")[0].startswith("Sweep") and label not in grid)
    extra_l = sorted(label for label in got_l if label not in grid)
    print("values of Catala outside the grid:", len(extra_c), "| values of L4 outside the grid:", len(extra_l))
    print("differences:", bad)
    sys.exit(1 if bad or extra_c or extra_l else 0)


main()
