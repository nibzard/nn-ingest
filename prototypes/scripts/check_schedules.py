"""Compare the schedule rows in the built records with the table cells from the source pages.

Usage: python3 -I check_schedules.py STATEMENTS.json ACT.tables.json CORRIGENDUM.tables.json
"""
import json
import re
import sys
from decimal import Decimal

statements = json.load(open(sys.argv[1], encoding="utf-8"))["statements"]
act_rows = json.load(open(sys.argv[2], encoding="utf-8"))["rows"]
corr_rows = json.load(open(sys.argv[3], encoding="utf-8"))["rows"]
AMOUNT_CELL = re.compile(r"^\d")
NUMBER = re.compile(r"\d{1,3}(?:\.\d{3})+,\d{2}|\d{1,3}(?:,\d{3})+\.\d{2}|\d+")


def dec(text):
    if "," in text and "." in text:
        cut = max(text.rfind(","), text.rfind("."))
        return Decimal(text[:cut].replace(",", "").replace(".", "") + "." + text[cut + 1:])
    if "," in text or "." in text:
        whole, _, frac = text.partition("," if "," in text else ".")
        return Decimal(whole + "." + frac) if len(frac) == 2 else Decimal(whole + frac)
    return Decimal(text)


def from_cells(rows):
    header = next(r["cells"][0] for r in rows if len(r["cells"]) >= 2 and r["cells"][1] == "do")
    out = []
    for r in rows:
        cells = r["cells"]
        if not cells or not AMOUNT_CELL.match(cells[-1]) or cells[1:2] == ["do"]:
            continue
        first = cells[0]
        inclusive = header == "od"
        low = first
        if first.startswith("preko"):
            low, inclusive = first.split()[1], False
        elif "pan style" in first:
            low = first.split("pan")[0]
        up_to = cells[1] if len(cells) == 3 else None
        out.append((dec(low), dec(up_to) if up_to else None, inclusive, [dec(x) for x in NUMBER.findall(cells[-1])]))
    return out


def from_record(rows):
    out = []
    for row in rows:
        tax = [Decimal(row["tax"])] if isinstance(row["tax"], int) else [dec(x) for x in NUMBER.findall(row["tax"])]
        out.append((Decimal(row.get("from", row.get("over"))), Decimal(row["up_to"]) if row["up_to"] is not None
                    else None, "from" in row, tax))
    return out


records = {s["id"]: s["record"] for s in statements}
plan = {"art6.p1.i1": act_rows[0:10], "art6.p1.i2.1": corr_rows[0:5], "art6.p1.i2.2": corr_rows[5:10],
        "art6.p1.i3": corr_rows[10:16]}
differences = 0
for unit_id, rows in plan.items():
    a, b = from_cells(rows), from_record(records[unit_id]["effect"]["rows"])
    print(unit_id, f"cells {len(a)} rows, record {len(b)} rows")
    for x, y in zip(a, b):
        same = x == y
        differences += not same
        print(f"   cells {x}   record {y}  {'' if same else '<-- differ'}")
print(f"{differences} rows differ")
