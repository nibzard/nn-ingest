"""Tell where each numeric constant of the L4 model comes from.

The script reads the constants of the model, with the same rule as `whole-act/mutate.py`. For each
distinct constant it looks for the number, as text, in this order: the statement of the block, another
part of the Act, an act that the block cites in an "@ref" line, and the issues given on the command
line. The exit code is 1 when a constant is in none of them.

Usage: python3 -I trace_constants.py MODEL.l4 STATEMENTS.json RAW_SOURCE.md TEXTS.parquet [YEAR/ISSUE ...]
"""
import json
import re
import sys
from collections import Counter
from decimal import Decimal

import pyarrow.parquet as pq

ID_LINE = re.compile(r"^-- (art\d+\S*|preamble\.\S+)$")
REF_LINE = re.compile(r"^@ref NN (\d+)/(\d{4})")
CROATIAN_NUMBER = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+|\d+")


def tokens(lines):
    """(line, start, end) of each numeric constant of the model, as in mutate.py."""
    out = []
    zone = "model"
    for n, line in enumerate(lines):
        if line.startswith("--"):
            text = line[2:].strip()
            if text.startswith("Test data"):
                zone = "data"
            elif text.startswith("Test"):
                zone = "test"
            elif text.startswith(("art", "preamble")):
                zone = "model"
            continue
        if zone != "model" or line.lstrip().startswith(("#", "@")):
            continue
        masked = re.sub(r'"[^"]*"|`[^`]*`', lambda m: " " * len(m.group()), line)
        out += [(n, m.start(), m.end()) for m in re.finditer(r"(?<![\w.])\d[\d_]*(\.\d+)?%?", masked)]
    return out


def numbers_in(text):
    """The numbers of a Croatian text in one normal form: "50.000,00" and "50000" both give "50000"."""
    out = set()
    for m in CROATIAN_NUMBER.finditer(text):
        s = m.group(0)
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", s):
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        out.add(Decimal(s).normalize())
    return out


def forms(token):
    """The numbers that a constant of the model can stand for: "5%" and "0.05" both give 5."""
    plain = token.rstrip("%").replace("_", "")
    value = Decimal(plain)
    out = [value]
    if re.fullmatch(r"0\.\d+", plain):
        out.append(value * 100)
    return out


def main():
    model, statements_path, raw_path, parquet_path = sys.argv[1:5]
    extra = [tuple(int(x) for x in a.split("/")) for a in sys.argv[5:]]
    statements = json.load(open(statements_path, encoding="utf-8"))["statements"]
    text_of = {s["id"]: s["text"] for s in statements}
    act = open(raw_path, encoding="utf-8").read()
    lines = open(model, encoding="utf-8").read().split("\n")

    block, refs, id_at, refs_at = None, [], [], {}
    for n, line in enumerate(lines):
        if line.startswith("--") and ID_LINE.match(line):
            block, refs = ID_LINE.match(line).group(1), []
        m = REF_LINE.match(line)
        if m:
            refs.append((int(m.group(2)), int(m.group(1))))
        id_at.append(block)
        refs_at[block] = list(refs)

    issues = {ref for refs in refs_at.values() for ref in refs} | set(extra)
    table = pq.read_table(parquet_path, columns=["year", "issue_number", "markdown"])
    numbers_of_issue = {}
    for row in table.to_pylist():
        key = (row["year"], row["issue_number"])
        if key in issues:
            numbers_of_issue.setdefault(key, set()).update(numbers_in(row["markdown"] or ""))

    first = {}
    for n, a, b in tokens(lines):
        first.setdefault(lines[n][a:b], (n, a, b))
    where = Counter()
    untraced = []
    for token in sorted(first, key=lambda t: first[t][0]):
        n, a, b = first[token]
        sid = id_at[n]
        wanted = forms(token)
        place = None
        if sid in text_of and any(w in numbers_in(text_of[sid]) for w in wanted):
            place = "statement"
        elif any(w in numbers_in(act) for w in wanted):
            place = "act"
        else:
            for ref in refs_at[sid]:
                if any(w in numbers_of_issue.get(ref, set()) for w in wanted):
                    place = "cited act"
                    break
            if place is None:
                for ref in extra:
                    if any(w in numbers_of_issue.get(ref, set()) for w in wanted):
                        place = "command line"
                        break
        if place is None:
            untraced.append((sid, token, lines[n].strip()[:80]))
        else:
            where[place] += 1
    print("distinct constants in the model:", len(first))
    print("in the statement of the block:", where["statement"])
    print("in another part of the Act:", where["act"])
    print("in an act cited with @ref:", where["cited act"])
    print("in an issue from the command line:", where["command line"])
    print("in none of them:", len(untraced))
    for sid, token, line in untraced:
        print(f"  {sid:<20} {token:>8}  | {line}")
    return 1 if untraced else 0


if __name__ == "__main__":
    sys.exit(main())
