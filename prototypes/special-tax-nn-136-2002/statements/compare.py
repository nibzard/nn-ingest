"""Compare the classes of the first reader with the classes of independent raters.

Usage: python3 -I compare.py STATEMENTS.json RATING.json [RATING.json ...]

A rating file holds one JSON array. Each element has "id", "class", "readings", "selected",
"settled", "open_terms", "other_law", and "reason".
"""
import json
import sys
from collections import Counter

CATS = ("direct", "choice", "no_rule")


def main():
    built = json.load(open(sys.argv[1], encoding="utf-8"))["statements"]
    mine = {s["id"]: s["record"]["classification"] for s in built}
    votes = {}
    for path in sys.argv[2:]:
        rows = json.load(open(path, encoding="utf-8"))
        theirs = {r["id"]: r for r in rows}
        assert set(theirs) == set(mine), (sorted(set(mine) - set(theirs)), sorted(set(theirs) - set(mine)))
        votes[path] = theirs
        n = len(mine)
        agree = sum(mine[u] == theirs[u]["class"] for u in mine)
        chance = sum(sum(mine[u] == a for u in mine) * sum(theirs[u]["class"] == a for u in mine)
                     for a in CATS) / n**2
        kappa = (agree / n - chance) / (1 - chance)
        print(f"== {path.split('/')[-1]}")
        print(f"   rater {dict(Counter(theirs[u]['class'] for u in mine))}; "
              f"first reader {dict(Counter(mine.values()))}")
        print(f"   agree on {agree} of {n} ({agree / n:.2f}); kappa {kappa:.2f}")
        print(f"   rows: first reader. Columns: rater. Order: {', '.join(CATS)}.")
        for a in CATS:
            print(f"     {a:9}", [sum(mine[u] == a and theirs[u]["class"] == b for u in mine) for b in CATS])
        for u in mine:
            r = theirs[u]
            if mine[u] != r["class"]:
                print(f"   {u}: first reader {mine[u]}; rater {r['class']}. {r.get('reason', '')}")
                if r.get("readings"):
                    print(f"      readings: {r['readings']} | selected: {r.get('selected')} | "
                          f"settled: {r.get('settled')}")

    if len(votes) > 1:
        print("== readers that say \"choice\" for each statement (first reader + raters)")
        names = ["first reader"] + [p.split("/")[-1] for p in votes]
        for u in mine:
            count = 1 + sum(v[u]["class"] == "choice" for v in votes.values())
            if mine[u] == "choice" or count > 1:
                print(f"   {u:16} {count} of {len(names)}: "
                      + ", ".join(name for name, vote in zip(names, [mine[u]] + [v[u]["class"] for v in votes.values()])
                                  if vote == "choice"))


main()
