"""The structure of an act: chapters, headings in a chapter, articles, paragraphs, and items.

The dataset holds an act as blocks. One or more empty lines separate the blocks. A soft hyphen in the
dataset marks a syllable boundary, so the parser deletes it before it joins the lines of a block.

All texts get one typography when they load: "«" opens a quote and "»" closes it, a dash is "-", and
there is no emphasis. So an anchor from an amendment can match the text of the act. The change is
not the same when it comes a second time: a text that is in the common typography must not pass
through it again.

A chapter heading has a Roman number that follows the order of the chapters. A heading inside a
chapter has an Arabic number, or a Roman number out of that order. The Act of 1995 marks the heading
above an article with "####". The consolidated text of 2004 and the quoted new text of an amendment
have no marker: the plain block in front of an article heading is the heading above the article.

A paragraph starts with "(N)". An item starts with "N." or "N.a." on its own line, or with a dash; the
item keeps its dash, because the texts write a hyphen or an en dash. A new item comes
after a complete item, and its number follows the number before it. A line that starts with a number
in another way continues the text before it.

Usage: python3 actmodel.py FILE [ARTICLE]
"""
from __future__ import annotations

import copy
import re
import sys
from dataclasses import dataclass, field

DASH = "\u2013"
ARTICLE_HEAD = re.compile(r"^Članak\s+(\d+(?:\.[a-z])?)\s*\**[.,]?\**\s*$")
PARA_HEAD = re.compile(r"^\(\s*(\d+[a-z]?)\s*\)\s*(.*)$")
ROMAN_HEAD = re.compile(r"^([IVXLC]+)\.\s*(.*)$")
ARABIC_HEAD = re.compile(r"^(\d{1,2})\.\s+(\S.*)$")
ITEM_LINE = re.compile(r"^(\d{1,3})\.(?:([a-z])(?=\s))?\s*(\S.*)$")
ITEM_LABEL_ONLY = re.compile(r"^(\d{1,3})\.([a-z])?$")
DASH_LINE = re.compile(r"^[-" + DASH + r"]\s+(\S.*)$")
DASH_ONLY = re.compile(r"^[-" + DASH + r"]$")
TITLE_MARKER = "#### "
END_OF_ACT = re.compile(
    r"^(Klasa|if !support|Zakon, NN|Zakon o izmjenama[^|]*, NN|Ispravak[^|]*, NN"
    r"|Pročišćeni tekst, NN|Odluka, NN|Ostalo, NN|Tajnik)"
)
WEB_PAGE = re.compile(r"^(if !support|Više$|\| |Opći uvjeti korištenja|©|, izrada|## Zaštita|\S+, NN \d)")


def act_blocks(text: str, start: str) -> tuple[list[list[str]], list[str]]:
    """The blocks of the act, and the blocks after its end. The page of the dataset has furniture
    after the act. It is not a part of the blocks after the end."""
    lines = text.split("\n")
    first = next((n for n, line in enumerate(lines) if re.match(start, line)), None)
    if first is None:
        raise ValueError(f"the start of the act ({start!r}) is not in the file")
    last = next((n for n in range(first + 1, len(lines)) if END_OF_ACT.match(lines[n].strip())), len(lines))
    body = [b for b in all_blocks("\n".join(lines[first + 1:last])) if b]
    after = []
    for lines in all_blocks("\n".join(lines[last:])):
        block = " ".join(lines).replace(" if !supportLineBreakNewLine endif", "")
        if WEB_PAGE.match(block):
            break
        after.append(block)
    return body, after


def preamble(text: str, start: str) -> list[str]:
    """The blocks before the heading that starts the act, from the first block that is not furniture."""
    lines = text.split("\n")
    first = next(n for n, line in enumerate(lines) if re.match(start, line))
    blocks = [b for b in all_blocks("\n".join(lines[:first])) if b]
    begin = next((n for n, lines in enumerate(blocks) if not re.match(r"^(!?\[|#+\s|\d+$)", lines[0])), len(blocks))
    return [" ".join(b) for b in blocks[begin:]]


