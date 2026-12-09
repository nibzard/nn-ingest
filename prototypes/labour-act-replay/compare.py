"""The comparison of two acts: the replay and the official consolidated text.

The comparison aligns the articles of the two acts by the similarity of their words. For each pair
it compares the chapter and the heading inside the chapter above the article, the title, and the
text. It counts the pairs at four levels:

    equal      the text is the same
    form       the text differs only in the case of letters or in the direction of a quote mark
    reference  the text is the same when each number of a cross-reference to an article is a mask
    different  the text has other differences

Each difference goes to the report, with the words that differ. The function "whole" compares the two
texts as words, from the preamble to the last article.

Usage: python3 compare.py REPLAYED_FILE OFFICIAL_FILE [REPORT_FILE]
"""
from __future__ import annotations

import difflib
import re
import sys
from collections import Counter

import actmodel

LEVELS = ("equal", "form", "reference", "different")


def mask(text: str) -> str:
    """Each number of a cross-reference to an article becomes #."""
    return re.sub(r"(člank[aoui]|članc[aieu]|čl\.)\s+(\d+[a-z]?(?:\.\s*[a-z])?)", r"\1 #", text)


def form(text: str) -> str:
    return actmodel.loose(text).casefold()


def level(replayed: str, official: str) -> str:
    if replayed == official:
        return "equal"
    if form(replayed) == form(official):
        return "form"
    if mask(form(replayed)) == mask(form(official)):
        return "reference"
    return "different"


def word_diff(replayed: str, official: str, limit: int = 4) -> list[str]:
    """The spans of words that differ."""
    out = []
    matcher = difflib.SequenceMatcher(None, replayed.split(), official.split(), autojunk=False)
    spans = [op for op in matcher.get_opcodes() if op[0] != "equal"]
    for tag, i1, i2, j1, j2 in spans[:limit]:
        out.append(f"-[{' '.join(matcher.a[i1:i2])[:110]}] +[{' '.join(matcher.b[j1:j2])[:110]}]")
    if len(spans) > limit:
        out.append(f"… {len(spans) - limit} more spans")
    return out


def words(text: str) -> set[str]:
    return set(form(text).split())


def align(replayed: list[actmodel.Article], official: list[actmodel.Article]) -> list[tuple[int, int]]:
    """Pairs (index in the replay, index in the official text) by dynamic programming."""
    sets_a = [words(actmodel.flatten_article(a)) for a in replayed]
    sets_b = [words(actmodel.flatten_article(b)) for b in official]
    gap = 0.6
    rows, cols = len(replayed), len(official)
    score = [[0.0] * (cols + 1) for _ in range(rows + 1)]
    step = [[0] * (cols + 1) for _ in range(rows + 1)]
    for i in range(1, rows + 1):
        score[i][0], step[i][0] = -gap * i, 1
    for j in range(1, cols + 1):
        score[0][j], step[0][j] = -gap * j, 2
    for i in range(1, rows + 1):
        for j in range(1, cols + 1):
            union = sets_a[i - 1] | sets_b[j - 1]
            same = len(sets_a[i - 1] & sets_b[j - 1]) / len(union) if union else 1.0
            best, move = score[i - 1][j - 1] + 2 * same - 1, 0
            if score[i - 1][j] - gap > best:
                best, move = score[i - 1][j] - gap, 1
            if score[i][j - 1] - gap > best:
                best, move = score[i][j - 1] - gap, 2
            score[i][j], step[i][j] = best, move
    pairs, i, j = [], rows, cols
    while i or j:
        move = step[i][j]
        if move == 0:
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif move == 1:
            i -= 1
        else:
            j -= 1
    return pairs[::-1]


def load(path: str) -> actmodel.Act:
    text = actmodel.read(path)
    if "consolidated" in path:
        return actmodel.parse_act_consolidated(text)
    lines = text.split("\n")
    first = next(n for n, line in enumerate(lines) if actmodel.ARTICLE_HEAD.match(line.strip()))
    last = next((n for n in range(first, len(lines)) if actmodel.END_OF_ACT.match(lines[n].strip())), len(lines))
    act = actmodel.build_act([b for b in actmodel.all_blocks("\n".join(lines[:last]), typography=False) if b],
                             marked_titles=True, notes=[])
    act.after = [" ".join(b) for b in actmodel.all_blocks("\n".join(lines[last:]), typography=False) if b]
    return act


def spread(text: str) -> str:
    """A space comes after the number of a paragraph. Some pages of the dataset have none."""
    return re.sub(r"\)(?=\w)", ") ", text)


def whole(replayed_path, official_path) -> list[str]:
    """The differences between the two texts as words: the text before the first heading, the headings
    and the articles. A block boundary is not a difference, because a page can print one paragraph in
    two blocks. The heading above an article has no marker in this comparison."""
    official, start = actmodel.read(str(official_path)), r"^## ZAKON O RADU"
    theirs = actmodel.preamble(official, start) + [" ".join(lines) for lines in actmodel.act_blocks(official, start)[0]]
    ours = [" ".join(lines).removeprefix(actmodel.TITLE_MARKER)
            for lines in actmodel.all_blocks(actmodel.read(str(replayed_path)), typography=False) if lines]
    return word_diff(spread(" ".join(ours)), spread(" ".join(theirs)), limit=40)


def heads_text(article: actmodel.Article) -> list[tuple[str, str]]:
    return [(h.kind, form(f"{h.label}. {h.text}")) for h in article.heads]


def compare(replayed: actmodel.Act, official: actmodel.Act) -> tuple[Counter, list[str]]:
    report: list[str] = []
    counts: Counter = Counter()
    pairs = align(replayed.articles, official.articles)
    counts["pairs"] = len(pairs)
    counts["only_replay"] = len(replayed.articles) - len(pairs)
    counts["only_official"] = len(official.articles) - len(pairs)
    for name in ("before", "after"):
        shell_a, shell_b = getattr(replayed, name), getattr(official, name)
        if shell_a != shell_b:
            report.append(f"SHELL {name}: replay {len(shell_a)} blocks | official {len(shell_b)} blocks: "
                          + " ".join(word_diff(" ".join(shell_a), " ".join(shell_b))))
            counts[f"shell_{name}"] += 1
    for i, j in pairs:
        a, b = replayed.articles[i], official.articles[j]
        lines = []
        if actmodel.article_heads_text(a) != actmodel.article_heads_text(b):
            lines.append(f"HEADS replay {actmodel.article_heads_text(a) or '-'} | official {actmodel.article_heads_text(b) or '-'}")
        if a.title != b.title:
            lines.append(f"TITLE replay «{a.title}» | official «{b.title}»")
        text_a, text_b = actmodel.flatten_article(a), actmodel.flatten_article(b)
        where = level(text_a, text_b)
        counts[f"body_{where}"] += 1
        if where != "equal":
            lines.append(f"BODY {where}: " + " ".join(word_diff(text_a, text_b)))
        for line in lines:
            report.append(f"{a.label} / {b.label}: {line}")
        counts["articles_with_differences"] += bool(lines)
    return counts, report


def main() -> int:
    replayed, official = load(sys.argv[1]), load(sys.argv[2])
    counts, report = compare(replayed, official)
    for line in report:
        print(line)
    print(dict(counts))
    if len(sys.argv) > 3:
        open(sys.argv[3], "w", encoding="utf-8").write("\n".join(report) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
