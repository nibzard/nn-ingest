"""The replay: the records change an act.

An address names a unit of the act:

    3              article 3
    3.1            paragraph 1 of article 3; its items are a part of it. An amending record that
                   names paragraph 1 of an article with one paragraph without a number gives it
                   the number 1. A record of the editorial pass does not.
    3.1.7          item 7 of that paragraph; a label can be "53.a"; the items with a dash that
                   follow the item are a part of it
    3.1/-2         the second item with a dash in that paragraph
    title(3)       the heading above article 3
    chapter(203)   the heading of the chapter above article 203
    chapter(=III)  the heading of the chapter with the Roman number III
    section(205)   the heading inside the chapter above article 205
    2..242         the articles 2 to 242
    186.3..9       the paragraphs 3 to 9 of article 186
    228.1.74..76   the items 74 to 76 of paragraph 1 of article 228
    act            the whole act

A record is ADDRESS OP [old] ARGS. A quoted span of the amending text is "qK". A literal is between
guillemets; the two signs "\\n" in a literal are a line break.

    3.1 replace q1 with q2 [all | #N]     the words of q1 become the words of q2
    3.1 approx q1 with q2                  the same, when the amending text quotes the act inexactly:
                                           the passage that is the most like q1 gets the words of q2
    3.1 approx q1                          the passage that is the most like q1 goes away
    3.1 delete q1                          the words of q1 go away
    3.1 after q1 : +q2                     a space and q2 come after q1
    3.1 before q1 : -«o»                   the letter "o" in front of q1 goes away
    3 end : -«.» +«,» +q2                  the last period becomes a comma, then a space and q2
    3.1 = q2                               paragraph 1 gets the text of q2
    3 = q2                                 article 3 gets the paragraphs of q2
    3 = q2 title                           the same, and also the heading above article 3
    3 insert_para_after 1 = q2             the paragraphs of q2 come after paragraph 1
    3.1 insert_item_after 7 = q2           the items of q2 come after item 7
    3.1/-2 insert_dash_after = q2           the items with a dash of q2 come after the second item with a dash
    3 insert_article_after = q2 title q1   the articles of q2 come after article 3
    3.2 delete                             paragraph 2 goes away, with its items
    3 delete                               article 3 goes away, with its heading
    3 renumber old 2,3 -> 3,4              the old paragraphs 2 and 3 get the numbers 3 and 4
    3.1 relabel old 78 -> 74               the item with the label 78 gets the label 74
    2..242 inflect q1 -> q2 headings       each word that starts with q1 becomes q2 with the same end;
                                           also in the headings above
    act renumber_articles                 each article gets its number in the order of the act
    act renumber_references               each reference to an article of this act gets the new number
    110.1 unnumber                         the paragraph has no number in the consolidated text
    act dash = "–"                         each item with a dash gets this dash
    before = q1 q2                        the text before the first heading gets these blocks
    after = ""                            the text after the last article has no block
    act inflect q1 -> q2 stems 6,7         the same, with the first 6 letters of q1 and the first 7 of q2
    act inflect pairs a, b "c d", e headings
                                           each word that starts with the literal a gets the literal b in
                                           front, and each phrase "c d" becomes "e"; the first letter keeps its case

"old" makes the engine look at the paragraphs that were there before this own article. The other
micro-ops after ":" are: -«X» (X must be there), +«X», cut_sentence, cut_rest. The words of a quoted
span come with a space where they need one: "+q2" after an anchor gives "anchor q2 next", and
"anchor, q2 next" after "+«,»". A heading can write a
quoted word in capitals: the engine reads it without case and writes the new word in the same case.

The engine logs each error and continues. A record that changes no text is an error. At the end of a
record file it reports each article where the numbers of the paragraphs or the labels of the items
are not in order. Each record "approx" and
each replacement in another case is in the list "adjust" of the engine.

"""
from __future__ import annotations

import difflib
import re
from collections import Counter
from dataclasses import dataclass, field

import actmodel
from actmodel import Act, Article, Heading, Item, Para
from records import Record, literal

LABEL = r"\d+(?:\.[a-z])?"
ADDRESS = re.compile(
    r"^(" + LABEL + r")(?:\.(" + LABEL + r"))?(?:\.(" + LABEL + r"))?(?:/-(\d+))?(?:\.\.(" + LABEL + r"))?$"
)
QUOTE_KEY = re.compile(r"^q\d+$")
OPEN, CLOSE = actmodel.OPEN, actmodel.CLOSE
SPACE_BEFORE_PUNCT = re.compile(r" ([.,;:])")


