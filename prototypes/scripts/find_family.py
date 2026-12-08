"""List the acts of one law family by title.

Usage: python3 -I find_family.py TEXTS.parquet NEEDLE
"""
import sys
import pyarrow.parquet as pq

needle = sys.argv[2].lower()
pf = pq.ParquetFile(sys.argv[1])
seen = set()
for rg in range(pf.metadata.num_row_groups):
    cols = ["year", "issue_number", "act_number", "eli", "title"]
    for row in pf.read_row_group(rg, columns=cols).to_pylist():
        title = (row["title"] or "").lower()
        if needle in title and "porez" in title:
            key = (row["eli"])
            if key not in seen:
                seen.add(key)
                print(row["year"], row["issue_number"], row["act_number"], "|", row["title"][:110], "|", row["eli"])
