"""Segment the text of one act into statements.

The input is the Markdown of the act from the full-text dataset, and a list of line ranges.
Each range is one statement or one structural element (a heading, a signature block).
A statement range that holds several sentences gives one unit for each sentence.
A range with "table_rows" takes its cells from the tables file next to the Markdown.

Usage: python3 -I segment.py ACT.raw.md RANGES.json UNITS.json
"""
import json
import re
import sys

SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-Ž(«])")
LABEL = re.compile(r"^\(\d+\)\s*")
JOIN = "­​‌‍﻿"
SPACE = "    ⁠"


def normalize(text):
    for char in JOIN:
        text = text.replace(char, "")
    for char in SPACE:
        text = text.replace(char, " ")
    text = text.replace("*", "")
    return re.sub(r"\s+", " ", text).strip()


def main():
    raw_path, ranges_path, out_path = sys.argv[1:4]
    lines = open(raw_path, encoding="utf-8").read().split("\n")
    ranges = json.load(open(ranges_path, encoding="utf-8"))
    tables_path = raw_path.removesuffix(".raw.md") + ".tables.json"
    table_rows = json.load(open(tables_path, encoding="utf-8"))["rows"]

    owner = {}
    for rng in ranges:
        start, end = rng["lines"]
        assert start <= end, rng
        for number in range(start, end + 1):
            assert number not in owner, f"line {number} is in two ranges"
            owner[number] = rng
    first, last = ranges[0]["lines"][0], ranges[-1]["lines"][1]
    missing = [n for n in range(first, last + 1) if lines[n - 1].strip() and n not in owner]
    assert not missing, f"lines without a range: {missing}"

    units = []
    article = part = None
    for rng in ranges:
        start, end = rng["lines"]
        text = normalize(" ".join(lines[start - 1 : end]))
        if rng.get("role") == "article":
            hit = re.search(r"Članak\s+(\d+)\.", text)
            assert hit, text
            article = int(hit.group(1))
            continue
        if rng.get("role") == "part":
            part = text
            continue
        if not rng.get("id"):
            continue
        text = LABEL.sub("", text)
        if rng.get("nosplit") or rng.get("table_rows"):
            pieces = [text]
        else:
            pieces = SENTENCE_END.split(text)
        cells = None
        if rng.get("table_rows"):
            first_row, last_row = rng["table_rows"]
            cells = [row["cells"] for row in table_rows[first_row : last_row + 1]]
        for index, piece in enumerate(pieces, start=1):
            unit_id = rng["id"] if len(pieces) == 1 else f"{rng['id']}.s{index}"
            unit = {"id": unit_id, "range_id": rng["id"], "article": article, "part": part,
                    "lines": [start, end], "text": piece}
            if cells:
                unit["cells"] = cells
            units.append(unit)
    json.dump(units, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(units)} statement units in {len(ranges)} ranges")
    for unit in units:
        print(f"{unit['id']:22} art {unit['article']!s:>4}  L{unit['lines'][0]:<4} {unit['text']}")
        for row in unit.get("cells", []):
            print(f"{'':22} {'':9}  {'':6}     | " + " | ".join(row))


main()
