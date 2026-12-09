"""Where each record of the editorial pass comes from, and who wrote each word of the result.

The amending texts do not explain the records of the editorial pass. This program gives each word of
the replayed act its origin while the replay runs: "base" is the base act, and the name of a record
file with the line of the record is the record that wrote the word last. For each record "replace" of
the editorial pass the program then looks at the words that the record changed.

    base        each old word is in the base act. The editor changed the base act
    amended     an amending record wrote at least one old word. The editor changed text that an
                amendment wrote, or the official text does not have a change of an amendment
                (see ":unapplied")
    editorial   a record of the structure of the editorial pass wrote each old word (a new number
                of an article in a reference)
    dataset     the old words are in a source of the dataset and on no official page. The dataset
                differs from the page, and the official text agrees with the page

The class has ":unapplied" when the new words are other words (not a form of the old words) and each
of them stood there before a record changed the old words: the official text does not have that
change. The flag "+printed" is on a record when the page of another act has the new words with one
word of context or more. The program looks for the old words and for the new words, with three words
of context on each side, in each source of the dataset and in the text of the official page of each
act. For the old words it also looks for the words as they were before the record that wrote them,
and before the record before it, to the base act. The evidence names the first text with a result.
A change of a sign only (a hyphen that becomes a dash) is looked for with its signs. The kind of a
change is:

    form         only spaces or punctuation signs differ
    case         only the case of letters differs
    ending       the endings of words differ ("-og" and "-oga", "-om" and "-ome")
    typo         one word is a little different
    reference    a number differs
    style        "sa" becomes "s" in front of a consonant
    agreement    one word has the same stem and another grammatical ending ("stavak", "stavci")
    word         other words
    insert       the editor put words in
    delete       the editor took words out

The consolidated text is a source too, but it is not in the result for the new words: each new text
of an editorial record is in it.

Usage: python3 -I attribute.py PAGES_DIR REPORT_FILE
PAGES_DIR holds the text of the official page of each act. The name of a file is the name of the
source of the dataset without its kind and with ".page.txt" in the place of ".md".
"""
from __future__ import annotations

import difflib
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import actmodel
import engine
import records
import replay
import sources

CONSOLIDATED = "137/2004"
KINDS = ("form", "case", "ending", "typo", "style", "reference", "agreement", "word", "insert", "delete")
STYLES = {("sa", "s")}
SIGNS = ".,;:"
TOKEN = re.compile(r"\s+|\S+")
ENDINGS = {"og", "oga", "om", "ome", "em", "im", "ima", "e", "a", "i", "u", "ov"}


def tag(name: str) -> str:
    """"38/1995" for "nn-38-1995-act-758.base"."""
    _, issue, year = name.split("-")[:3]
    return f"{issue}/{year}"


def words(text: str) -> str:
    """Lower case, without the soft hyphens. Each sign that is not a letter or a digit is one space."""
    return " ".join("".join(char if char.isalnum() else " " for char in text.replace("\xad", "").lower()).split())


def folded(text: str, keep: str = "") -> str:
    """Lower case, without the soft hyphens. Spaces stay. Each sign that is not a letter, a digit or in
    KEEP goes away."""
    return " ".join("".join(char if char.isalnum() or char.isspace() or char in keep else "" for char in text.replace("\xad", "").lower()).split())


def has(corpus: str, phrase: str) -> bool:
    return bool(phrase) and f" {phrase} " in f" {corpus} "


def core(old: list[str], new: list[str]) -> tuple[list[str], list[str]]:
    """The two lists without the words at the ends that are the same."""
    head = 0
    while head < min(len(old), len(new)) and old[head] == new[head]:
        head += 1
    tail = 0
    while tail < min(len(old), len(new)) - head and old[-1 - tail] == new[-1 - tail]:
        tail += 1
    return old[head:len(old) - tail], new[head:len(new) - tail]


