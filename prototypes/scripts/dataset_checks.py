"""Count two dataset properties: the article count against the headings, and links in corrigenda.

Usage: python3 -I dataset_checks.py TEXTS.parquet
"""
import re
import sys
from collections import Counter
import pyarrow.parquet as pq

HEADING = re.compile(r"(?m)^Članak\s+(\d+)\.")
ACT_LINK = re.compile(r"\]\(\s*<?https?://(?:www\.)?(?:nn\.hr|narodne-novine\.nn\.hr)/clanci/sluzbeni/[^)\s>]+")
stats = Counter()
examples = {}
pf = pq.ParquetFile(sys.argv[1])
cols = ["year", "issue_number", "act_number", "title", "article_count", "markdown"]
for rg in range(pf.metadata.num_row_groups):
    for row in pf.read_row_group(rg, columns=cols).to_pylist():
        title = (row["title"] or "").lower()
        md = row["markdown"] or ""
        count = row["article_count"]
        headings = len(HEADING.findall(md))
        stats["acts"] += 1
        if count is None:
            stats["article_count null"] += 1
        elif count != headings:
            stats["article_count differs"] += 1
            kind = "count is 0" if count == 0 else ("count lower than headings" if count < headings else "count higher than headings")
            stats[kind] += 1
            split = len(re.findall(r"(?m)^Članak$", md))
            stats[f"{kind}; split heading present"] += bool(split)
            examples.setdefault(kind, []).append(f"{row['year']}/{row['issue_number']}/{row['act_number']} count {count}, headings {headings}, title {title[:50]}")
        if title.startswith("ispravak"):
            stats["corrigenda"] += 1
            stats["corrigenda with act link"] += bool(ACT_LINK.search(md))
            if not ACT_LINK.search(md):
                examples.setdefault("corrigendum without link", []).append(f"{row['year']}/{row['issue_number']}/{row['act_number']} {title[:70]}")
for key, value in sorted(stats.items()):
    print(f"{key}: {value}")
for key, values in examples.items():
    print(f"-- examples: {key}")
    for value in values[:4]:
        print("   ", value)
