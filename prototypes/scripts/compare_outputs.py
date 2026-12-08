"""Compare the outputs of the Catala and Lean prototypes for the same cases.

Usage: python3 -I compare_outputs.py CATALA_MAIN.log CATALA_DEFECTS.log LEAN_MAIN.log
"""
import re
import sys

KUNA = re.compile(r"(\d+) kn (\d+) lipa (\d+)/100")


def cent(value):
    return int(value.group(1)) * 10_000 + int(value.group(2)) * 100 + int(value.group(3))


def catala_values(paths):
    values = {}
    for path in paths:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                hit = re.match(r"│ (\w+) = (?:\$([\d,]+\.\d\d))", line)
                if hit:
                    # Catala prints money in kuna with two decimals; Lean prints 1/100 lipa.
                    values[hit.group(1)] = 100 * int(hit.group(2).replace(",", "").replace(".", ""))
    return values


def lean_values(path):
    values = {}
    section = ""
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if line.startswith("-- "):
                section = line[3:]
                continue
            if line.startswith("as printed in NN 136/2002: "):
                for name, hit in zip(("vessel_13_m_printed", "vessel_20_m_printed"), KUNA.finditer(line)):
                    values[name] = cent(hit)
                continue
            label, sep, rest = line.partition(": ")
            if not sep:
                continue
            if rest == "no provision gives a value":
                values[f"{section}|{label}"] = None
                continue
            hit = KUNA.fullmatch(rest)
            if hit:
                values[f"{section}|{label}"] = cent(hit)
    return values


def main():
    cat = catala_values(sys.argv[1:3])
    lean = lean_values(sys.argv[3])
    car, versions, vessels = "Article 6 (1) item 1: table", "Three texts of the table, price 100000 kn (days counted from 2000-01-01)", "Vessels, with the corrections of NN 44/2003"
    corrected, printed = "Aircraft, with the corrections of NN 44/2003", "Aircraft, as printed in NN 136/2002"

    pairs = []
    for name, price in [("base_40_000", 40000), ("base_60_000", 60000), ("base_100_000", 100000),
                        ("base_125_000", 125000), ("base_250_000", 250000), ("base_350_000", 350000),
                        ("base_500_000", 500000)]:
        pairs.append((name, cat[name], lean[f"{car}|price {price} kn"]))
    for name, date in [("august_2000", "2000-08-01"), ("june_2001", "2001-06-01"), ("june_2002", "2002-06-01")]:
        key = next(k for k in lean if k.startswith(versions + "|") and k.split("|")[1].startswith(date))
        pairs.append((name, cat[name], lean[key]))
    for name, length, cabin, power, fishing in [
        ("nine_m_no_cabin", 90, False, 0, False), ("nine_m_cabin", 90, True, 0, False),
        ("thirteen_m_no_cabin", 130, False, 0, False), ("twenty_m_cabin", 200, True, 0, False),
        ("seven_m_no_cabin_40_kw", 70, False, 40, False), ("seven_m_cabin_40_kw", 70, True, 40, False),
        ("seven_m_cabin_30_kw", 70, True, 30, False), ("seven_m_cabin_40_kw_fishing", 70, True, 40, True),
        ("eight_m_cabin_40_kw", 80, True, 40, False), ("twelve_m_no_cabin", 120, False, 0, False),
    ]:
        label = f"length {length} dm, cabin {str(cabin).lower()}, {power} kW, fishing {str(fishing).lower()}"
        pairs.append((name, cat[name], lean[f"{vessels}|{label}"]))
    for name in ["vessel_13_m_printed", "vessel_20_m_printed"]:
        pairs.append((name, cat[name], lean[name]))
    names = {1: "one_seat", 4: "four_seats", 5: "five_seats", 6: "aircraft_6_corrected",
             12: "twelve_seats", 13: "thirteen_seats", 50: "fifty_seats", 51: "fifty_one_seats",
             60: "aircraft_60_corrected"}
    for seats, cat_name in names.items():
        pairs.append((f"aircraft {seats} seats, corrected", cat[cat_name], lean[f"{corrected}|{seats} seats"]))
    for seats, cat_name in ((6, "aircraft_6_printed"), (60, "aircraft_60_printed")):
        pairs.append((f"aircraft {seats} seats, as printed", cat[cat_name], lean[f"{printed}|{seats} seats"]))
    # The printed table gives no value for 1, 5 and 13 seats: Lean prints none, Catala stops with an error.
    for seats in (1, 5, 13):
        pairs.append((f"aircraft {seats} seats, as printed: no value in both", 0 if lean[f"{printed}|{seats} seats"] is None else 1, 0))

    bad = 0
    for name, c, l in pairs:
        if c is None:
            continue
        ok = c == l
        bad += not ok
        print(("OK  " if ok else "XX  ") + f"{name}: catala {c} lean {l}")
    print("mismatches:", bad)
    print("catala printed aircraft: 6 ->", cat["aircraft_6_printed"], " 60 ->", cat["aircraft_60_printed"])
    print("lean printed aircraft:", {k.split("|")[1]: v for k, v in lean.items() if k.startswith(printed)})
    print("lean printed aircraft 5 and 13 -> no value:", lean[f"{printed}|5 seats"], lean[f"{printed}|13 seats"])


main()