CROSS_REFERENCE = re.compile(
    r"^(ovoga|ovog|ovom|ovim|ovu|ove|stavak|stavka|stavci|točka|točke|točkom|članak|članka|članku|članom|i |ili "
    r"|glava|glave|Glave|Zakona|Odluke|Uredbe|Pravilnika|[.,;:!)])"
)
ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
OPEN, CLOSE = "\u00ab", "\u00bb"
LETTER_LABEL = re.compile(r"^(\d+)(?:\.([a-z]))?$")


@dataclass
class Item:
    label: str
    text: str
    dash: str = "-"

    @property
    def shown(self) -> str:
        if self.label == "-":
            return self.dash
        return self.label if "." in self.label else f"{self.label}."


@dataclass
class Para:
    num: str | None
    text: str
    items: list[Item] = field(default_factory=list)
    fresh: bool = False
    renumbered: bool = False


@dataclass
class Heading:
    kind: str
    label: str
    text: str


@dataclass
class Article:
    label: str
    title: str = ""
    paras: list[Para] = field(default_factory=list)
    heads: list[Heading] = field(default_factory=list)
    fresh: bool = False
    touched: list[str] = field(default_factory=list)


@dataclass
class Act:
    articles: list[Article] = field(default_factory=list)
    before: list[str] = field(default_factory=list)
    after: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    map: dict[str, str] = field(default_factory=dict)

    def article(self, label: str) -> Article | None:
        return next((a for a in self.articles if a.label == label), None)

    def index(self, label: str) -> int:
        return next((n for n, a in enumerate(self.articles) if a.label == label), -1)


def roman_value(roman: str) -> int:
    total, previous = 0, 0
    for char in reversed(roman):
        value = ROMAN_VALUES[char]
        total += -value if value < previous else value
        previous = max(previous, value)
    return total


STRAIGHT_OPEN, STRAIGHT_CLOSE = "\x01", "\x02"
QUOTE_MAP = {187: OPEN, 8220: OPEN, 8222: OPEN, 34: OPEN}
QUOTE_MAP.update({8221: CLOSE, 171: CLOSE})
QUOTE_MAP.update({8211: DASH, 8212: DASH, 8722: DASH})
QUOTE_MAP[173] = None
QUOTE_MAP[ord(STRAIGHT_OPEN)] = OPEN
QUOTE_MAP[ord(STRAIGHT_CLOSE)] = CLOSE


def normalize(text: str) -> str:
    """One typography: no soft hyphen and no emphasis; "«" opens a quote, "»" closes it, a dash is "-"."""
    return text.replace("*", "").translate(QUOTE_MAP)


def straight_quotes(text: str) -> str:
    """Each straight quote opens or closes a quote, in turn. The result has two private marks."""
    out, opening = [], True
    for char in text:
        if char == "\u0022":
            out.append(STRAIGHT_OPEN if opening else STRAIGHT_CLOSE)
            opening = not opening
        else:
            out.append(char)
    return "".join(out)


def clean(text: str) -> str:
    """One line, in the common typography, with one space between words."""
    return " ".join(normalize(text).split())


def one_space(text: str) -> str:
    return " ".join(text.split())


def loose(text: str) -> str:
    """A form for a comparison that does not count the direction of a quote mark."""
    return " ".join(text.replace(OPEN, '"').replace(CLOSE, '"').split())


def all_blocks(text: str, typography: bool = True) -> list[list[str]]:
    """All the blocks of a text, each as a list of lines. Straight quotes open and close in turn in a block.
    A text in the common typography (the result of the replay) needs TYPOGRAPHY False, because the
    change of the quote marks is not the same when it comes a second time."""
    if not typography:
        return [[one_space(line) for line in block.split("\n") if line.strip()]
                for block in re.split(r"\n\s*\n", text) if block.strip()]
    return [[clean(line) for line in straight_quotes(block).split("\n") if line.strip()]
            for block in re.split(r"\n\s*\n", text) if block.strip()]


def split_at_headings(blocks: list[list[str]]) -> list[list[str]]:
    """A line that is an article heading starts a new block."""
    out = []
    for lines in blocks:
        current = []
        for line in lines:
            if ARTICLE_HEAD.match(line):
                if current:
                    out.append(current)
                out.append([line])
                current = []
            else:
                current.append(line)
        if current:
            out.append(current)
    return out


