"""The editorial pass: the changes that the editor of the consolidated text of 2004 made.

The amending texts and the corrigenda do not give the consolidated text of 2004 exactly. Its editor
did more: numbered the articles again, wrote the cross-references with the new numbers, put seven
transitional articles in a new last chapter, corrected errors of the earlier texts, changed some
words, and wrote a new preamble. The consolidated text is the source of this second kind of records.
Each record quotes that text.

This program writes two record files from the consolidated text:

    replay/editorial.replay       the structure: the text before and after the articles, the numbers of
                                  the articles, the cross-references, the last chapter with Articles
                                  251 to 257, and the numbers of three paragraphs
    replay/editorial-text.replay  the words: one record "replace" for each span of words that differs,
                                  in the headings above the articles, the paragraphs and the items

Each new text of a record is in a line of "|" above it. The old text of a record is the span of words
that differs. The span has words of context when it alone is not unique in its unit, or when it is
short. Two spans with one word between them are one record. The flag "#N" names the N-th place of
the old text in its unit; a record has it only when context does not make the old text unique.
The program does not check the files that it writes. The provenance check of records.py and the
comparison of replay.py do it.

Usage: python3 editorial.py
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

import actmodel
import engine
import records
import replay
import sources
from actmodel import CLOSE, OPEN
from records import Record

STRUCTURE, TEXT = replay.REPLAY / "editorial.replay", replay.REPLAY / "editorial-text.replay"
SOURCE_LINE = f"source {replay.OFFICIAL.name} text"
TITLE_LINE = "title Pročišćeni tekst Zakona o radu, NN 137/2004"
NUMBERING = [("245", "delete"), ("act", "renumber_articles"), ("act", "renumber_references"), ("act", "renumber_sections")]
LAST_CHAPTER = "PRIJELAZNE I ZAVRŠNE ODREDBE"
WIDTHS = [(0, 0), (1, 1), (2, 2), (1, 0), (0, 1), (2, 1), (1, 2), (3, 3), (5, 5)]
SHORT = re.compile(r"^\W{0,2}\w{1,2}\W{0,2}$")


def rec(address: str, op: str = "replace", *args: str) -> Record:
    """A record of the editorial pass, as the engine reads it from the file."""
    return Record(0, address, op, list(args), editorial=True)


class Skeleton:
    """The consolidated text as one line, with "[qK]" in the place of each quoted span."""

    def __init__(self) -> None:
        self.text = records.skeleton(sources.load(str(replay.OFFICIAL), "text")[0])[0]
        self.bounds = [0] + [m.end() for m in re.finditer(r"[.;:] ", self.text)] + [len(self.text)]

    def span(self, text: str) -> tuple[int, int] | None:
        match = re.search(records.with_quotes(actmodel.one_space(text)), self.text)
        return (match.start(), match.end()) if match else None

    def line(self, *texts: str) -> str:
        """The sentences around the texts. The line is in the skeleton once."""
        spans = [self.span(text) for text in texts]
        if any(span is None for span in spans):
            raise ValueError(f"a text is not in the consolidated text: {next(t for t, s in zip(texts, spans) if s is None)[:80]!r}")
        first, last = min(s[0] for s in spans), max(s[1] for s in spans)
        lefts = [p for p in self.bounds if p <= first][::-1]
        rights = [p for p in self.bounds if p >= last]
        for radius in range(len(self.bounds)):
            window = self.text[lefts[min(radius, len(lefts) - 1)]:rights[min(radius, len(rights) - 1)]].strip()
            if window and self.text.count(window) == 1:
                return window
        raise ValueError("no part of the consolidated text is unique")


def quoted(text: str) -> str:
    """A literal for a record file: the two signs "\\n" are a line break."""
    if '"' in text or "\\" in text:
        raise ValueError(f"a literal has a quote or a backslash: {text[:60]!r}")
    return '"' + text.replace("\n", "\\n") + '"'


class Writer:
    """Writes the lines of a record file and applies each record to the act at the same time."""

    def __init__(self, act: actmodel.Act, skel: Skeleton, comment: list[str]) -> None:
        self.engine, self.skel, self.lines = engine.Engine(act), skel, [*comment, SOURCE_LINE, TITLE_LINE, "@0"]
        self.count = 0

    def emit(self, address: str, op: str, *args: str, source: tuple[str, ...] = ()) -> Record:
        """ARGS are the literals of the record. SOURCE holds the texts for the line of "|"."""
        if source:
            self.lines.append("| " + self.skel.line(*source))
        record = Record(0, address, op, list(args), editorial=True)
        shown = [address, op] + [quoted(records.literal(arg)) if arg[:1] == OPEN else arg for arg in args]
        self.engine.apply(record)
        if self.engine.errors:
            raise ValueError("\n".join(self.engine.errors))
        self.count += 1
        self.lines.append(" ".join(shown))
        return record


def heading_text(heading: actmodel.Heading) -> str:
    return f"{heading.label}. {heading.text}"


def write_structure(act: actmodel.Act, official: actmodel.Act, skel: Skeleton) -> actmodel.Act:
    out = Writer(act, skel, [
        "# The editorial pass: the structure. The program editorial.py writes this file from the consolidated",
        "# text, NN 137/2004. The records come in the order in which they change the act.",
        "",
        "# The consolidated text has the preamble and the signature of 2004, and nothing after the last article.",
    ])
    out.emit("before", "=", *(OPEN + block + CLOSE for block in official.before), source=tuple(official.before))
    out.emit("after", "=", OPEN + CLOSE)
    out.lines.append("# The entry into force of 1995 is not in the consolidated text. Its articles are numbered 1 to 257,")
    out.lines.append("# and its cross-references have the new numbers.")
    for address, op in NUMBERING:
        out.emit(address, op)
    out.lines.append("# The editor corrected the chapter heading above Article 96. The eight headings inside chapters XIX")
    out.lines.append("# and XXV have Arabic numbers and lower case letters; one of them has a wrong capital letter.")
    for article in act.articles:
        other = official.article(article.label)
        for heading, theirs in zip(article.heads, other.heads):
            if (heading.kind, heading.label) != (theirs.kind, theirs.label):
                raise ValueError(f"the headings above Article {article.label} are not alike: "
                                 f"{actmodel.article_heads_text(article)!r} | {actmodel.article_heads_text(other)!r}")
            if heading.text != theirs.text:
                out.emit(f"{heading.kind}({article.label})", "=", OPEN + heading_text(theirs) + CLOSE, source=(heading_text(theirs),))
    out.lines.append("# Chapter XXVII holds the transitional Articles 251 to 257. Article 251 merges text of three amending acts;")
    out.lines.append("# Articles 252 to 257 are the own Articles 79 to 84 of NN 114/2003. The file 2003-114.replay does not")
    out.lines.append("# apply them to the act, because they do not change an article of the act.")
    last = act.articles[-1].label
    for number, other in enumerate(official.articles[-7:]):
        article = actmodel.clone(other)
        article.heads, article.title = [], article.title
        text = actmodel.render(actmodel.Act(articles=[article])).strip()
        out.emit(last, "insert_article_after", OPEN + text + CLOSE, source=(text,))
        last = other.label
        if number == 0:
            out.emit(last, "prepend_chapter", OPEN + LAST_CHAPTER + CLOSE, source=(LAST_CHAPTER,))
    out.lines.append("# The consolidated text writes an en dash in front of each item with a dash. The texts of 1995")
    out.lines.append("# and 2001 write a hyphen.")
    item = next(item for article in official.articles for para in article.paras for item in para.items if item.label == "-")
    out.emit("act", "dash", OPEN + item.dash + CLOSE, source=(f"{item.dash} {item.text}",))
    out.lines.append("# Three paragraphs have no number in the consolidated text.")
    for article in act.articles:
        other = official.article(article.label)
        for para, theirs in zip(article.paras, other.paras):
            if para.num != theirs.num and theirs.num is None:
                out.emit(f"{article.label}.{para.num}", "unnumber")
    STRUCTURE.write_text("\n".join(out.lines) + "\n", encoding="utf-8")
    print(f"{STRUCTURE.name}: {out.count} records")
    return act


def first_span(wa: list[str], wb: list[str]) -> tuple[int, int, int, int]:
    """The first span of words that differs. Two spans with one word between them are one span."""
    opcodes = difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes()
    n = next(n for n, op in enumerate(opcodes) if op[0] != "equal")
    _, i1, i2, j1, j2 = opcodes[n]
    while n + 2 < len(opcodes) and opcodes[n + 1][0] == "equal" and opcodes[n + 1][2] - opcodes[n + 1][1] <= 1 \
            and opcodes[n + 2][0] != "equal":
        n += 2
        _, _, i2, _, j2 = opcodes[n]
    return i1, i2, j1, j2


def best_record(eng: engine.Engine, address: str, wa: list[str], wb: list[str], op: tuple) -> Record:
    """The record "replace" for a span of words that differs. WA and WB are the words of the replay and of
    the official text. OP is (start, end, start, end). The old text gets words of context until it is
    unique in its unit."""
    i1, i2, j1, j2 = op
    target = eng.target(rec(address))
    texts = [container.get() for container in target.containers]
    position = len(" ".join(wa[:i1])) + (1 if i1 else 0)
    fallback = None
    for left, right in WIDTHS:
        if (left, right) == (0, 0) and SHORT.match(" ".join(wa[i1:i2])):
            continue
        left = min(left, i1, j1)
        more = 0
        while more < right and i2 + more < len(wa) and j2 + more < len(wb) and wa[i2 + more] == wb[j2 + more]:
            more += 1
        old, new = " ".join(wa[i1 - left:i2 + more]), " ".join(wb[j1 - left:j2 + more])
        if not old:
            continue
        places = [(n, start) for n, text in enumerate(texts) for start in eng.exact(text, old)]
        mine = [start for start in eng.exact(texts[0], old) if start <= position < start + len(old)]
        if not mine:
            continue
        which = places.index((0, mine[0])) + 1
        args = [OPEN + old + CLOSE, "with", OPEN + new + CLOSE] + ([f"#{which}"] if len(places) > 1 else [])
        record = rec(address, "replace", *args)
        if len(mine) == 1 and len(places) == 1:
            return record
        fallback = fallback or record
    if fallback is None:
        raise ValueError(f"{address}: no record for the span {' '.join(wa[i1:i2])!r} -> {' '.join(wb[j1:j2])!r}")
    return fallback


def write_text(act: actmodel.Act, official: actmodel.Act, skel: Skeleton) -> None:
    out = Writer(act, skel, [
        "# The editorial pass: the words. The program editorial.py writes this file from the consolidated text,",
        "# NN 137/2004: it compares each unit of the replay with the consolidated text, and writes one record",
        "# for each span of words that differs. The line of \"|\" above the records is the unit in the",
        "# consolidated text. A record has the flag \"#N\" when its old text is in the unit more than once.",
    ])
    for article in act.articles:
        other = official.article(article.label)
        if other is None or actmodel.article_heads_text(article) != actmodel.article_heads_text(other) \
                or len(article.paras) != len(other.paras):
            raise ValueError(f"Article {article.label} has not the structure of the consolidated text")
        units = [(f"title({article.label})", other.title)] if article.title != other.title else []
        for para, theirs in zip(article.paras, other.paras):
            if len(para.items) != len(theirs.items):
                raise ValueError(f"Article {article.label}: the paragraphs have not the same items")
            if para.text != theirs.text:
                units.append((f"{article.label}.{para.num or 1}", theirs.text))
            dashes = 0
            for item, their_item in zip(para.items, theirs.items):
                if item.label == "-":
                    dashes += 1
                if item.text != their_item.text:
                    base = f"{article.label}.{para.num or 1}"
                    units.append((f"{base}.{item.label}" if item.label != "-" else f"{base}/-{dashes}", their_item.text))
        for address, text in units:
            target = out.engine.target(rec(address))
            if target is None:
                raise ValueError("\n".join(out.engine.errors))
            container, others = target.containers[0], [c.get() for c in target.containers[1:]]
            span = skel.span(text)
            line = skel.text[span[0]:span[1]] if span and skel.text.count(skel.text[span[0]:span[1]]) == 1 else None
            if line:
                out.lines.append("| " + line)
            for _ in range(80):
                replayed = container.get()
                if replayed == text:
                    break
                wa, wb = replayed.split(), text.split()
                record = best_record(out.engine, address, wa, wb, first_span(wa, wb))
                if line is None:
                    out.lines.append("| " + skel.line(records.literal(record.args[2])))
                out.engine.apply(record)
                if out.engine.errors:
                    raise ValueError("\n".join(out.engine.errors))
                if [c.get() for c in target.containers[1:]] != others:
                    raise ValueError(f"{address}: the record changed another unit: {record.text()}")
                out.count += 1
                out.lines.append(" ".join([address, "replace", quoted(records.literal(record.args[0])), "with",
                                           quoted(records.literal(record.args[2])), *record.args[3:]]))
            else:
                raise ValueError(f"{address}: the records do not give the text of the consolidated text")
    TEXT.write_text("\n".join(out.lines) + "\n", encoding="utf-8")
    print(f"{TEXT.name}: {out.count} records")


def main() -> int:
    act, log, _ = replay.replay(replay.ORDER[:1 + len(replay.AMENDMENTS)])
    for line in log:
        if line.startswith("ERROR"):
            print(line)
    official = actmodel.parse_act_consolidated(actmodel.read(str(replay.OFFICIAL)))
    skel = Skeleton()
    write_structure(act, official, skel)
    write_text(act, official, skel)
    print("run: python3 replay.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
