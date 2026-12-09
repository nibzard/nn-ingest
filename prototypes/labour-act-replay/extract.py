"""Write the raw texts of the first chain of the Labour Act from the full-text dataset.

The chain starts with the Act of 1995. It ends with the consolidated text of 2004.

Usage: python3 -I extract.py TEXTS.parquet OUTPUT_DIR
"""
import sys
from pathlib import Path

import pyarrow.parquet as pq

CHAIN = [
    ("base", 1995, 38, "758"),
    ("corrigendum", 1995, 54, "1068"),
    ("corrigendum", 1995, 65, "1168"),
    ("amendment", 2001, 17, "309"),
    ("amendment", 2001, 82, "1405"),
    ("amendment", 2003, 114, "1574"),
    ("corrigendum-of-amendment", 2003, 142, "2089"),
    ("amendment", 2004, 30, "825"),
    ("consolidated", 2004, 137, "2415"),
]


def file_name(role, year, issue, act):
    return f"nn-{issue}-{year}-act-{act}.{role}.md"


def main():
    parquet, out = Path(sys.argv[1]), Path(sys.argv[2])
    table = pq.read_table(parquet, columns=["year", "issue_number", "act_number", "title", "markdown"])
    rows = {(r["year"], r["issue_number"], str(r["act_number"])): r for r in table.to_pylist()}
    out.mkdir(parents=True, exist_ok=True)
    for role, year, issue, act in CHAIN:
        row = rows[(year, issue, act)]
        text = row["markdown"] or ""
        name = file_name(role, year, issue, act)
        (out / name).write_text(text, encoding="utf-8")
        title = " ".join((row["title"] or "").split())
        print(f"{name:<50} {len(text):>7} chars | {title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
