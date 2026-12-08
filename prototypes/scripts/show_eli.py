"""Print the ELI and related fields of selected acts.

Usage: python3 -I show_eli.py TEXTS.parquet YEAR ISSUE ACT [YEAR ISSUE ACT ...]
"""
import sys
import pyarrow.parquet as pq

keys = {(sys.argv[i], sys.argv[i + 1], sys.argv[i + 2]) for i in range(2, len(sys.argv), 3)}
pf = pq.ParquetFile(sys.argv[1])
cols = ["part", "year", "issue_number", "act_number", "eli", "title", "publication_date"]
found = set()
for rg in range(pf.metadata.num_row_groups):
    for row in pf.read_row_group(rg, columns=cols).to_pylist():
        key = (str(row["year"]), str(row["issue_number"]), str(row["act_number"]))
        if key in keys and key not in found:
            found.add(key)
            print({k: row[k] for k in cols})
    if found == keys:
        break