def article_label(block: str) -> str | None:
    match = ARTICLE_HEAD.match(block)
    return match.group(1) if match else None


def complete(text: str) -> bool:
    """True when a text ends where a paragraph or an item can end."""
    text = text.rstrip()
    if not text:
        return False
    if text[-1] in ".,;:!?\u2026" + CLOSE:
        return True
    return text[-1] == ")" and text.count("(") == text.count(")")


def _item_of(line: str) -> tuple[str, str] | None:
    """The label and the text when the line starts an item, or None."""
    match = ITEM_LINE.match(line)
    if match:
        number, letter, text = match.group(1), match.group(2), match.group(3)
    else:
        match = ITEM_LABEL_ONLY.match(line)
        if not match:
            return None
        number, letter, text = match.group(1), match.group(2), ""
    return (f"{number}.{letter}" if letter else number), text


def _dash_of(line: str) -> tuple[str, str] | None:
    """The dash and the text when the line starts an item with a dash, or None."""
    match = DASH_LINE.match(line)
    if match:
        return line[0], match.group(1)
    return (line[0], "") if DASH_ONLY.match(line) else None


def _follows(label: str, items: list[Item]) -> bool:
    """True when an item with this label can come after the items before it."""
    before = [item.label for item in items if item.label != "-"]
    if not before:
        return True
    new, old = LETTER_LABEL.match(label), LETTER_LABEL.match(before[-1])
    if int(new.group(1)) != int(old.group(1)):
        return int(new.group(1)) > int(old.group(1))
    return new.group(2) is not None and (old.group(2) is None or new.group(2) > old.group(2))


class Body:
    """Reads the lines of the body of one article, in order."""

    def __init__(self, article: Article, notes: list[str], plain_items: bool = False):
        self.article, self.notes, self.plain_items = article, notes, plain_items

    def last(self, para: Para) -> str:
        return para.items[-1].text if para.items else para.text

    @staticmethod
    def _after_colon(para: Para) -> bool:
        """A paragraph that ends with a colon continues in the next block, when no item came."""
        return not para.items and para.text.rstrip().endswith(":")

    def line(self, text: str, new_block: bool) -> None:
        paras = self.article.paras
        para = paras[-1] if paras else None
        match = PARA_HEAD.match(text)
        if match and not self.plain_items:
            paras.append(Para(match.group(1), match.group(2).strip(), []))
            return
        item = _item_of(text)
        dash = _dash_of(text) if item is None else None
        if para is not None and (para.items or para.text.rstrip().endswith(":")):
            if item is not None and not CROSS_REFERENCE.match(item[1]):
                if _follows(item[0], para.items):
                    para.items.append(Item(item[0], item[1]))
                    return
                self.notes.append(f"article {self.article.label}: item {item[0]} after item {para.items[-1].label}")
            elif dash is not None:
                para.items.append(Item("-", dash[1], dash[0]))
                return
        if para is None:
            paras.append(Para(None, text, []))
        elif new_block and complete(self.last(para)) and not self._after_colon(para):
            paras.append(Para(None, text, []))
        elif para.items:
            para.items[-1].text = one_space(f"{para.items[-1].text} {text}")
        else:
            para.text = one_space(f"{para.text} {text}")


def _heading(lines: list[str], expected_chapter: int) -> Heading | None:
    match = ROMAN_HEAD.match(lines[0])
    if not match:
        return None
    value = roman_value(match.group(1))
    rest = " ".join([match.group(2)] + lines[1:]).strip()
    if value == expected_chapter + 1 or (value > expected_chapter and rest.isupper()):
        return Heading("chapter", match.group(1), rest)
    if rest and rest[:1].isupper():
        return Heading("section", match.group(1), rest)
    return None


def _next_is_article(blocks: list[list[str]], n: int) -> bool:
    return n + 1 < len(blocks) and article_label(" ".join(blocks[n + 1])) is not None