DOUBLE_SIGN = re.compile(r"(?<![,.,])([,.])\1(?![,.,])")


def tidy(text: str) -> str:
    """One space between words, no space in front of a sign, and one sign where two came together."""
    return DOUBLE_SIGN.sub(r"\1", SPACE_BEFORE_PUNCT.sub(r"\1", actmodel.one_space(text)))


def to_roman(number: int) -> str:
    out = ""
    for value, sign in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"),
                        (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while number >= value:
            out, number = out + sign, number - value
    return out


def heading_text(heading: Heading) -> str:
    return f"{heading.label}. {heading.text}".strip()


@dataclass
class Container:
    kind: str
    article: Article
    para: Para | None = None
    item: Item | None = None
    heading: Heading | None = None
    mark: str = ""

    def get(self) -> str:
        if self.kind == "item":
            return self.item.text
        if self.kind == "para":
            return self.para.text
        if self.kind == "title":
            return self.article.title
        return heading_text(self.heading)

    def set(self, text: str) -> None:
        if self.mark and self.mark not in self.article.touched:
            self.article.touched.append(self.mark)
        if self.kind == "item":
            self.item.text = text
        elif self.kind == "para":
            self.para.text = text
        elif self.kind == "title":
            self.article.title = text
        else:
            match = re.match(r"^([IVXLC]+|\d+)\.?\s*(.*)$", text)
            self.heading.label, self.heading.text = (match.group(1), match.group(2)) if match else ("", text)


@dataclass(kw_only=True)
class Target:
    kind: str
    article: Article | None = None
    articles: list[Article] = field(default_factory=list)
    paras: list[Para] = field(default_factory=list)
    para: Para | None = None
    item: Item | None = None
    items: list[Item] = field(default_factory=list)
    heading: Heading | None = None
    containers: list[Container] = field(default_factory=list)


def family(para: Para, item: Item) -> list[Item]:
    """An item and the items with a dash that follow it."""
    start = end = para.items.index(item) + 1
    while end < len(para.items) and para.items[end].label == "-":
        end += 1
    return para.items[start - 1:end]


def micro_parts(record: Record, engine: "Engine", text: str, place: int, ops: list[str]) -> tuple[str, int]:
    """The micro-ops change the text at the place. The place moves with an insertion."""
    for step in ops:
        sign, body = (step[0], step[1:]) if step[0] in "+-" else ("", step)
        if body and body[0] == OPEN:
            value = literal(step)
        elif QUOTE_KEY.match(body):
            value = engine.value(record, body)
        elif body == "cut_sentence":
            stop = text.find(".", place)
            if stop < 0:
                raise ValueError("no sentence ends after the anchor")
            text, value = text[:place] + text[stop + 1:], ""
        elif body == "cut_rest":
            text, value = text[:place], ""
        else:
            raise ValueError(f"unknown micro-op {step}")
        if sign == "-":
            target = value.strip(" ")
            if not target:
                raise ValueError("a micro-op deletes no text")
            if record.op in ("before", "end"):
                head = text[:place].rstrip(" ")
                hit = head.endswith(target)
                if hit:
                    text, place = head[:-len(target)] + text[place:], place - len(target)
            else:
                start = place + (len(text[place:]) - len(text[place:].lstrip(" ")))
                hit = text[start:start + len(target)] == target
                if hit:
                    text = text[:start] + text[start + len(target):]
            if not hit:
                raise ValueError(f"the text {target!r} is not at the anchor")
        elif value:
            if QUOTE_KEY.match(body) and value[0].isalnum():
                before = place == 0 or text[place - 1] in " " + OPEN + "("
                after = place == len(text) or text[place] in " " + CLOSE + ").,;:!?"
                value = ("" if before else " ") + value + ("" if after else " ")
            text = text[:place] + value + text[place:]
            place += len(value)
    return text, place


class Engine:
    def __init__(self, act: Act):
        self.act, self.errors, self.notes, self.already, self.adjust = act, [], [], [], []
        self.counts: Counter = Counter()
        self.tag, self.units = "", {}

    def fail(self, record: Record, message: str) -> None:
        self.counts["error"] += 1
        self.errors.append(f"{self.tag}:{record.where}: {record.text()}: {message}")

    def applied_before(self, record: Record) -> None:
        """The new text is in the act, so the dataset has the change already."""
        self.counts["already"] += 1
        self.already.append(f"{self.tag}:{record.where}: {record.text()}")

    def value(self, record: Record, arg: str) -> str:
        if QUOTE_KEY.match(arg):
            return actmodel.clean(self.units[record.key].quote(arg).raw)
        return actmodel.one_space(literal(arg))

    def text(self, record: Record, arg: str) -> str:
        """The text of a quoted span with its line breaks. A new text with a structure needs them."""
        if not QUOTE_KEY.match(arg):
            return literal(arg)
        raw = actmodel.normalize(self.units[record.key].quote(arg).raw)
        return "\n".join(line.strip() for line in raw.strip("\n").split("\n"))

    def mark(self, record: Record) -> str:
        return f"{self.tag}:{record.unit}"

    def run(self, tag: str, records: list[Record], units: dict, watch=None) -> None:
        """Applies the records of a file. WATCH, when given, is called with (tag, record, engine) after
        each record."""
        self.tag, self.units = tag, units
        unit = None
        for record in records:
            if unit is not None and record.key != unit:
                self.end_of_unit()
            unit = record.key
            self.apply(record)
            if watch:
                watch(tag, record, self)
        self.end_of_unit()
        self.check_order()

    def end_of_unit(self) -> None:
        for article in self.act.articles:
            for para in article.paras:
                para.fresh = para.renumbered = False
                for item in para.items:
                    item.renumbered = False

    @staticmethod
    def word_containers(article: Article, mark: str) -> list[Container]:
        out = []
        for para in article.paras:
            out.append(Container("para", article, para=para, mark=mark))
            out.extend(Container("item", article, para=para, item=item, mark=mark) for item in para.items)
        return out

    def find_para(self, record: Record, article: Article, number: str) -> Para | None:
        found = [para for para in article.paras if para.num == number]
        if record.old and [para for para in found if not para.fresh]:
            found = [para for para in found if not para.fresh]
        if record.old and [para for para in found if not para.renumbered]:
            found = [para for para in found if not para.renumbered]
        if not found and number == "1" and len(article.paras) == 1 and article.paras[0].num is None:
            if not record.editorial:
                article.paras[0].num = "1"
            return article.paras[0]
        if len(found) != 1:
            shown = ",".join(str(para.num) for para in article.paras)
            self.fail(record, f"paragraph {number} occurs {len(found)} times in article {article.label} ({shown})")
            return None
        return found[0]

    NUMBER = r"\d+(?:\.[a-z])?(?:\.)?"
    REFERENCE = re.compile(r"(član(?:ak|ka|ku|kom|ci|cima|ca|ce|cu|aka|ama)?|čl\.)\s+((?:NUMBER(?:\s*(?:,\s*|\s+i\s+|\s+do\s+))?)+)"
                           .replace("NUMBER", NUMBER), re.IGNORECASE)
    LABEL_NUMBER = re.compile(r"(\d+(?:\.[a-z])?)(\.)?")

    def renumber_references(self, record: Record) -> None:
        """Each reference to an article of this act gets the new number. The table of the new numbers comes
        from the record "act renumber_articles" before this one. A list of numbers after the word
        "članak" is a part of the reference."""
        table = self.act.map
        if not table:
            raise ValueError("no record before this one numbered the articles of the act again")

        def whole(match):
            def one(part):
                label, dot = part.group(1), part.group(2) or ""
                return table[label] + ("." if dot or "." in label else "") if label in table else part.group(0)
            return match.group(1) + " " + self.LABEL_NUMBER.sub(one, match.group(2))

        for article in self.act.articles:
            for container in [Container("title", article)] + self.word_containers(article, self.mark(record)):
                text = container.get()
                new = self.REFERENCE.sub(whole, text)
                if new != text:
                    container.set(new)

    def target(self, record: Record) -> Target | None:
        if record.address in ("before", "after"):
            return Target(kind=record.address)
        if record.address == "act":
            return Target(kind="act", containers=[c for a in self.act.articles for c in self.word_containers(a, self.mark(record))])
        named = re.fullmatch(r"(chapter|section)\(=([IVXLC]+)\)", record.address)
        if named:
            kind, label = named.groups()
            article = next((a for a in self.act.articles if any(h.kind == kind and h.label == label for h in a.heads)), None)
            if article is None:
                self.fail(record, f"the act has no {kind} with the number {label}")
                return None
            heading = next(h for h in article.heads if h.kind == kind and h.label == label)
            return Target(kind="heading", article=article, heading=heading,
                          containers=[Container("heading", article, heading=heading, mark=self.mark(record))])
        scoped = re.fullmatch(r"(title|chapter|section)\((" + LABEL + r")\)", record.address)
        if scoped:
            scope, label = scoped.groups()
            article = self.act.article(label)
            if article is None:
                self.fail(record, f"the act has no article {label}")
                return None
            if scope == "title":
                return Target(kind="title", article=article, containers=[Container("title", article, mark=self.mark(record))])
            heading = next((h for h in reversed(article.heads) if h.kind == scope), None)
            if heading is None:
                self.fail(record, f"no {scope} heading is above article {label}")
                return None
            return Target(kind="heading", article=article, heading=heading,
                          containers=[Container("heading", article, heading=heading, mark=self.mark(record))])
        between = re.fullmatch(r"(" + LABEL + r")\.\.(" + LABEL + r")", record.address)
        if between:
            label, end = between.groups()
            article = self.act.article(label)
            if article is None or self.act.article(end) is None or self.act.index(end) < self.act.index(label):
                self.fail(record, f"the range {label}..{end} is not in the act")
                return None
            articles = self.act.articles[self.act.index(label):self.act.index(end) + 1]
            return Target(kind="articles", article=article, articles=articles,
                          containers=[c for a in articles for c in self.word_containers(a, self.mark(record))])
        match = ADDRESS.fullmatch(record.address)
        if not match:
            self.fail(record, "the address has an unknown form")
            return None
        label, para, item, dash, end = match.groups()
        article = self.act.article(label)
        if article is None:
            self.fail(record, f"the act has no article {label}")
            return None
        if para is None:
            if end:
                self.fail(record, "a range of articles has the form 231..241")
                return None
            return Target(kind="article", article=article, containers=self.word_containers(article, self.mark(record)))
        found = self.find_para(record, article, para)
        if found is None:
            return None
        if end and item is None and dash is None:
            last = self.find_para(record, article, end)
            if last is None:
                return None
            if article.paras.index(last) < article.paras.index(found):
                self.fail(record, f"the range {record.address} is not in the article")
                return None
            paras = article.paras[article.paras.index(found):article.paras.index(last) + 1]
            containers = [Container(kind, article, para=para_, item=item_, mark=self.mark(record))
                          for para_ in paras for kind, item_ in [("para", None)] + [("item", i) for i in para_.items]]
            return Target(kind="paras", article=article, paras=paras, containers=containers)
        if end and item is not None and dash is None:
            first = next((i for i in found.items if i.label == item), None)
            last = next((i for i in found.items if i.label == end), None)
            if first is None or last is None or found.items.index(last) < found.items.index(first):
                self.fail(record, f"the range {record.address} is not in the paragraph")
                return None
            chosen = found.items[found.items.index(first):found.items.index(last) + 1]
            return Target(kind="items", article=article, para=found, item=first,
                          containers=[Container("item", article, para=found, item=i, mark=self.mark(record)) for i in chosen])
        if dash:
            items = [i for i in found.items if i.label == "-"]
            if len(items) < int(dash):
                self.fail(record, f"paragraph {para} of article {label} has {len(items)} items with a dash")
                return None
            chosen = items[int(dash) - 1]
            return Target(kind="item", article=article, para=found, item=chosen,
                          containers=[Container("item", article, para=found, item=chosen, mark=self.mark(record))])
        if item is None:
            if end:
                self.fail(record, "the address has an unknown form")
                return None
            return Target(kind="para", article=article, para=found, containers=[Container("para", article, para=found, mark=self.mark(record))]
                         + [Container("item", article, para=found, item=i, mark=self.mark(record)) for i in found.items])
        chosen = next((i for i in found.items if i.label == item), None)
        if chosen is None:
            self.fail(record, f"paragraph {para} of article {label} has no item {item}")
            return None
        group = family(found, chosen)
        return Target(kind="item", article=article, para=found, item=chosen, items=group,
                      containers=[Container("item", article, para=found, item=i, mark=self.mark(record)) for i in group])

    @staticmethod
    def which(args: list[str]) -> str | int | None:
        for arg in args:
            if arg == "all":
                return "all"
            if arg.startswith("#"):
                return int(arg[1:])
        return None

    @staticmethod
    def same_case(new: str, old: str) -> str:
        if old.isupper():
            return new.upper()
        return new[:1].upper() + new[1:] if old[:1].isupper() else new

    def near(self, containers: list[Container], old: str) -> tuple[Container, int, int, float, float] | None:
        """The passage that is the most like the quoted words: its container, start, end and likeness; then
        the likeness of the best passage that does not overlap it."""
        count = len(old.split(" "))
        widths = sorted({width for width in (count - 1, count, count + 1) if width >= 1})
        windows = []
        for container in containers:
            text = container.get()
            starts = [m.start() for m in re.finditer(r"\S+", text)]
            for width in widths:
                for n, start in enumerate(starts):
                    stop = starts[n + width] if n + width < len(starts) else len(text)
                    likeness = difflib.SequenceMatcher(None, text[start:stop], old, autojunk=False).ratio()
                    windows.append((likeness, container, start, stop))
        if not windows:
            return None
        likeness, container, start, stop = max(windows, key=lambda w: w[0])
        text = container.get()
        while stop > start and text[stop - 1] in " .,;:" and not old.endswith(text[stop - 1]):
            stop -= 1
        while stop > start and text[start] in "(\"«" and not old.startswith(text[start]):
            start += 1
        apart = [w[0] for w in windows if w[1] is not container or w[3] <= start or w[2] >= stop]
        return container, start, stop, likeness, max(apart or [0.0])

    @staticmethod
    def occurrences(text: str, old: str) -> list[int]:
        """The places of a text, as whole words; when there is none, the places inside a word."""
        inside = [m.start() for m in re.finditer(r"(?<!\w)" + re.escape(old) + r"(?!\w)", text)]
        return inside or [m.start() for m in re.finditer(re.escape(old), text)]

    @staticmethod
    def exact(text: str, old: str) -> list[int]:
        return [m.start() for m in re.finditer(r"(?<!\w)" + re.escape(old) + r"(?!\w)", text)]


    def apply(self, record: Record) -> None:
        op = record.op
        if op != "=":
            record.args = [arg for arg in record.args if arg != "="]
        args = record.args
        before = len(self.errors) + len(self.already)
        state = actmodel.render(self.act)
        try:
            if op == "new":
                self.new_article(record)
                return
            target = self.target(record)
            if target is None:
                return
            if op in ("replace", "delete") and args:
                self.replace(record, target, self.value(record, args[0]),
                             "" if op == "delete" else self.value(record, args[2]), self.which(args[1:] if op == "delete" else args[3:]))
            elif op == "delete":
                self.remove(record, target)
            elif op == "approx":
                self.approx(record, target, self.value(record, args[0]), self.value(record, args[2]) if len(args) > 2 else "")
            elif op in ("after", "before", "end"):
                self.micro(record, target)
            elif op == "=" and target.kind in ("before", "after"):
                blocks = [actmodel.one_space(" ".join(lines)) for arg in args
                          for lines in actmodel.all_blocks(self.text(record, arg), typography=False)]
                setattr(self.act, target.kind, [block for block in blocks if block])
            elif op == "=":
                self.set(record, target)
            elif op == "insert_para_after":
                self.insert_paras(record, target)
            elif op == "insert_item_after":
                self.insert_items(record, target)
            elif op == "insert_dash_after":
                self.insert_dashes(record, target)
            elif op == "insert_article_after":
                self.insert_articles(record, target)
            elif op == "renumber":
                self.renumber(record, target, "num")
            elif op == "relabel":
                self.renumber(record, target, "label")
            elif op == "inflect":
                self.inflect(record, target)
            elif op == "renumber_articles":
                self.act.map = {article.label: str(n) for n, article in enumerate(self.act.articles, 1)}
                for n, article in enumerate(self.act.articles, 1):
                    article.label = str(n)
            elif op == "renumber_references":
                self.renumber_references(record)
            elif op == "dash":
                if target.kind != "act":
                    raise ValueError("the address must be the act")
                for article in self.act.articles:
                    for para in article.paras:
                        for item in para.items:
                            if item.label == "-":
                                item.dash = self.value(record, args[0])
            elif op == "unnumber":
                if target.kind != "para":
                    raise ValueError("the address must name a paragraph")
                target.para.num = None
            elif op == "renumber_sections":
                count = 0
                for article in self.act.articles:
                    for heading in article.heads:
                        count = 0 if heading.kind == "chapter" else count + 1
                        if heading.kind == "section":
                            heading.label = str(count)
            elif op == "number":
                for n, para in enumerate(target.article.paras, 1):
                    para.num = str(n)
            elif op == "give_headings":
                other = self.act.article(args[0])
                if other is None or other is target.article:
                    raise ValueError("the act has no other article " + args[0])
                other.heads[0:0] = target.article.heads
                target.article.heads = []
                self.touch(target)
            elif op == "prepend_chapter":
                last = max([actmodel.roman_value(h.label) for a in self.act.articles for h in a.heads if h.kind == "chapter"] or [0])
                target.article.heads.insert(0, actmodel.Heading("chapter", to_roman(last + 1), actmodel.one_space(self.value(record, args[-1]))))
                self.touch(target)
            else:
                self.fail(record, "unknown operation")
        except ValueError as error:
            self.fail(record, str(error))
            return
        if len(self.errors) + len(self.already) != before:
            return
        if actmodel.render(self.act) == state:
            self.fail(record, "the record changed nothing")
            return
        self.counts["applied"] += 1

    def replace(self, record: Record, target: Target, old: str, new: str, which) -> None:
        found = [(c, start, new) for c in target.containers for start in self.exact(c.get(), old)]
        if not found:
            found = [(c, start, new) for c in target.containers for start in self.occurrences(c.get(), old)]
            if found:
                self.adjust.append(f"{self.tag}:{record.where}: {record.text()}: the text {old!r} is in the target only inside a word")
        if not found:
            found = [(c, start, self.same_case(new, c.get()[start:start + len(old)]))
                     for c in target.containers if c.kind == "heading"
                     for start in self.occurrences(c.get().lower(), old.lower())]
            if found:
                self.adjust.append(f"{self.tag}:{record.where}: {record.text()}: the heading writes the word in another case")
        if not found:
            if new and len([1 for c in target.containers for _ in self.occurrences(c.get(), new)]) == 1:
                self.applied_before(record)
                return
            near = self.near(target.containers, old)
            hint = f"; the passage most like it is {near[0].get()[near[1]:near[2]]!r} ({near[3]:.2f})" if near and near[3] >= 0.6 else ""
            self.fail(record, f"the text {old!r} is not in {record.address}{hint}")
            return
        if len(found) > 1 and which is None:
            self.fail(record, f"the text {old!r} is in {record.address} {len(found)} times")
            return
        if which != "all" and (which is None or which > len(found)):
            which = 1
        chosen = found if which == "all" else [found[which - 1]]
        for container, start, words in reversed(chosen):
            text = container.get()
            container.set(tidy(text[:start] + words + text[start + len(old):]))

    def approx(self, record: Record, target: Target, old: str, new: str) -> None:
        found = self.near(target.containers, old)
        if found is None or found[3] < 0.8:
            self.fail(record, f"no passage is like the quoted words {old!r}")
            return
        if found[4] >= 0.8:
            self.fail(record, f"two passages are like the quoted words {old!r}")
            return
        container, start, stop, likeness, _ = found
        text = container.get()
        container.set(tidy(text[:start] + new + text[stop:]))
        self.adjust.append(f"{self.tag}:{record.where}: {record.text()}: the act had {text[start:stop]!r} ({likeness:.2f})")

    def remove(self, record: Record, target: Target) -> None:
        if target.kind == "para":
            target.article.paras.remove(target.para)
        elif target.kind == "item":
            for item in target.items:
                target.para.items.remove(item)
        elif target.kind == "items":
            for container in target.containers:
                target.para.items.remove(container.item)
        elif target.kind == "paras":
            for para in target.paras:
                target.article.paras.remove(para)
        elif target.kind == "title":
            target.article.title = ""
        elif target.kind == "heading":
            target.article.heads.remove(target.heading)
        elif target.kind in ("article", "articles"):
            for article in target.articles or [target.article]:
                index = self.act.index(article.label)
                self.act.articles.pop(index)
                if article.heads and index < len(self.act.articles):
                    following = self.act.articles[index]
                    following.heads = article.heads + [h for h in following.heads if h not in article.heads]
        else:
            self.fail(record, "this address names no unit that can go away")

    def micro(self, record: Record, target: Target) -> None:
        args = record.args
        if record.op == "end":
            if len(target.containers) != 1:
                self.fail(record, "the address names more than one text")
                return
            container = target.containers[0]
            place = len(container.get())
        else:
            anchor = self.value(record, args[0])
            positions = [(c, start) for c in target.containers for start in self.occurrences(c.get(), anchor)]
            if not positions:
                near = self.near(target.containers, anchor)
                hint = f"; the passage most like it is {near[0].get()[near[1]:near[2]]!r} ({near[3]:.2f})" if near and near[3] >= 0.6 else ""
                self.fail(record, f"the anchor {args[0]} is not in {record.address}{hint}")
                return
            which = self.which(args)
            if len(positions) > 1 and which is None:
                self.fail(record, f"the anchor {args[0]} is in {record.address} {len(positions)} times")
                return
            container, start = positions[0] if which in (None, "all") else positions[which - 1]
            place = start + len(anchor) if record.op == "after" else start
        ops = args[args.index(":") + 1:] if ":" in args else []
        container.set(tidy(micro_parts(record, self, container.get(), place, ops)[0]))

    def set(self, record: Record, target: Target) -> None:
        flat = self.value(record, record.args[0])
        text = flat if target.kind in ("item", "title", "heading") else self.text(record, record.args[0])
        if target.kind == "para":
            paras = actmodel.parse_paras(text, self.notes, typography=False)
            if len(paras) != 1:
                raise ValueError(f"the new text has {len(paras)} paragraphs")
            target.para.text, target.para.items = paras[0].text, paras[0].items
            if paras[0].num is not None and paras[0].num != target.para.num:
                self.adjust.append(f"{self.tag}:{record.where}: {record.text()}: the new text numbers the paragraph"
                                   f" {paras[0].num}; the paragraph keeps its number {target.para.num}")
            self.touch(target)
        elif target.kind == "item":
            try:
                items = actmodel.parse_items(text, self.notes, typography=False)
            except ValueError:
                items = [Item(target.item.label, actmodel.one_space(flat))]
            items[0].label = target.item.label
            place = target.para.items.index(target.item)
            target.para.items[place:place + len(target.items)] = items
            self.touch(target)
        elif target.kind == "paras":
            paras = actmodel.parse_paras(text, self.notes, typography=False)
            index = target.article.paras.index(target.paras[0])
            target.article.paras[index:index + len(target.paras)] = paras
            self.touch(target)
        elif target.kind == "article":
            new = actmodel.parse_quoted(text, self.notes, typography=False)
            if len(new.articles) == 1 and not new.before:
                paras, title = new.articles[0].paras, new.articles[0].title
            else:
                paras, title = actmodel.parse_article_text(text, "title" in record.args, self.notes, typography=False)
            if "title" in record.args:
                if not title:
                    raise ValueError("the new text has no title above the article")
                target.article.title = title
            target.article.paras = paras
            self.touch(target)
        elif target.kind == "title":
            target.article.title = actmodel.one_space(flat)
            self.touch(target)
        elif target.kind == "heading":
            target.containers[0].set(actmodel.one_space(flat))
        else:
            raise ValueError("this address names no unit that can get a new text")

    def touch(self, target: Target) -> None:
        if target.containers and target.containers[0].mark not in target.article.touched:
            target.article.touched.append(target.containers[0].mark)

    def insert_paras(self, record: Record, target: Target) -> None:
        if target.kind == "article":
            number = record.args[0] if record.args else ""
            if not number.isdigit():
                raise ValueError("the address must name a paragraph")
            found = self.find_para(record, target.article, number)
            if found is None:
                return
            target = Target(kind="para", article=target.article, para=found)
        if target.kind != "para":
            raise ValueError("the address must name a paragraph")
        paras = actmodel.parse_paras(self.text(record, record.args[-1]), self.notes, typography=False)
        index = target.article.paras.index(target.para)
        for para in paras:
            para.fresh = True
        target.article.paras[index + 1:index + 1] = paras
        self.touch(target)

    def insert_items(self, record: Record, target: Target) -> None:
        if target.kind != "item":
            raise ValueError("the address must name an item")
        items = actmodel.parse_items(self.text(record, record.args[-1]), self.notes, typography=False)
        index = target.para.items.index(target.items[-1])
        target.para.items[index + 1:index + 1] = items
        self.touch(target)

    def insert_dashes(self, record: Record, target: Target) -> None:
        if target.kind != "item" or target.item.label != "-":
            raise ValueError("the address must name an item with a dash")
        items = actmodel.parse_dash_items(self.text(record, record.args[-1]), typography=False)
        if not items:
            raise ValueError("the new text has no item with a dash")
        index = target.para.items.index(target.item)
        target.para.items[index + 1:index + 1] = items
        self.touch(target)

    def insert_articles(self, record: Record, target: Target) -> None:
        if target.kind != "article":
            raise ValueError("the address must name one article")
        new = actmodel.parse_quoted(self.text(record, record.args[0]), self.notes, typography=False)
        if not new.articles:
            raise ValueError("the new text has no article")
        if len(new.articles) == 1 and len(record.args) >= 3 and record.args[1] == "title":
            new.articles[0].title = actmodel.one_space(self.value(record, record.args[2]))
        for article in new.articles:
            article.fresh = True
            article.touched.append(self.mark(record))
        index = self.act.index(target.article.label)
        self.act.articles[index + 1:index + 1] = new.articles

    def renumber(self, record: Record, target: Target, attribute: str) -> None:
        args = record.args
        side = lambda tokens: [(self.value(record, part) if QUOTE_KEY.match(part) else part).rstrip(".")
                               for token in tokens for part in token.split(",") if part]
        old_list, new_list = side(args[:args.index("->")]), side(args[args.index("->") + 1:])
        if len(old_list) != len(new_list):
            raise ValueError("the two lists have different lengths")
        if attribute == "num":
            units = target.article.paras if target.kind in ("para", "article") else [p for a in target.articles for p in a.paras]
            key = "num"
        else:
            units, key = target.para.items, "label"
        pairs = []
        for old, new in zip(old_list, new_list):
            found = [u for u in units if getattr(u, key) == old]
            if record.old and [u for u in found if not getattr(u, "fresh", False)]:
                found = [u for u in found if not getattr(u, "fresh", False)]
            if record.old and [u for u in found if not getattr(u, "renumbered", False)]:
                found = [u for u in found if not getattr(u, "renumbered", False)]
            if len(found) != 1:
                raise ValueError(f"{key} {old} occurs {len(found)} times in {record.address}")
            pairs.append((found[0], new))
        for unit, new in pairs:
            setattr(unit, key, new)
            unit.renumbered = True

    def new_article(self, record: Record) -> None:
        text = self.text(record, record.args[-1])
        article = actmodel.Article(record.address, paras=actmodel.parse_paras(text, self.notes, typography=False))
        if "title" in record.args:
            article.title = actmodel.one_space(self.value(record, record.args[record.args.index("title") + 1]))
        article.fresh, article.touched = True, [self.mark(record)]
        self.act.articles.append(article)

    def inflect(self, record: Record, target: Target) -> None:
        """Each word that starts with the old form gets the new form. The first letter keeps its case.
        The old form is the quoted word, or its stem, or one of the pairs of the record."""
        if "pairs" in record.args:
            rest = record.args[record.args.index("pairs") + 1:]
            pairs = [(literal(rest[n]), literal(rest[n + 2])) for n in range(0, len(rest) - 2, 3)]
        else:
            old, new = self.value(record, record.args[0]), self.value(record, record.args[2])
            if "stems" in record.args:
                lengths = [int(x) for x in record.args[record.args.index("stems") + 1].split(",")]
                old, new = old[:lengths[0]], new[:lengths[1]]
            pairs = [(old, new)]
        pattern = re.compile("(?<!\\w)(?:" + "|".join(re.escape(old) for old, _ in sorted(pairs, key=lambda p: -len(p[0]))) + ")",
                             re.IGNORECASE)

        def change(match: re.Match) -> str:
            word = match.group()
            old, new = next(p for p in pairs if p[0].lower() == word.lower())
            return self.same_case(new, word) + word[len(old):]

        headings = "headings" in record.args
        articles = target.articles or ([target.article] if target.article else self.act.articles)
        if headings:
            for article in articles:
                for container in [Container("title", article, mark=self.mark(record))] + \
                        [Container("heading", article, heading=h, mark=self.mark(record)) for h in article.heads]:
                    before = container.get()
                    if pattern.search(before):
                        container.set(pattern.sub(change, before))
        for container in target.containers:
            before = container.get()
            if pattern.search(before):
                container.set(pattern.sub(change, before))

    def check_order(self) -> None:
        for article in self.act.articles:
            touched, article.touched = article.touched, []
            if not touched:
                continue
            numbers = [para.num for para in article.paras]
            if numbers != [str(n + 1) for n in range(len(numbers))] and numbers != [None]:
                self.notes.append(f"{self.tag}: article {article.label}: paragraphs {numbers}")
            for para in article.paras:
                labels = [item.label for item in para.items if item.label != "-"]
                keys = [(int(re.match(r"\d+", x).group()), x) for x in labels]
                if keys != sorted(keys):
                    self.notes.append(f"{self.tag}: article {article.label} paragraph {para.num}: items {labels}")