def kind(old: list[str], new: list[str]) -> str:
    """The kind of the change from the words OLD to the words NEW."""
    a, b = words(" ".join(old)).split(), words(" ".join(new)).split()
    if not a and not b:
        return "form"
    if not a:
        return "insert"
    if not b:
        return "delete"
    oa, ob = core(a, b)
    if not oa and not ob:
        return "form"
    if not oa:
        return "insert"
    if not ob:
        return "delete"
    if len(oa) == len(ob):
        if [word.lower() for word in oa] == [word.lower() for word in ob] and oa != ob:
            return "case"
        if all(re.fullmatch(r"\d+(?:\.[a-z])?\.?", word) for word in oa + ob):
            return "reference"
    if len(oa) == len(ob) == 1:
        x, y = oa[0], ob[0]
        if (x, y) in STYLES:
            return "style"
        tails = (x[-3:], y[-3:]) if len(x) > 3 and len(y) > 3 else ("", "")
        stems = (x.rstrip("aeiou"), y.rstrip("aeiou"))
        if x[:-1] == y or y[:-1] == x or (tails[0] in ENDINGS and tails[1] in ENDINGS and x[:-2] == y[:-2]) \
                or (len(set(stems)) == 1 and {tails[0], tails[1]} <= ENDINGS):
            return "ending"
        if x[0] == y[0] and difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() >= 0.75:
            return "typo"
        if len(x) >= 5 and len(y) >= 5 and x[:-2] == y[:-2]:
            return "agreement"
    return "word"


def texts(act: actmodel.Act):
    """(key, text) of each text of an act. A key is the kind of the text and the identity of its unit."""
    for article in act.articles:
        yield ("title", id(article)), article.title
        for heading in article.heads:
            yield (heading.kind, id(article)), engine.heading_text(heading)
        for para in article.paras:
            yield ("para", id(para)), para.text
            for item in para.items:
                yield ("item", id(item)), item.text


@dataclass
class Change:
    key: tuple
    before: list[tuple[str, str, int]]
    after: list[str]
    codes: list[tuple[str, int, int, int, int]]

    def old(self) -> list[tuple[str, str, int]]:
        """The words that the record changed, with their origins and places."""
        return [word for code in self.codes if code[0] != "equal" for word in self.before[code[1]:code[2]]]

    def new(self) -> list[str]:
        """The words that are new."""
        return [word for code in self.codes if code[0] != "equal" for word in self.after[code[3]:code[4]]]

    def bounds(self) -> tuple[int, int, int, int]:
        """The first and the last changed word on each side. For a record that only puts words in, the
        place where they are."""
        changed = [code for code in self.codes if code[0] != "equal"]
        return changed[0][1], changed[-1][2], changed[0][3], changed[-1][4]


class Tracker:
    """Gives each word of the act the record that wrote it. The origin of a word is "base" or the name
    of a record file with the line of the record. The place of a word is its index at the time of that
    record. The log has, for each record, the texts it changed: the words before, the words after, and
    the first and the last changed word on each side."""

    def __init__(self) -> None:
        self.state: dict[tuple, tuple[str, list[tuple[str, str, int]]]] = {}
        self.log: dict[str, list[Change]] = {}
        self.made: dict[tuple, Change] = {}

    def watch(self, tag: str, record, eng: engine.Engine) -> None:
        origin = "base" if record is None else f"{tag}:{record.where.rsplit(':', 1)[-1]}"
        state, changes = {}, []
        for key, text in texts(eng.act):
            old = self.state.get(key)
            if old is not None and old[0] == text:
                state[key] = old
                continue
            words, was, codes = merge(old[1] if old else None, text, origin)
            state[key] = (text, words)
            changes.append(Change(key, was, [word for word, _, _ in words if not word.isspace()], codes))
        self.state = state
        for change in changes:
            self.made[(change.key, origin)] = change
        if record is not None:
            self.log[origin] = changes

    def tally(self) -> Counter:
        """The words of the act by origin."""
        out = Counter()
        for _, words in self.state.values():
            out.update(replay.BASE_ACT if origin == "base" else origin.split(":")[0] for word, origin, _ in words if origin)
        return out

    def before(self, change: Change, word: tuple[str, str, int]):
        """Yields (step, left, core, words) for each record that wrote WORD. WORDS are the words around
        the place of WORD as they were before that record: LEFT words of context, the CORE words that
        the record changed, and up to three words of context. STEP 1 is before the last record, STEP 2
        before the record before it, and so on to the base act."""
        current, step = change, 0
        while word[1] != "base":
            made = self.made.get((current.key, word[1]))
            code = next((c for c in made.codes if c[0] != "equal" and c[3] <= word[2] < c[4]), None) if made else None
            if code is None:
                return
            step, left = step + 1, min(3, code[1])
            yield step, left, code[2] - code[1], made.before[max(0, code[1] - 3):code[2] + 3]
            if code[1] == code[2]:
                return
            word, current = made.before[code[1]], made


