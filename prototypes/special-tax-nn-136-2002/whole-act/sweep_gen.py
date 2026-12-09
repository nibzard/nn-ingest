"""Generate a grid of inputs for the Catala model and for the L4 model of the Act.

Usage: python3 -I sweep_gen.py OUT_DIR

The files go to OUT_DIR: sweep.catala_en, sweep.l4 and points.json. sweep.l4 imports cijeli_zakon,
so OUT_DIR must hold a copy of cijeli_zakon.l4 and of its two stubs. The grid covers each row and
each limit of the four tables, and the combinations of the facts that the functions read.
"""
import datetime
import json
import os
import sys
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
CATALA_ACT = os.path.join(HERE, "..", "catala", "zakon_posebni_porezi.catala_en")


def d(x):
    return Decimal(str(x))


def money(x):
    return f"${Decimal(str(x)):,.2f}"


points = []  # (scope, case, Catala expression, L4 expression, kind of value)

def car(y, m, day, base):
    """Give the expression of the car tax at a date and on a base, in Catala and in L4."""
    return (f"(output of CarTaxAtDate with {{ -- tax_date: |{y}-{m:02d}-{day:02d}| -- base: {money(base)} }}).tax",
            f"`car tax at date` (Date {day} {m} {y}) {base}")


# 1. The car table on three dates: the text of June 2000, of December 2000, and of 2002.
# The bases are at each limit of the three tables, one cent below and above it, and between the limits.
limits = sorted({50000, 60000, 100000, 140000, 150000, 180000, 200000, 220000, 250000, 260000, 300000, 350000, 420000})
bases = [d("0.01"), d(1), d("25000.25"), d("49999.99")]
for lim in limits:
    bases += [d(lim) - d("0.01"), d(lim), d(lim) + d("0.01")]
bases += [(d(a) + d(b)) / 2 + d("0.37") for a, b in zip(limits, limits[1:])]
bases += [d("400000.01"), d(500000)]
for n, base in enumerate(bases):
    for k, (y, m, day) in enumerate([(2000, 8, 1), (2001, 6, 1), (2002, 6, 1)]):
        points.append(("SweepCars", f"c_{n}_{k}", *car(y, m, day, base), "money"))

# 1b. The limits of the three texts of the car table: the day before a limit, the limit, and the day
# after it. A date before 1 June 2000 is no point, because the two models refuse it.
for n, (date, base) in enumerate((date, base) for date in [datetime.date(2000, 6, 1), datetime.date(2000, 6, 2),
                                                            datetime.date(2000, 12, 31), datetime.date(2001, 1, 1),
                                                            datetime.date(2001, 1, 2), datetime.date(2001, 12, 31),
                                                            datetime.date(2002, 1, 1), datetime.date(2002, 1, 2)]
                                  for base in [d("70000"), d("250000")]):
    points.append(("SweepCars", f"d_{n}", *car(date.year, date.month, date.day, base), "money"))

# 2. The vessel table: over and up to 8 meters, with and without a cabin, at the limit of 35 kW,
# for commercial fishing or not.
n = 0
for length in ["7.5", "8", "8.01", "9", "12", "12.01", "13", "15", "15.01", "20"]:
    for cabin in [False, True]:
        for kw in ["0", "30", "35", "35.01", "40"]:
            for fishing in [False, True]:
                rec_c = (f"Vessel {{ -- length_m: {float(length)} -- has_cabin: {str(cabin).lower()}"
                         f" -- engine_power_kw: {float(kw)} -- commercial_fishing: {str(fishing).lower()} }}")
                rec_l = (f"Vessel WITH `length in m` IS {length}, `has cabin` IS {str(cabin).upper()},"
                         f" `engine power in kW` IS {kw}, `commercial fishing` IS {str(fishing).upper()}")
                points.append(("SweepVessels", f"v_{n}", f"(output of VesselTax with {{ -- vessel: {rec_c} }}).tax",
                               f"`vessel tax` ({rec_l})", "money"))
                n += 1

# 3. The aircraft table.
for n, seats in enumerate([1, 4, 5, 12, 13, 50, 51, 100]):
    points.append(("SweepAircraft", f"a_{n}", f"(output of AircraftTax with {{ -- seats: {seats} }}).tax",
                   f"`aircraft tax` {seats}", "money"))

