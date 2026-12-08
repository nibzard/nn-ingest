"""Compare the open-term and other-law flags of the first reader with those of a rater.

Usage: python3 -I compare_flags.py STATEMENTS.json RATING.json
"""
import json
import sys

built = json.load(open(sys.argv[1], encoding="utf-8"))
issues, data = built["issues"], built["statements"]
mine_open, mine_law = set(), set()
for s in data:
    r = s["record"]
    if any(issues[k]["type"] == "open_term" for k in r["issues"]):
        mine_open.add(s["id"])
    if any(l["external"] for l in r["links"]) or any(c["source"] == "other_law" for c in r["conditions"] + r["exceptions"]):
        mine_law.add(s["id"])
rows = json.load(open(sys.argv[2], encoding="utf-8"))
their_open = {r["id"] for r in rows if r["open_terms"]}
their_law = {r["id"] for r in rows if r["other_law"]}
for name, a, b in (("open term", mine_open, their_open), ("other law", mine_law, their_law)):
    print(f"{name}: first reader {len(a)}, rater {len(b)}, both {len(a & b)}, only first reader {sorted(a - b)}, only rater {sorted(b - a)}")
