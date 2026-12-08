"""Print the rows and cells of each table in an HTML file.

Usage: python3 -I html_tables.py PAGE.htm
"""
import sys
from html.parser import HTMLParser


class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.stack = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
            self.stack.append(tag)
        elif tag == "tr" and self.stack:
            self.row = []
            self.tables[-1].append(self.row)
        elif tag in ("td", "th") and self.row is not None:
            self.cell = [[dict(attrs).get("colspan", "1")], []]
            self.row.append(self.cell)

    def handle_endtag(self, tag):
        if tag == "table" and self.stack:
            self.stack.pop()
            self.row = None
        elif tag == "tr" and self.row is not None:
            self.row = None
        elif tag in ("td", "th") and self.cell is not None:
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[1].append(data)


parser = Tables()
parser.feed(open(sys.argv[1], encoding="utf-8", errors="replace").read())
for index, rows in enumerate(parser.tables, start=1):
    print(f"--- table {index}: {len(rows)} rows")
    for cells in rows:
        out = []
        for cell in cells:
            text = " ".join("".join(cell[1]).split())
            out.append(f"[x{cell[0][0]}] {text!r}")
        print("  | " + " | ".join(out))