def _is_title(block: str, blocks: list[list[str]], n: int, marked: bool) -> bool:
    """The block in front of an article heading is the heading above the article."""
    if marked:
        return block.startswith(TITLE_MARKER)
    if len(block) > 170 or block[-1:] in ".,;:!?" or not block[:1].isupper():
        return False
    if PARA_HEAD.match(block) or _item_of(block) or _dash_of(block):
        return False
    return _next_is_article(blocks, n)


def _is_section(block: str, blocks: list[list[str]], n: int, last: str | None, marked: bool) -> bool:
    match = ARABIC_HEAD.match(block)
    if not match or len(block) > 150 or not match.group(2)[:1].isupper():
        return False
    if block[-1] in ".,;:!?)" or last is not None and not complete(last):
        return False
    after = " ".join(blocks[n + 1]) if n + 1 < len(blocks) else ""
    if article_label(after):
        return True
    after2 = " ".join(blocks[n + 2]) if n + 2 < len(blocks) else ""
    return _is_title(after, blocks, n + 1, marked) and article_label(after2) is not None


def build_act(blocks: list[list[str]], marked_titles: bool, notes: list[str]) -> Act:
    """The act from its blocks. With marked titles, "####" marks the heading above an article."""
    blocks = split_at_headings(blocks)
    act, title, heads, chapter, body = Act(notes=notes), "", [], 0, None
    for n, lines in enumerate(blocks):
        block = " ".join(lines)
        label = article_label(block)
        if label:
            act.articles.append(Article(label, title, heads=list(heads)))
            title, heads, body = "", [], None
            continue
        heading = _heading(lines, chapter)
        if heading:
            if heading.kind == "chapter":
                chapter = roman_value(heading.label)
            heads.append(heading)
            continue
        last = body.last(act.articles[-1].paras[-1]) if body else None
        if _is_section(block, blocks, n, last, marked_titles):
            match = ARABIC_HEAD.match(block)
            heads.append(Heading("section", match.group(1), match.group(2)))
            continue
        if _is_title(block, blocks, n, marked_titles):
            title = block[len(TITLE_MARKER):].strip() if marked_titles else block
            continue
        if not act.articles:
            act.before.append(block)
            continue
        if body is None:
            body = Body(act.articles[-1], notes)
        for index, line in enumerate(lines):
            body.line(line, new_block=index == 0)
    return act


def read(path: str) -> str:
    return open(path, encoding="utf-8").read()


def parse_act_base(text: str) -> Act:
    """The Act of 1995."""
    body, after = act_blocks(text, r"^### ZAKON O RADU\s*$")
    act = build_act(body, marked_titles=True, notes=[])
    act.before, act.after = preamble(text, r"^### ZAKON O RADU\s*$"), after
    return act


def parse_act_consolidated(text: str) -> Act:
    """The consolidated text of 2004."""
    body, after = act_blocks(text, r"^## ZAKON O RADU")
    act = build_act(body, marked_titles=False, notes=[])
    act.before, act.after = preamble(text, r"^## ZAKON O RADU"), after
    return act


def parse_quoted(text: str, notes: list[str] | None = None, typography: bool = True) -> Act:
    """New articles from an amendment: each with a title, paragraphs, and items. TYPOGRAPHY is False for a
    text in the common typography."""
    notes = notes if notes is not None else []
    act = build_act(all_blocks(text, typography), marked_titles=False, notes=notes)
    if act.before:
        notes.append(f"text comes before the first article: {act.before[0][:60]!r}")
    return act


def parse_paras(text: str, notes: list[str] | None = None, typography: bool = True) -> list[Para]:
    """The paragraphs of a quoted new text."""
    notes = notes if notes is not None else []
    article = Article("-")
    body = Body(article, notes)
    for lines in all_blocks(text, typography):
        for index, line in enumerate(lines):
            body.line(line, new_block=index == 0)
    return article.paras