def merge(old, text: str, origin: str) -> tuple[list[tuple[str, str, int]], list[tuple[str, str, int]], list[tuple]]:
    """The words of TEXT with their origins and places, the words of OLD without the spaces, and the
    codes of the difference (equal, replace, insert or delete; the first and the last word on each
    side). A word that was in OLD keeps its origin. A word that is only spaces has no origin."""
    parts = TOKEN.findall(text)
    new = [part for part in parts if not part.isspace()]
    if old is None:
        return [(part, origin, n) for n, part in enumerate(parts)], [], [("insert", 0, 0, 0, len(new))]
    was = [(word, name, place) for word, name, place in old if not word.isspace()]
    codes = difflib.SequenceMatcher(None, [word for word, _, _ in was], new, autojunk=False).get_opcodes()
    result = []
    for code, i1, i2, j1, j2 in codes:
        result += was[i1:i2] if code == "equal" else [(word, origin, place) for place, word in enumerate(new[j1:j2], j1)]
    fresh = iter(result)
    return [(part, None, None) if part.isspace() else next(fresh) for part in parts], was, codes


def where(corpora: dict[str, str], words: list[str], simple) -> list[str]:
    """The sources that have the words."""
    text = " ".join(simple(word) for word in words)
    return [name for name, corpus in corpora.items() if has(corpus, text)]


def plain(rows: list) -> list[str]:
    return [text for text, _, _ in rows]


def probes(tracker: Tracker, change: Change) -> list[tuple[str, list[str]]]:
    """The texts to look for, in the order of their strength. "L0 w3" is the old text as it is, with
    three words of context on each side; "H2 w1" is the text around an old word as it was before two
    records, with one word of context. The old words alone come last."""
    lo, hi = change.bounds()[:2]
    start = max(0, lo - 3)
    out = []
    if change.old():
        around = plain(change.before[start:hi + 3])
        out += [(f"L0 w{width}", around[max(0, lo - start - width):hi - start + width]) for width in (3, 2, 1, 0)]
    else:
        out.append(("L0 w1", plain(change.before[max(0, lo - 1):hi + 1])))
    for word in change.old():
        for step, left, core, rows in tracker.before(change, word):
            around = plain(rows)
            out += [(f"H{step} w{width}", around[max(0, left - width):left + core + width]) for width in (3, 2, 1)]
    seen, unique = set(), []
    for label, words in out:
        if words and " ".join(words) not in seen:
            seen.add(" ".join(words))
            unique.append((label, words))
    return unique


def evidence(tracker: Tracker, pages: dict, data: dict, change: Change, simple) -> tuple[str, list[str], list[str]]:
    """Where the old words are: (the strongest probe, the pages, the sources of the dataset)."""
    for label, words in probes(tracker, change):
        on_page, in_data = where(pages, words, simple), where(data, words, simple)
        if on_page or in_data:
            return label, on_page, in_data
    return "none", [], []


def unapplied(tracker: Tracker, change: Change) -> list[str]:
    """The records whose change the official text does not have. That is so when the new words are other
    words (not a form of the old words), and each new word is an old word or a word that stood there
    before a record changed the old words."""
    old, new = change.old(), change.new()
    if not old or not new or kind(plain(old), new) not in ("word", "reference"):
        return []
    kept = {folded(text, SIGNS) for text, _, _ in old}
    restored = {folded(text, SIGNS) for text in new} - kept
    before = {}
    for word in old:
        for _, left, core, rows in tracker.before(change, word):
            before[word[1]] = {folded(text, SIGNS) for text, _, _ in rows[left:left + core]}
            break
    earlier = set().union(*before.values()) if before else set()
    if not restored or restored - earlier:
        return []
    return sorted(record for record, texts in before.items() if texts - kept)


