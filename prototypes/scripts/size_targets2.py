"""Count acts with a schedule of amounts (many kuna amounts close together) and corrigenda by target.

Usage: python3 -I size_targets2.py TEXTS.parquet
"""
import re
import sys
from collections import Counter, defaultdict

import pyarrow.parquet as pq

MONEY = re.compile(r"\d{1,3}(?:\.\d{3})+,\d{2}")
WINDOW = 600
DENSE = 6


def act_type(title):
    low = (title or "").lower()
    for prefix in ("zakon", "uredba", "pravilnik", "naredba", "odluka", "rješenje"):
        if low.startswith(prefix):
            return prefix
    return "other"


def dense_money(text):
    positions = [m.start() for m in MONEY.finditer(text)]
    if len(positions) < DENSE:
        return False
    first = 0
    for last, pos in enumerate(positions):
        while pos - positions[first] > WINDOW:
            first += 1
        if last - first + 1 >= DENSE:
            return True
    return False


def main():
    pf = pq.ParquetFile(sys.argv[1])
    counts = defaultdict(Counter)
    years = defaultdict(Counter)
    for rg in range(pf.metadata.num_row_groups):
        for row in pf.read_row_group(rg, columns=["year", "title", "markdown"]).to_pylist():
            title = row["title"] or ""
            low = title.lower()
            md = row["markdown"] or ""
            is_corr = low.startswith("ispravak")
            is_cons = "pročišćen" in low
            is_amend = "o izmjen" in low or "o dopun" in low or "o proglašenju" in low or "o usvajanju" in low
            kind = act_type(title)
            if is_corr:
                rest = low[len("ispravak"):].strip()
                target = next((k for k in ("zakon", "uredba", "pravilnik", "naredba", "odluka", "rješenje") if rest.startswith(k)), "other")
                counts["corrigenda"][target] += 1
                years["corrigenda"][row["year"]] += 1
                continue
            group = "consolidated" if is_cons else ("amendment law" if kind == "zakon" and is_amend else kind)
            dense = dense_money(md)
            counts[group]["acts"] += 1
            counts[group]["any_money"] += bool(MONEY.search(md))
            counts[group]["dense_money"] += dense
            if dense:
                years["dense " + group][row["year"]] += 1
    for group in ["consolidated", "zakon", "amendment law", "uredba", "pravilnik", "naredba", "odluka", "rješenje", "other"]:
        print(f"{group:16}", dict(counts[group]))
    print("corrigenda by target:", dict(counts["corrigenda"].most_common()))
    print("corrigenda total:", sum(counts["corrigenda"].values()))
    for group in ["consolidated", "zakon", "uredba", "pravilnik"]:
        c = years["dense " + group]
        by_decade = Counter()
        for year, n in c.items():
            by_decade[f"{year // 10 * 10}s"] += n
        print("dense-money", group, "by decade:", dict(sorted(by_decade.items())))


main()
