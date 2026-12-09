"""Record files: the changes of an act as code, with the source of each record.

A record file has one or more parts. A part has a header and one block for each own article of the
amending text. A corrigendum has one block, with the number 0.

    source nn-17-2001-act-309.amendment.md amendment
    title Zakon o izmjenama i dopunama Zakona o radu, NN 17/2001
    ! "takav rad.”" -> "takav rad."
    @2
    | U članku 3. stavku 1. iza otvorene zagrade dodaju se riječi: [q1].
    3.1 after "(" : +q1
    | Iza stavka 1. dodaje se novi stavak 2. koji glasi: [q2].
    3 insert_para_after 1 = q2
    skip REASON      the instruction in the lines of "|" above changes nothing in the text
    manual REASON    the lines of "|" of this block are not complete, or a person wrote the records
    nothing REASON   the own article changes no article of the act, so the block needs no line "|"
    note TEXT        a remark for the reader; the program does not read it

A line that starts with "|" holds an instruction of the dataset as it is, with "[qK]" in the place of
the K-th quoted span of the own article. "q0" is the whole text of the own article; a block can use
it only with a line "manual".

A record can use a quoted span only when its "[qK]" is in a line of "|" above the record. A literal of
a record must be in a line of "|" above it or in a quoted span of that line. A sign that a record puts
in or takes out must be named in a line of "|" above it ("toč" for a period, "zarez" for a comma or a
semicolon). Each word of an
instruction outside quotes must be in a line of "|" that a record or a line "skip" covers, or the
block must have a line "manual" or "nothing". So no instruction is lost. A block with a line "manual"
can use a literal that no instruction has: a person wrote it.

A repair (!) changes the dataset text of the part before the program reads it. The old text must
occur exactly once.

A literal can name its source in another record file: "tri"@2003-114:18:q1 is quote 1 of own article
18 of the record file 2003-114.replay, which is in the same directory. A corrigendum of an amendment
needs this, because it edits instructions of that amendment. The two signs "\n" in a literal are a
line break.

A part can read a text as its source (kind "text"). The file of the editorial pass does this: the
consolidated text is the source of the changes that the editor made. Such a part has one block, and
no instruction needs a record. Each new text of a record must be in a line of "|" above it.

Usage: python3 records.py FILE.replay SOURCE_DIR
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from dataclasses import dataclass, field

import actmodel
import sources

ORIGIN = re.compile(r"^@([\w.-]+):(\d+):q(\d+)$")
TOKEN = re.compile(r'''([-+](?=["']))?(?:"([^"]*)"|'([^']*)'|(\S+))''')
QUOTE_KEY = re.compile(r"^q\d+$")
FLAGS = ("skip", "manual", "nothing")
SIGNS = {".": "toč", ",": "zarez", ";": "zarez", ":": "dvotoč", "!": "usklič", "?": "upit"}


@dataclass
class Record:
    unit: int
    address: str
    op: str
    args: list[str]
    old: bool = False
    lines: list[str] = field(default_factory=list)
    where: str = ""
    origin: dict[int, str] = field(default_factory=dict)
    key: tuple[int, int] = (0, 0)
    editorial: bool = False

    def text(self) -> str:
        return f"{self.address} {self.op}{' old' if self.old else ''} {' '.join(self.args)}".rstrip()


@dataclass
class Line:
    kind: str
    text: str
    where: str


@dataclass
class Block:
    lines: list[Line] = field(default_factory=list)

    @property
    def flags(self) -> dict[str, str]:
        return {line.kind: line.text for line in self.lines if line.kind in FLAGS}


@dataclass
class Part:
    source: str = ""
    kind: str = "amendment"
    title: str = ""
    repairs: list[tuple[str, str, str]] = field(default_factory=list)
    blocks: dict[int, Block] = field(default_factory=dict)


def tokenize(text: str, where: str) -> list[str]:
    """A literal in straight quotes becomes a literal in guillemets. A sign stays in front of it.
    The two signs "\\n" in a literal are a line break."""
    out = []
    for match in TOKEN.finditer(text):
        content = match.group(2) if match.group(2) is not None else match.group(3)
        if content is not None:
            out.append(f"{match.group(1) or ''}{actmodel.OPEN}{content.replace(chr(92) + 'n', chr(10))}{actmodel.CLOSE}")
        else:
            out.append(match.group(4))
    return out


def new_literals(record: Record) -> list[str]:
    """The literals of a record that are new text. The old text of a change is not among them."""
    args = record.args
    if record.op in ("replace", "approx"):
        args = args[2:]
    elif record.op in ("after", "before", "end"):
        args = args[1:]
    elif record.op in ("delete", "inflect"):
        args = []
    return [arg.lstrip("+-") for arg in args if not arg.startswith("-") and arg.lstrip("+-")[:1] == actmodel.OPEN]


def with_quotes(text: str) -> str:
    """A pattern in which each quoted span is the marker of a line of "|"."""
    out, depth = [], 0
    for char in text:
        if char == actmodel.OPEN and depth == 0:
            depth = 1
            out.append(r"\[q\d+\]")
        elif char == actmodel.OPEN:
            depth += 1
        elif char == actmodel.CLOSE:
            depth -= 1
        elif depth == 0:
            out.append(re.escape(char))
    return "".join(out)


def literal(arg: str) -> str:
    """The text of a literal argument, without its sign and its guillemets."""
    sign = arg[0] if arg[:1] in "+-" else ""
    body = arg[len(sign) + 1:]
    if arg[len(sign):len(sign) + 1] == actmodel.OPEN and body[-1:] == actmodel.CLOSE:
        return body[:-1]
    raise ValueError(f"not a literal: {arg}")


def read_file(path: str) -> list[Part]:
    parts, part, current = [], Part(), None
    for number, raw in enumerate(open(path, encoding="utf-8").read().split("\n"), 1):
        line, where = raw.strip(), f"{path.rsplit('/', 1)[-1]}:{number}"
        if not line or line.startswith("#"):
            continue
        if line.startswith("source "):
            if part.blocks:
                parts.append(part)
                part = Part()
            part.source, part.kind = line.split()[1], line.split()[2]
        elif line.startswith("title "):
            part.title = line[6:].strip()
        elif line.startswith("! "):
            tokens = tokenize(line[2:], where)
            if len(tokens) != 3 or tokens[1] != "->":
                raise ValueError(f"{where}: a repair is ! " + '"old" -> "new"')
            part.repairs.append((literal(tokens[0]), literal(tokens[2]), where))
        elif line.startswith("@"):
            current = Block()
            part.blocks[int(line[1:])] = current
        elif current is None:
            raise ValueError(f"{where}: a line comes before the first @ block")
        elif line == "|" or line.startswith("| "):
            current.lines.append(Line("source", line[2:].strip() if line != "|" else "", where))
        else:
            for kind in FLAGS + ("note",):
                if line.startswith(kind + " "):
                    current.lines.append(Line(kind, line[len(kind) + 1:].strip(), where))
                    break
            else:
                if len(line.split()) < 2:
                    raise ValueError(f"{where}: a record is ADDRESS OP [ARGS]")
                current.lines.append(Line("record", line, where))
    parts.append(part)
    return parts


def parse_record(line: Line, unit: int) -> Record:
    tokens, origin = [], {}
    for token in tokenize(line.text, line.where):
        if ORIGIN.match(token) and tokens and tokens[-1][0] in "+-" + actmodel.OPEN:
            origin[len(tokens) - 1] = token
        else:
            tokens.append(token)
    old = len(tokens) > 2 and tokens[2] == "old"
    skip = 3 if old else 2
    return Record(unit, tokens[0], tokens[1], tokens[3:] if old else tokens[2:], old, [], line.where,
                  origin={n - skip: token for n, token in origin.items()})


def foreign(path: str, source_dir: str, tag: str, own: int, key: str, cache: dict) -> str:
    """The text of a quoted span of another record file, which is in the same directory as PATH."""
    if tag not in cache:
        units: dict[int, list[sources.Unit]] = {}
        for part in read_file(f"{path.rsplit('/', 1)[0]}/{tag}.replay"):
            if part.kind != "base":
                for unit in sources.load(f"{source_dir}/{part.source}", part.kind, part.repairs):
                    units.setdefault(unit.number, []).append(unit)
        cache[tag] = units
    found = cache[tag].get(own, [])
    if len(found) != 1:
        raise ValueError(f"the record file has own article {own} {len(found)} times")
    return actmodel.clean(found[0].quote(key).text)


def skeleton(unit: sources.Unit) -> tuple[str, list[int], list[sources.Quote | None], list[tuple[int, int]]]:
    """The instructions of a unit as one line. The lists give, for each character, its place in the
    raw text, the quoted span that starts there, and the spans of the text parts."""
    text, places, quotes, parts = [], [], [], []
    cursor = 0
    for kind, content in unit.parts:
        if kind == "text":
            start = unit.raw.index(content, cursor)
            cursor, fold = start + len(content), False
            parts.append((start, cursor))
            for offset, char in enumerate(content):
                if char.isspace():
                    if not fold:
                        text.append(" ")
                        places.append(start + offset)
                        quotes.append(None)
                    fold = True
                    continue
                fold = False
                piece = actmodel.normalize(char)
                if piece:
                    text.append(piece)
                    places.append(start + offset)
                    quotes.append(None)
        else:
            quote = unit.quote("q" + content)
            cursor = quote.start + 1
            marker = f"[q{content}]"
            text.append(marker)
            places.extend([quote.start] * len(marker))
            quotes.extend([None, quote] + [None] * (len(marker) - 2))
    return "".join(text), places, quotes, parts


def uncovered(unit: sources.Unit, covered: list[bool], parts: list[tuple[int, int]]) -> list[str]:
    """The parts of the instructions that no line covers. Only a part with a letter or a digit counts."""
    out = []
    for start, end in parts:
        run = []
        for position in range(start, end):
            if unit.raw[position].isspace():
                if run and not run[-1].isspace():
                    run.append(" ")
                continue
            if covered[position]:
                if run:
                    out.append("".join(run))
                    run = []
                continue
            run.append(unit.raw[position])
        if run:
            out.append("".join(run))
    return [actmodel.clean(run) for run in out if re.search(r"\w", actmodel.clean(run))]


def process_block(path: str, source_dir: str, part: int, number: int, block: Block, unit: sources.Unit, errors: list[str],
                 out: list[Record], stats: Counter, cache: dict, editorial: bool = False) -> None:
    stats["blocks"] += 1
    skel, places, quotes, parts = skeleton(unit)
    covered = [False] * len(unit.raw)
    pending, taken = [], False

    def cover() -> None:
        for text, start, _ in pending:
            if start < 0:
                continue
            for offset in range(len(text)):
                covered[places[start + offset]] = True
                quote = quotes[start + offset]
                if quote:
                    for position in range(quote.start, quote.end + 1):
                        covered[position] = True

    for line in block.lines:
        if line.kind == "source":
            text = actmodel.clean(line.text)
            count = skel.count(text) if text else 0
            if count != 1:
                errors.append(f"{line.where}: the line is in own article {number} {count} times: {text[:70]!r}")
            if taken:
                pending, taken = [], False
            pending.append((text, skel.find(text), line.where))
        elif line.kind == "skip":
            cover()
            stats["skip"] += len(pending)
        elif line.kind != "record":
            stats[line.kind] += 1
        else:
            record = parse_record(line, number)
            record.key, record.editorial = (part, number), editorial
            record.lines = [entry[0] for entry in pending]
            joined = " ".join(record.lines)
            flags = block.flags
            for arg in record.args:
                if QUOTE_KEY.match(arg) and arg != "q0" and f"[{arg}]" not in joined:
                    errors.append(f"{line.where}: {arg} is not in a line above the record")
                if arg == "q0" and not ("manual" in flags or "nothing" in flags):
                    errors.append(f"{line.where}: q0 needs a line manual or nothing in the block")
            if editorial:
                for arg in new_literals(record):
                    if actmodel.one_space(literal(arg)) not in actmodel.one_space(joined) and \
                            not re.search(with_quotes(actmodel.one_space(literal(arg))), actmodel.one_space(joined)):
                        errors.append(f"{line.where}: {arg} is not in a line above the record")
            if record.op in ("renumber", "relabel") and not editorial:
                known = set(re.findall(r"\d+", joined))
                for low, high in re.findall(r"(\d+)\. do (\d+)\.", joined):
                    known.update(str(n) for n in range(int(low), int(high) + 1))
                for arg in record.args:
                    for number_ in arg.split(","):
                        if number_.isdigit() and number_ not in known:
                            errors.append(f"{line.where}: the number {number_} is not in a line above the record")
            if not editorial and record.op in ("replace", "approx", "delete", "inflect", "after", "before") and "manual" not in flags:
                quoted = " ".join(actmodel.clean(unit.quote(key).raw) for text in record.lines for key in re.findall(r"\[(q\d+)\]", text))
                for n, arg in enumerate(record.args):
                    if arg[0] != actmodel.OPEN or not re.search(r"\w", literal(arg)):
                        continue
                    if literal(arg) in joined or literal(arg) in quoted:
                        continue
                    token = record.origin.get(n)
                    if token is None:
                        errors.append(f"{line.where}: {arg} is not in a line above the record or in its quotes")
                        continue
                    tag, own, key = ORIGIN.match(token).groups()
                    try:
                        text = foreign(path, source_dir, tag, int(own), f"q{key}", cache)
                    except (OSError, ValueError, KeyError) as error:
                        errors.append(f"{line.where}: {token} names no quoted span: {error}")
                        continue
                    if literal(arg) != text:
                        errors.append(f"{line.where}: {arg} is not {token}: that quote is {text!r}")
            if not editorial and "manual" not in flags:
                for arg in record.args:
                    if arg[:1] in "+-" and arg[1:2] == actmodel.OPEN and literal(arg) in SIGNS \
                            and not re.search(SIGNS[literal(arg)], joined.lower()):
                        errors.append(f"{line.where}: no line above names the sign {arg}")
            cover()
            taken = True
            out.append(record)
            stats["records"] += 1
    left = uncovered(unit, covered, parts)
    flags = block.flags
    if left and not flags and not editorial:
        shown = " | ".join(run[:70] for run in left[:3])
        errors.append(f"{path}: own article {number}: {len(left)} parts of the instructions have no record: {shown}")
    if not block.lines:
        errors.append(f"{path}: own article {number}: the block has no line")
    stats["uncovered"] += 0 if editorial else len(left)
    stats["manual_blocks"] += "manual" in flags
    stats["nothing_blocks"] += "nothing" in flags


def collect(path: str, source_dir: str) -> tuple[list[Record], list[str], Counter, dict[tuple[int, int], sources.Unit]]:
    """The records of a file, the errors of provenance, the counts, and the units of the sources.
    The key of a unit is (the number of its part in the file, its own article)."""
    errors, out, stats, units, cache = [], [], Counter(), {}, {}
    for index, part in enumerate(read_file(path)):
        if part.kind == "base":
            continue
        found = sources.load(f"{source_dir}/{part.source}", part.kind, part.repairs)
        units.update({(index, unit.number): unit for unit in found})
        by_number = {unit.number: unit for unit in found}
        for number in sorted(set(part.blocks) | set(by_number)):
            block = part.blocks.get(number)
            if block is None:
                errors.append(f"{path}: the file has no block for own article {number}")
            elif number not in by_number:
                errors.append(f"{path}: the source {part.source} has no own article {number}")
            else:
                process_block(path, source_dir, index, number, block, by_number[number], errors, out, stats, cache,
                              editorial=part.kind == "text")
    return out, errors, stats, units


def main() -> int:
    records, errors, stats, _ = collect(sys.argv[1], sys.argv[2])
    for error in errors:
        print("ERROR", error)
    print(dict(stats))
    for record in records:
        print(f"{record.where}: {record.text()}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