def describe(tracker: Tracker, record, change: Change, page: dict, dataset: dict) -> tuple[str, str, str, str, str]:
    """The class, the kind, the records that the official text does not apply, the printed texts with the
    new words, and the line of the report for a record "replace" of the editorial pass."""
    old, new = records.literal(record.args[0]), records.literal(record.args[2])
    a, b, c, d = change.bounds()
    form = words(old) == words(new)
    sign = form and not words(old)
    simple = (lambda word: word) if sign else (lambda word: folded(word, SIGNS)) if form else words
    part = "raw" if sign else "pointed" if form else "words"
    others = [source for source in page if source != CONSOLIDATED]
    on_pages = {source: page[source][part] for source in others}
    in_data = {source: dataset[source][part] for source in others}
    probe, old_page, old_data = evidence(tracker, on_pages, in_data, change, simple)
    new_page = []
    if change.new():
        for width in (3, 2, 1):
            new_page = where(on_pages, change.after[max(0, c - width):d + width], simple)
            if new_page:
                break
    old_core = change.old() or change.before[max(0, a - 1):a + 1]
    new_core = change.after[max(0, c - 1):d + 1] if not change.old() and change.new() else change.new()
    origins = sorted({origin for _, origin, _ in old_core if origin})
    if all(origin == "base" for origin in origins):
        cls = "base"
    elif all(origin.startswith(replay.EDITORIAL) for origin in origins):
        cls = "editorial"
    else:
        cls = "amended"
    if change.old() and probe.startswith("L0") and not where(on_pages, plain(change.before[a:b]), simple) and old_data:
        cls = "dataset"
    undone = unapplied(tracker, change)
    printed = [source for source in new_page if source not in old_page]
    detail = kind(plain(old_core), new_core)
    label = cls + (":unapplied" if undone else "") + ("+printed" if printed else "")
    line = (f"{label}:{detail} | {record.text().replace(chr(10), chr(92) + 'n')[:230]} | old words of {origins or ['?']}"
            f" | old: {probe}, pages {old_page[:4]}, data {old_data[:3]} | new on other pages w{len(new_page) and width} {new_page[:4]}")
    return label, detail, " ".join(undone), " ".join(printed), line


def main() -> int:
    pages, report = Path(sys.argv[1]), Path(sys.argv[2])
    dataset, page = {}, {}
    for path in sorted(replay.SOURCE.glob("*.md")):
        issue, year = tag(path.stem).split("/")
        record_file = replay.REPLAY / f"{issue}-{year}.replay"
        repairs = [repair for part in records.read_file(str(record_file)) for repair in part.repairs] if record_file.exists() else []
        printed = (pages / f"{path.stem.split('.')[0]}.page.txt").read_text(encoding="utf-8", errors="replace")
        text = sources.repair(actmodel.read(str(path)), repairs)
        dataset[tag(path.stem)] = {"words": words(text), "pointed": folded(text, SIGNS), "raw": " ".join(text.split())}
        page[tag(path.stem)] = {"words": words(printed), "pointed": folded(printed, SIGNS), "raw": " ".join(printed.split())}
    tracker = Tracker()
    replay.replay(replay.ORDER, watch=tracker.watch)
    lines, tally = [], Counter()
    for name in (replay.EDITORIAL, replay.EDITORIAL_TEXT):
        found, errors, _, _ = records.collect(str(replay.REPLAY / f"{name}.replay"), str(replay.SOURCE))
        for error in errors:
            lines.append(f"ERROR {error}")
        for record in found:
            if record.op != "replace":
                lines.append(f"structure | {record.text().replace(chr(10), chr(92) + 'n')[:230]}")
                tally["structure"] += 1
                continue
            tally["words"] += 1
            changes = tracker.log.get(f"{name}:{record.where.rsplit(':', 1)[-1]}", [])
            if len(changes) != 1:
                lines.append(f"ERROR {name}:{record.where}: the record changed {len(changes)} texts: {record.text()[:200]}")
                tally["error"] += 1
                continue
            label, detail, undone, printed, line = describe(tracker, record, changes[0], page, dataset)
            tally[label] += 1
            tally["kind:" + detail] += 1
            tally["unapplied"] += bool(undone)
            tally["printed"] += bool(printed)
            lines.append(line)
    provenance = tracker.tally()
    total = sum(provenance.values())
    classes = " | ".join(f"{name} {sum(count for label, count in tally.items() if label.split(':')[0].split('+')[0] == name)}"
                         for name in ("base", "amended", "editorial", "dataset")
                         if any(label.split(':')[0].split('+')[0] == name for label in tally))
    kinds = " | ".join(f"{name} {tally['kind:' + name]}" for name in KINDS)
    summary = [f"structure: {tally['structure']}", f"words: {tally['words']}", f"classes: {classes}", f"kinds: {kinds}",
               f"unapplied: {tally['unapplied']} | printed: {tally['printed']}" + (f" | ERROR: {tally['error']}" if tally["error"] else ""),
               f"provenance of the {total} words of the result: " + " | ".join(
                   f"{name} {provenance[name]} ({100 * provenance[name] / total:.1f}%)"
                   for name, _ in sorted(provenance.items(), key=lambda item: -item[1]))]
    report.write_text("\n".join(["\n".join(summary), "", *lines]) + "\n", encoding="utf-8")
    print("\n".join(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
