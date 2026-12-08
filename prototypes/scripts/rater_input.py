"""Write the input file for an independent rater: criteria, units, cells, corrigendum.

Usage: python3 -I rater_input.py UNITS.json ACT.tables.json CORRIGENDUM.tables.json OUT.md
"""
import json
import sys

units = json.load(open(sys.argv[1], encoding="utf-8"))
act_tables = json.load(open(sys.argv[2], encoding="utf-8"))
corr_tables = json.load(open(sys.argv[3], encoding="utf-8"))

head = """# Task: classify the statements of one act

You classify the statements of a Croatian law. You do not write code. You do not formalize anything.
Read the whole act once before you classify.

## The classes

A "record" is a typed rule record. It holds who must, must not, or may do what, under which
conditions, at which time, with which effect. It also holds a definition, a reference to another
law, a status, a schedule, or a repeal.

1. direct
   The record only transcribes the statement. Nobody has to select between readings.
   An open term (for example "market value") is allowed: the record keeps the term, with a flag.
   An undefined term is allowed in the same way.
   A defect that the record only shows, without a decision, is allowed (for example a fine range
   that is inverted): the record keeps the defect, with a flag.
   An actor that the sentence does not name is allowed: the record gets a note.

2. choice
   Two reasonable readings give different records or different results, and the record must select
   one. Or a gap, a conflict, or an error in the source forces a decision that changes the content
   of the record.
   A reading is reasonable only if a competent lawyer can defend it as the meaning of the Act.
   A reading that the sentence itself makes absurd does not count.
   Use this class also when the record must select between two official texts.

3. no_rule
   The statement is not a norm. It has no status, duty, right, power, meaning, or reference that a
   record can hold. (Example: a statement of who adopted the text.)

## Rules

- Classify each unit from the text of the act. Do not use knowledge from outside the act, except
  the general conventions of legal language and the corrigendum below.
- A table in the dataset text is flat. The cells below come from the tab stops of the source page.
  Use the cells.
- Give a class for every unit. Do not skip a unit.

## Output

Write one JSON array to the output path that you get. Do not print the array. Each element is:

  {"id": "<unit id>",
   "class": "direct" | "choice" | "no_rule",
   "readings": ["<reading 1>", "<reading 2>"],        (only for "choice"; else [])
   "selected": "<the reading that you select>",          (only for "choice"; else "")
   "settled": "context" | "usage" | "no",               (only for "choice"; else "")
   "open_terms": ["<term>"],
   "other_law": ["<reference to another law>"],
   "reason": "<one sentence>"}

For "settled": "context" = other provisions or the purpose of the act settle the reading;
"usage" = a convention of legal language settles it; "no" = nothing in the act settles it.

Do not read any other file. Do not look at the repository.

## The act

Zakon o posebnim porezima na osobne automobile, ostala motorna vozila, plovila i zrakoplove
(pročišćeni tekst), NN 136/2002, act 2196. The unit id gives the article, the paragraph (p), the
item (i) and the sentence (s).

"""

out = [head]
for unit in units:
    where = f"Article {unit['article']}" if unit["article"] else "Preamble"
    out.append(f"### {unit['id']} ({where})\n")
    out.append(unit["text"] + "\n")
    for row in unit.get("cells", []):
        out.append("- " + " | ".join(row) + "\n")
    out.append("\n")

out.append("""## The corrigendum

Ispravak (corrigendum) NN 44/2003, act 573. It says: "U članku 6. stavku 1. točka 2. i 3. trebaju
glasiti:" (In Article 6, paragraph 1, items 2 and 3 shall read:). Then it gives these tables.
On the page of the corrigendum, the upper bound of row 3 of the aircraft table is damaged
(it shows "13 ... 0"). Its tab stops show that the damaged cell is the "do" (up to) column.

""")
for index, row in enumerate(corr_tables["rows"]):
    out.append(f"- corrigendum row {index}: " + " | ".join(row["cells"]) + "\n")
open(sys.argv[4], "w", encoding="utf-8").write("".join(out))
print(len(units), "units written to", sys.argv[4])
