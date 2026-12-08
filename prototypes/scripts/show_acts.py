"""Print parts of the amending acts around a keyword.

Usage: python3 -I show_acts.py TEXTS.parquet KEYWORD BEFORE AFTER YEAR ISSUE ACT [YEAR ISSUE ACT ...]
"""
import html
import re
import sys

import pyarrow.parquet as pq


def norm(text):
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"[​­   ]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def main():
    keyword, before, after = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    triples = [int(x) for x in sys.argv[5:]]
    wanted = {(triples[i], triples[i + 1], str(triples[i + 2])) for i in range(0, len(triples), 3)}
    table = pq.read_table(
        sys.argv[1],
        columns=["year", "issue_number", "act_number", "markdown"],
        filters=[("year", ">=", 1994), ("year", "<=", 2003)],
    )
    for row in table.to_pylist():
        key = (row["year"], row["issue_number"], row["act_number"])
        if key not in wanted:
            continue
        text = norm(row["markdown"])
        print(f"===== {key[0]}/{key[1]}/{key[2]} ({len(text)} chars)")
        for hit in re.finditer(re.escape(keyword), text):
            print("  ...", text[max(0, hit.start() - before) : hit.end() + after], "...")
            print()


main()
