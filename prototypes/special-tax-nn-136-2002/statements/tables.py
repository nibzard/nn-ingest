"""Extract the layout tables of a Narodne novine HTML page as cells.

The dataset Markdown keeps the text of a table but not its cells. On the source
page each cell starts after a tab stop, so the tab stops give the cells.

Usage: python3 -I tables.py PAGE.html OUT.json URL
"""
import hashlib
import json
import re
import sys
from datetime import date
from html import unescape

PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S)
TAB = re.compile(r"<span style='mso-tab-count:\s*\d+'>\s*</span>")
STOPS = re.compile(r"tab-stops:([^;']*)")
TAG = re.compile(r"<[^>]+>")


def main():
    page_path, out_path, url = sys.argv[1:4]
    raw = open(page_path, "rb").read()
    rows = []
    for paragraph in PARAGRAPH.finditer(raw.decode("utf-8", errors="replace")):
        body = paragraph.group(1)
        if not TAB.search(body):
            continue
        cells = [TAG.sub("", part) for part in TAB.split(body)]
        cells = [" ".join(unescape(cell).replace("\xa0", " ").split()) for cell in cells]
        stops = STOPS.search(paragraph.group(0))
        rows.append({"stops": (stops.group(1).strip() if stops else ""), "cells": cells})
    out = {
        "source": {"url": url, "fetched": str(date.today()), "bytes": len(raw),
                   "sha256": hashlib.sha256(raw).hexdigest()},
        "rows": rows,
    }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(rows)} layout paragraphs in {out_path}")
    for index, row in enumerate(rows):
        print(f"{index:3} [{row['stops']}] " + " | ".join(row["cells"]))


main()
