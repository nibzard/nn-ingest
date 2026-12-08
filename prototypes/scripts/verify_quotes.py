"""Check that prose paragraphs of a literate Catala file are quotes of the source acts.

Usage: python3 -I verify_quotes.py TEXTS.parquet CATALA_FILE...
"""
import html
import re
import sys

import pyarrow.parquet as pq

ACTS = [
    (1994, 47, "819"),
    (1994, 51, "904"),
    (1997, 139, "1976"),
    (1999, 105, "1745"),
    (2000, 55, "1213"),
    (2000, 127, "2361"),
    (2001, 107, "1760"),
    (2002, 136, "2196"),
    (2003, 44, "573"),
]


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


def paragraphs(path):
    out = []
    para = []
    in_code = False
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if line.startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            own = (
                not line.strip()
                or line.startswith("#")
                or line.startswith("|")
                or line.startswith(">")
                or line.startswith("    ")
            )
            if own:
                if para:
                    out.append(" ".join(para))
                    para = []
                continue
            para.append(line.strip())
    if para:
        out.append(" ".join(para))
    return out


def main():
    table = pq.read_table(
        sys.argv[1],
        columns=["year", "issue_number", "act_number", "title", "markdown"],
        filters=[("year", ">=", 1994), ("year", "<=", 2003)],
    )
    rows = table.to_pylist()
    texts = {}
    for row in rows:
        key = (row["year"], row["issue_number"], row["act_number"])
        if key in ACTS:
            texts[key] = norm(row["markdown"])
    missing = [a for a in ACTS if a not in texts]
    print("acts loaded:", len(texts), "missing:", missing)
    bad = 0
    for path in sys.argv[2:]:
        print("==", path.rsplit("/", 1)[-1])
        for para in paragraphs(path):
            hits = [f"{k[0]}/{k[1]}" for k, t in texts.items() if para in t]
            if not hits:
                bad += 1
            print(("  OK   " + ",".join(hits)) if hits else "  ??   -----", "|", para[:110])
    print("paragraphs not found verbatim:", bad)


main()