# 4. The tax on a car or a motorcycle: new or used, at and over the limit of the engine, with a
# customs base or without, of a mission or not. The displacement is a whole number in the Catala model.
n = 0
for kind, disp in [("Car", 1400), ("Car", 1600), ("Car", 1601), ("Car", 2000), ("Motorcycle", 250), ("Motorcycle", 251)]:
    for new in [False, True]:
        for customs in ["Absent", "Present content $40000.00"]:
            for mission in [False, True]:
                rec_c = (f"RoadVehicle {{ -- kind: {kind} -- sale_price: $60000.00 -- customs_base: {customs}"
                         f" -- customs_duty: $5000.00 -- displacement: {disp} -- is_new: {str(new).lower()} }}")
                base_l = "NOTHING" if customs == "Absent" else "JUST 40000"
                rec_l = (f"RoadVehicle WITH kind IS {kind}, `sale price` IS 60000, `customs base` IS {base_l},"
                         f" `customs duty` IS 5000, displacement IS {disp}, `counts as new` IS {str(new).upper()}")
                points.append(("SweepVehicles", f"r_{n}",
                               f"(output of RoadVehicleTax with {{ -- vehicle: {rec_c} -- mission_exempt: {str(mission).lower()} }}).tax",
                               f"`road vehicle tax` ({rec_l}) {str(mission).upper()}", "money"))
                n += 1

# 5. The tax on a used vehicle: each exemption on its own and with the others, with an estimate or without.
n = 0
for declared in ["20000", "20001.10", "12345.67", "0.50", "1000000.01"]:
    for estimate in ["Absent", "Present content $10000.00", "Present content $33333.33"]:
        for flags in [(v, s, m) for v in [False, True] for s in [False, True] for m in [False, True]]:
            vat, successor, mission = flags
            estimate_l = "NOTHING" if estimate == "Absent" else "(JUST " + estimate.split(" ")[-1].replace("$", "").replace(",", "") + ")"
            points.append(("SweepUsed", f"u_{n}",
                           f"(output of UsedVehicleTax with {{ -- declared_market_value: {money(declared)} -- tax_office_estimate: {estimate}"
                           f" -- subject_to_vat: {str(vat).lower()} -- first_order_successor: {str(successor).lower()}"
                           f" -- mission_exempt: {str(mission).lower()} }}).tax",
                           f"`tax on a used vehicle` {declared} {estimate_l} {str(vat).upper()} {str(successor).upper()} {str(mission).upper()}",
                           "money"))
            n += 1

# 6. New or not new: registered or used or neither, and the import on the day before the limit of
# 12 months, on that day, and on the day after it. The dates include the end of February.
n = 0
for registered, used in [(False, False), (True, False), (False, True), (True, True)]:
    for first in [datetime.date(2000, 1, 31), datetime.date(2001, 2, 28), datetime.date(2002, 3, 1)]:
        for days in [-1, 0, 1, 364, 365, 366]:
            imp = first + datetime.timedelta(days=days)
            date_c = lambda x: f"|{x.year}-{x.month:02d}-{x.day:02d}|"
            date_l = lambda x: f"(Date {x.day} {x.month} {x.year})"
            points.append(("SweepNew", f"n_{n}",
                           f"(output of NewVehicle with {{ -- ever_registered: {str(registered).lower()} -- ever_used: {str(used).lower()}"
                           f" -- first_purchase_date: {date_c(first)} -- import_date: {date_c(imp)} }}).is_new",
                           f"`qualifies as new` {str(registered).upper()} {str(used).upper()} {date_l(first)} {date_l(imp)}", "bool"))
            n += 1

scopes = {}
for scope, case, c, l, kind in points:
    scopes.setdefault(scope, []).append((case, c, l, kind))

out = sys.argv[1]
with open(os.path.join(out, "sweep.catala_en"), "w", encoding="utf-8") as f:
    f.write("# A grid of inputs for the Catala model\n\n")
    f.write("> Include: " + os.path.relpath(CATALA_ACT, out) + "\n\n")
    for scope, cases in scopes.items():
        f.write("```catala\n")
        f.write(f"#[test] declaration scope {scope}:\n")
        for case, _, _, kind in cases:
            f.write(f"  context output {case} content {'boolean' if kind == 'bool' else 'money'}\n")
        f.write(f"\nscope {scope}:\n")
        for case, c, _, _ in cases:
            f.write(f"  definition {case} equals {c}\n")
        f.write("```\n\n")

with open(os.path.join(out, "sweep.l4"), "w", encoding="utf-8") as f:
    f.write("IMPORT cijeli_zakon\n\n")
    for scope, cases in scopes.items():
        f.write(f"§ `{scope}`\n")
        for case, _, l, _ in cases:
            f.write(f"-- {scope}.{case}\n#EVAL {l}\n")
        f.write("\n")
json.dump([(s, c, k) for s, c, _, _, k in points], open(os.path.join(out, "points.json"), "w"))
print("points:", len(points), {s: len(c) for s, c in scopes.items()})