def parse_article_text(text: str, titled: bool, notes: list[str] | None = None, typography: bool = True) -> tuple[list[Para], str]:
    """The paragraphs of a quoted new text that has no article heading, and its title when it has one."""
    notes = notes if notes is not None else []
    blocks = [b for b in all_blocks(text, typography) if b]
    if titled:
        if len(blocks) < 2:
            raise ValueError(f"the new text has no title and paragraphs: {text[:70]!r}")
        return parse_paras("\n\n".join(" ".join(b) for b in blocks[1:]), notes, typography), " ".join(blocks[0])
    paras = parse_paras(text, notes, typography)
    if len(paras) > 1 and paras[0].num is None:
        raise ValueError(f"the new text starts with text that is not a paragraph: {paras[0].text[:60]!r}")
    return paras, ""


def parse_items(text: str, notes: list[str] | None = None, typography: bool = True) -> list[Item]:
    """The items of a quoted new text. A plain line continues the item before it."""
    notes = notes if notes is not None else []
    article = Article("-")
    article.paras.append(Para("1", ":", []))
    body = Body(article, notes, plain_items=True)
    for lines in all_blocks(text, typography):
        for line in lines:
            body.line(line, new_block=False)
    para = article.paras[0]
    if len(article.paras) > 1 or para.text != ":" or not para.items:
        raise ValueError(f"the text is not a list of items: {text[:70]!r}")
    return para.items


def parse_dash_items(text: str, typography: bool = True) -> list[Item]:
    """The items with a dash in a quoted new text: "- text" one or more times in one span."""
    text = one_space(clean(text) if typography else text).strip(" ")
    if not DASH_LINE.match(text):
        raise ValueError(f"the new text has no item with a dash: {text[:70]!r}")
    starts = [0] + [m.start() for m in re.finditer(r"(?<=, )[-" + DASH + r"] (?=\S)", text)]
    bounds = starts + [len(text)]
    return [Item("-", text[start:end].lstrip("-" + DASH).strip(" "), text[start]) for start, end in zip(bounds, bounds[1:])]


def flatten(paras: list[Para], typography: bool = False) -> str:
    """The text of paragraphs as one line."""
    out = []
    for para in paras:
        out.append(f"({para.num}) {para.text}" if para.num is not None else para.text)
        for item in para.items:
            out.append(f"{item.shown} {item.text}")
    text = " ".join(out)
    return loose(text) if typography else text


def flatten_article(article: Article, typography: bool = False) -> str:
    return flatten(article.paras, typography)


def clone(article: Article) -> Article:
    return copy.deepcopy(article)


def article_heads_text(article: Article) -> str:
    return " | ".join(f"{h.kind} {h.label}: {h.text}" for h in article.heads)


def render(act: Act) -> str:
    """The act as text, in the layout of the Act of 1995 in the dataset: the text before the first
    heading, the articles with their headings, and the text after the last article."""
    out = list(act.before)
    for article in act.articles:
        for heading in article.heads:
            out.append(f"{heading.label}. {heading.text}")
        if article.title:
            out.append(TITLE_MARKER + article.title)
        out.append(f"Članak {article.label}.")
        for para in article.paras:
            out.append((f"({para.num}) " if para.num is not None else "") + para.text)
            for item in para.items:
                out.append(f"{item.shown} {item.text}")
    out.extend(act.after)
    return "\n\n".join(out) + "\n"


def main() -> int:
    path = sys.argv[1]
    text = read(path)
    parser = parse_act_consolidated if "consolidated" in path else parse_act_base
    act = parser(text)
    print(f"articles: {len(act.articles)} | first {act.articles[0].label} | last {act.articles[-1].label}"
          f" | paragraphs {sum(len(a.paras) for a in act.articles)}"
          f" | items {sum(len(p.items) for a in act.articles for p in a.paras)}"
          f" | blocks after the act: {len(act.after)}")
    for note in act.notes:
        print("note:", note)
    if len(sys.argv) > 2:
        for article in act.articles:
            if article.label == sys.argv[2]:
                print(f"{article_heads_text(article)} | {article.label} {OPEN}{article.title}{CLOSE}")
                for para in article.paras:
                    print(f"  ({para.num}) {para.text}")
                    for item in para.items:
                        print(f"      {item.shown} {item.text}")
    return 0
if __name__ == "__main__":
    sys.exit(main())
