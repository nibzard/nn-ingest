"""Check that prose paragraphs of a literate Catala file are quotes of the source acts.

Usage: python3 -I verify_quotes.py TEXTS.parquet CATALA_FILE...
       python3 -I verify_quotes.py --coverage STATEMENTS.json SOURCE.raw.md TEXTS.parquet MODEL_FILE...

With --coverage, the script also lists the model file that holds each statement of the records.
A model file is a literate Catala file or an L4 file. An L4 file holds a statement when a block of
comment lines names the statement ("-- art9.p3.s1"), quotes it, and code follows the block.
The script needs --coverage for an L4 file.
"""
import html
import json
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
    # A soft hyphen or a zero-width space marks a hyphenation point inside a word.
    text = re.sub("[\u00ad\u200b]\\s*", "", text)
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


def how_held(text, own, paras):
    """Tell how the quoted paragraphs of a Catala file hold a statement."""
    best = None
    for para in paras:
        if text in para:
            return "text"
        if para in own:
            best = "lines"
    return best


def l4_blocks(path):
    """Give the comment blocks of an L4 file as (comment lines, code follows the block)."""
    out, comments, code = [], [], False
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if line.startswith("--"):
                if code:
                    out.append((comments, True))
                    comments, code = [], False
                comments.append(line[2:].strip())
            elif line.strip():
                code = True
    if comments:
        out.append((comments, code))
    return out


def source_lines(records, source_path):
    """Give the normalized lines of the source page for each statement, by id."""
    lines = open(source_path, encoding="utf-8").read().split("\n")
    return {rec["id"]: norm(" ".join(lines[rec["lines"][0] - 1 : rec["lines"][1]])) for rec in records}


def l4_quote(text, comments):
    """Give the run [i, j) of the comment lines of an L4 file that is the text, or None."""
    return next(((i, j) for i in range(len(comments)) for j in range(i + 1, len(comments) + 1)
                 if norm(" ".join(comments[i:j])) == text), None)


def l4_holds(rec, blocks):
    """Tell how an L4 file holds a statement: None, "no code", or "quote and code"."""
    codes = [code for comments, code in blocks if rec["id"] in comments and l4_quote(norm(rec["text"]), comments)]
    if not codes:
        return None
    return "quote and code" if any(codes) else "no code"


def coverage(records, own, model_paths):
    models = [(path.rsplit("/", 1)[-1], paragraphs(path) if not path.endswith(".l4") else None,
               l4_blocks(path) if path.endswith(".l4") else None) for path in model_paths]
    held = 0
    for rec in records:
        hits = []
        for name, paras, blocks in models:
            how = l4_holds(rec, blocks) if blocks else how_held(norm(rec["text"]), own[rec["id"]], paras)
            if how:
                hits.append(f"{name} ({how})")
        held += bool(hits)
        print(f"  {'held   ' if hits else 'MISSING'} {rec['id']:<20} {rec['lines'][0]:>3}-{rec['lines'][1]:<3} {', '.join(hits)}")
    print(f"statements held by a model file: {held} of {len(records)}")
    print('"text": the statement is in a quoted paragraph. "lines": a quoted paragraph is in the lines of the statement.')
    print('"quote and code": an L4 block names the statement, quotes it, and code follows.')


def l4_found(rec, quoted, own, texts):
    """Tell how the quoted lines of a statement are verbatim: "text", "lines", or None.

    A table is not one run of text in the Markdown of the dataset. So each quoted line of a
    table must be in the lines of the statement on the source page. Italic marks do not count.
    """
    if any(norm(rec["text"]) in t for t in texts.values()):
        return "text"
    flat = own.replace("*", "")
    if all(norm(line).replace("*", "") in flat for line in quoted):
        return "lines"
    return None


def l4_quotes(path, records, own, texts):
    """Check that each statement that an L4 file quotes is verbatim in one of the acts."""
    bad = 0
    quoted = set()
    for comments, _ in l4_blocks(path):
        for rec in records:
            run = l4_quote(norm(rec["text"]), comments)
            if not run:
                continue
            quoted.add(rec["id"])
            how = l4_found(rec, comments[run[0] : run[1]], own[rec["id"]], texts)
            bad += not how
            print(("  OK   " + how) if how else "  ??   -----", "|", rec["id"])
    print(f"statements quoted in the L4 file: {len(quoted)} of {len(records)} | not found verbatim: {bad}")
    return bad


def main():
    records_path = source_path = None
    if sys.argv[1] == "--coverage":
        records_path, source_path, parquet_path, *catala_paths = sys.argv[2:]
    else:
        parquet_path, *catala_paths = sys.argv[1:]
    table = pq.read_table(
        parquet_path,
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
    records = json.load(open(records_path, encoding="utf-8"))["statements"] if records_path else []
    own = source_lines(records, source_path) if records_path else {}
    if records_path:
        print("== coverage of the statements")
        coverage(records, own, catala_paths)
    bad = 0
    for path in catala_paths:
        print("==", path.rsplit("/", 1)[-1])
        if path.endswith(".l4"):
            if records:
                bad += l4_quotes(path, records, own, texts)
            else:
                print("  use --coverage for an L4 file")
            continue
        for para in paragraphs(path):
            hits = [f"{k[0]}/{k[1]}" for k, t in texts.items() if para in t]
            if not hits:
                bad += 1
            print(("  OK   " + ",".join(hits)) if hits else "  ??   -----", "|", para[:110])
    print("paragraphs not found verbatim:", bad)


main()
