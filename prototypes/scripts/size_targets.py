"""Count consolidated texts, corrigenda, and acts with money tables. Title heuristics give bounds.

Usage: python3 -I size_targets.py TEXTS.parquet
"""
import re
import sys
from collections import Counter

import pyarrow.parquet as pq

MONEY = re.compile(r"\d{1,3}(?:\.\d{3})+,\d{2}")
TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")
DEADLINE = re.compile(r"roku\s+(?:od\s+)?\d+\s+(?:dan|dana)", re.I)
AMENDMENT = re.compile(r"\bo izmjen|\bo dopun|\bo proglašenju|\bo usvajanju", re.I)
CONSOLIDATED = re.compile(r"pročišćen", re.I)


def act_type(title):
    low = title.lower()
    for prefix in ("zakon", "uredba", "pravilnik", "naredba", "odluka", "rješenje", "izvješće", "uredba"):
        if low.startswith(prefix):
            return prefix
    return "other"


def main():
    pf = pq.ParquetFile(sys.argv[1])
    total = 0
    types = Counter()
    consolidated = Counter()
    corrigenda = Counter()
    laws = Counter()
    years_consolidated = Counter()
    years_corrigenda = Counter()
    for rg in range(pf.metadata.num_row_groups):
        rows = pf.read_row_group(rg, columns=["year", "title", "markdown"]).to_pylist()
        for row in rows:
            total += 1
            title = row["title"] or ""
            low = title.lower()
            kind = act_type(title)
            types[kind] += 1
            md = row["markdown"] or ""
            lines = md.splitlines()
            money_table = any(TABLE_ROW.match(line) and MONEY.search(line) for line in lines)
            any_money = money_table or bool(MONEY.search(md))
            deadline = bool(DEADLINE.search(md))
            is_corr = low.startswith("ispravak")
            is_cons = bool(CONSOLIDATED.search(title))
            flags = (money_table, any_money, deadline)
            if is_cons:
                consolidated["acts"] += 1
                consolidated["with_money_table"] += flags[0]
                consolidated["with_money"] += flags[1]
                consolidated["with_deadline"] += flags[2]
                years_consolidated[row["year"]] += 1
            if is_corr:
                corrigenda["acts"] += 1
                corrigenda["of_consolidated_text"] += is_cons
                years_corrigenda[row["year"]] += 1
            if kind == "zakon":
                if AMENDMENT.search(title) or low.startswith("zakon o izmjen") or "izmjen" in low[:60]:
                    laws["amendment_laws"] += 1
                else:
                    laws["other_laws"] += 1
                    laws["other_laws_with_money_table"] += flags[0]
                    laws["other_laws_with_money"] += flags[1]
                    laws["other_laws_with_deadline"] += flags[2]
                    laws["other_laws_money_table_or_deadline"] += flags[0] or flags[2]
    print("acts:", total)
    print("by title prefix:", dict(types.most_common()))
    print("consolidated texts:", dict(consolidated))
    print("corrigenda:", dict(corrigenda))
    print("laws:", dict(laws))
    span = range(1990, 2027)
    print("consolidated per year:", [years_consolidated.get(y, 0) for y in span])
    print("corrigenda per year:", [years_corrigenda.get(y, 0) for y in span])


main()
