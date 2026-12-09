"""The amending texts and the corrigenda: own articles, instructions, and quoted new text.

An own article of an amendment is the text from "Članak N." to the next own article heading. It has two
kinds of parts: instructions, which are outside quotes, and quoted spans, which hold new text. The K-th
quoted span of an own article is "qK" in a record file. A corrigendum has no own articles. It is one unit
with the number 0. Its first block can hold a line break after "U članku".

The official texts have quotes that never close. A quote closes by force in three cases: when its text
ends with a period and a new quote starts; at the end of a block that ends with a period or a colon
when the next block starts with an instruction; in front of the next own article heading. Each forced
end is in the notes of the unit.

Usage: python3 sources.py FILE [OWN_ARTICLE]
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field

import actmodel
from actmodel import CLOSE, OPEN

OWN_HEAD = re.compile(r"^Članak\s+(\d+)\s*[.,]\s*$")
OWN_HEAD_GLUED = re.compile(r"^Članak\s+(\d+)\s*[.,]\s+(\S.*)$")
FIRST_CORRECTION = re.compile(r"^U\s+[čČ]lanku\s+\d")
INSTRUCTION_START = re.compile(
    r"^(U članku|U stavku|U točki|U novom|U dosadašnjem|Iza članka|Iza stavka|Iza točke|Iznad|Dosadašnj"
    r"|Stavak \d|Stavci \d|Točka \d|Točke \d|Podstav|Podnaslov|Naziv|Glav|Ovaj Zakon|Prije|Na dan|U zagradi)"
)


@dataclass
class Quote:
    raw: str
    depth: int
    start: int
    end: int

    @property
    def text(self) -> str:
        return " ".join(self.raw.split())

    def blocks(self) -> list[list[str]]:
        return [b for b in actmodel.all_blocks(self.raw) if b]


@dataclass
class Unit:
    number: int
    raw: str
    quotes: list[Quote] = field(default_factory=list)
    parts: list[tuple[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(self.raw.split())

    @property
    def skeleton(self) -> str:
        """The instructions, with "[qK]" in the place of each quoted span."""
        out = []
        for kind, content in self.parts:
            out.append(content if kind == "text" else f"[q{content}]")
        return " ".join("".join(out).split())

    def quote(self, key: str) -> Quote:
        if key == "q0":
            return Quote(self.raw, 0, 0, len(self.raw))
        match = re.fullmatch(r"q(\d+)", key)
        if not match or not 1 <= int(match.group(1)) <= len(self.quotes):
            raise KeyError(f"unit {self.number} has no {key}")
        return self.quotes[int(match.group(1)) - 1]

    def position_map(self) -> list[int]:
        """For each character of the raw text, its place in the text of one line (-1 for a fold)."""
        out, place, fold = [], 0, False
        for char in self.raw:
            if char.isspace():
                out.append(-1 if fold else place)
                place, fold = place + (0 if fold else 1), True
            else:
                out.append(place)
                place, fold = place + 1, False
        return out


def scan(raw: str, number: int, forced: list[int]) -> Unit:
    """The quotes of a unit. A forced position closes every quote that is open there."""
    unit, stack, segments, seg_start = Unit(number, raw), [], [], 0

    def close(end: int, forced_end: bool) -> None:
        start = stack.pop()
        unit.quotes.append(Quote(raw[start + 1:end], len(stack) + 1, start, end))
        if forced_end:
            context = " ".join(raw[max(0, start - 60):start + 40].split())
            unit.notes.append(f"unit {number}: a quote closes by force near «{context}»")

    for position, char in enumerate(raw):
        if char == OPEN:
            if position > seg_start:
                segments.append((len(stack), seg_start, position))
            if stack and raw[stack[-1] + 1:position].rstrip().endswith("."):
                close(position, True)
            stack.append(position)
            seg_start = position + 1
        elif char == CLOSE or position in forced:
            if position > seg_start:
                segments.append((len(stack), seg_start, position))
            if position in forced:
                while stack:
                    close(position, True)
            elif stack:
                close(position, False)
            else:
                unit.notes.append(f"unit {number}: a closing quote has no opening quote at {position}")
            seg_start = position + 1
    if seg_start < len(raw):
        segments.append((len(stack), seg_start, len(raw)))
    while stack:
        close(len(raw), True)
    unit.quotes.sort(key=lambda quote: quote.start)
    for depth, start, end in segments:
        if not raw[start:end].strip():
            continue
        if depth == 0:
            unit.parts.append(("text", raw[start:end]))
            continue
        owner = max((q for q in unit.quotes if q.start < start and q.end >= end), key=lambda q: q.start).start
        key = next(n + 1 for n, q in enumerate(unit.quotes) if q.start == owner)
        if unit.quotes[key - 1].depth == 1:
            if not (unit.parts and unit.parts[-1] == ("quote", str(key))):
                unit.parts.append(("quote", str(key)))
    return unit


def corrigendum(blocks: list[list[str]]) -> Unit:
    first = next(n for n, lines in enumerate(blocks) if FIRST_CORRECTION.match(" ".join(lines)))
    chosen = []
    for lines in blocks[first:]:
        if actmodel.END_OF_ACT.match(lines[0]):
            break
        chosen.append("\n".join(lines))
    return scan("".join(part + "\n\n" for part in chosen), 0, [])


def amendment(blocks: list[list[str]]) -> list[Unit]:
    """The own articles. A heading with the number of the next own article ends the unit, unless the
    same number comes again later: then the first heading is inside a quoted new article."""
    units, parts, expected, current = [], [], 1, None
    stack, forced = [], []
    heads = [(n, int(m.group(1))) for n, lines in enumerate(blocks) if (m := OWN_HEAD.match("\n".join(lines)))]
    for n, lines in enumerate(blocks):
        block = "\n".join(lines)
        head = OWN_HEAD.match(block) or (OWN_HEAD_GLUED.match(block) if not stack else None)
        if head and int(head.group(1)) == expected:
            later_same = any(number == expected for m, number in heads if m > n)
            if not stack or not later_same:
                if parts:
                    if stack:
                        forced.append(sum(len(part) + 2 for part in parts))
                    units.append(scan("".join(part + "\n\n" for part in parts), current, forced))
                current, expected, parts, stack, forced = int(head.group(1)), expected + 1, [], [], []
                continue
        if current is None:
            continue
        if actmodel.END_OF_ACT.match(lines[0]):
            break
        base = sum(len(part) + 2 for part in parts)
        parts.append(block)
        for offset, char in enumerate(block):
            if char == OPEN:
                stack.append(base + offset)
            elif char == CLOSE and stack:
                stack.pop()
        following = " ".join(blocks[n + 1]) if n + 1 < len(blocks) else ""
        if stack and block.rstrip()[-1:] in ".:" and INSTRUCTION_START.match(following):
            forced.append(base + len(block))
            stack = []
    if parts:
        units.append(scan("".join(part + "\n\n" for part in parts), current, forced))
    return units


def repair(text: str, repairs: list[tuple[str, str, str]]) -> str:
    """The text with its repairs. The old text of a repair must occur once."""
    for old, new, where in repairs:
        count = text.count(old)
        if count != 1:
            raise ValueError(f"{where}: the text of the repair occurs {count} times, not once: {old!r}")
        text = text.replace(old, new)
    return text


def document(blocks: list[list[str]]) -> Unit:
    """A text as one unit, with the number 0: the preamble and the articles, to the end of the act.
    The page of the dataset has furniture before and after the text."""
    start = next(n for n, lines in enumerate(blocks) if not re.match(r"^(!?\[|#+\s)", lines[0]))
    last = next((n for n in range(start, len(blocks)) if actmodel.WEB_PAGE.match(blocks[n][0])), len(blocks))
    return scan("".join("\n\n".join(blocks[n]) + "\n\n" for n in range(start, last)), 0, [])


def load(path: str, kind: str, repairs: list[tuple[str, str, str]] = ()) -> list[Unit]:
    """The units of a file. Kind is "amendment", "corrigendum" or "text". A repair is (old, new, where).
    A record file that reads a text as its source quotes that text: the editor of a consolidated
    text is the source of the changes that the file holds."""
    text = repair(actmodel.read(path), repairs)
    blocks = [b for b in actmodel.all_blocks(text) if b]
    if kind == "corrigendum":
        return [corrigendum(blocks)]
    return [document(blocks)] if kind == "text" else amendment(blocks)


def main() -> int:
    kind = "corrigendum" if "corrigendum" in sys.argv[1] else "amendment"
    units = load(sys.argv[1], kind)
    wanted = int(sys.argv[2]) if len(sys.argv) > 2 else None
    print(f"units: {len(units)} | quotes: {sum(len(u.quotes) for u in units)} | notes: {sum(len(u.notes) for u in units)}")
    for unit in units:
        if wanted is not None and unit.number != wanted:
            continue
        print(f"== unit {unit.number} | quotes {len(unit.quotes)}")
        for note in unit.notes:
            print(f"   NOTE {note}")
        for kind, content in unit.parts:
            print(f"   {kind:5} {content.strip()[:500]}")
        for n, quote in enumerate(unit.quotes, 1):
            print(f"   q{n} (depth {quote.depth}): {quote.text[:300]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
