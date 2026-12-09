"""The compiler: the regular instructions of an amending text become a record file.

The compiler reads each own article of the amending text as one line of instructions, from left to
right. A locator sets the place: the article, the paragraph, the item. An action makes the records.
Each instruction that the compiler reads becomes one line of "|" with its records under it. When the
compiler cannot read an instruction, the line of "|" stays alone and the block gets the line "manual".
So the draft is not final. The checks of provenance in records.py and the replay show the defects.

Usage: python3 compile.py SOURCE_FILE KIND OUTPUT_FILE [--header FILE]
    --header FILE    the lines "source", "title", "#" and "!" of this record file start the output
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field, replace

import records
import sources

NUMS = r"\d+(?:\.[a-z])?"
ROMAN = r"[IVXLC]+"
START_ALT = (
    r"U Zakonu o radu|U Zakonu|U [čČ]lanku|U [čČ]anku|U stavku|u stavku|U stavcima|u stavcima|U točki|u točki"
    r"|Iza [čČ]lanka|Iza stavka|iza stavka|Iza točk|iza točk|Iza podstavka|iza podstavka|U novom|Iznad [čČ]lanka"
    r"|iznad [čČ]lanka|Podnaslov|podnaslov|Naslov|naslov|Glav|Dosadašnj|dosadašnj|Stavak \d|stavak \d|Stavci \d"
    r"|stavci \d|Točka \d|točka \d|Točke \d|točke \d|Podstav|Naziv|naziv Glave|redni broj glave|Ovaj Zakon"
    r"|U naslovima|u naslovima|U cijelom|u cijelom|Prije riječi|Na kraju|na kraju|Dodaje se|Dodaju se"
)
SUBJECT = re.compile(r"(?:[Ss]tavak |[Ss]tavci |[Tt]očka |[Tt]očke |[čČ]lanak |Podnaslov|Podnaslovi|podnaslov"
                     r"|[Dd]osadašnj|Podstav|[Dd]odaje se |[Dd]odaju se )")
GLUE = re.compile(r"(?:koji glase|koji glasi|koja glasi|koje glasi|koje glase)")
NOTHING = re.compile(r"(?:Ovlašćuje se|Ovlašten je|Ovaj Zakon stupa|Ovaj Zakon se primjenjuje)")
RECOVERY = re.compile(r"(?:(?<=\] )|(?<=\. )|(?<=; ))(?:" + START_ALT + r")")


class ParseFail(Exception):
    pass


def need(condition: object) -> None:
    if not condition:
        raise ParseFail


class Reader:
    def __init__(self, text: str):
        self.text, self.pos = text, 0

    def space(self) -> None:
        while self.pos < len(self.text) and self.text[self.pos] == " ":
            self.pos += 1

    def take(self, pattern: str) -> re.Match | None:
        self.space()
        match = re.compile(pattern).match(self.text, self.pos)
        if match:
            self.pos = match.end()
        return match

    def ahead(self, pattern: str) -> bool:
        return bool(re.compile(pattern).match(self.text, self.pos))

    def rest(self) -> str:
        self.space()
        return self.text[self.pos:]


@dataclass
class Context:
    """The place of an action. The article, the paragraph, the item and the dash item carry over from
    the instruction before. The flags do not carry over."""

    article: str = ""
    paras: list[str] = field(default_factory=list)
    items: list[str] = field(default_factory=list)
    dashes: list[str] = field(default_factory=list)
    place: str = ""            # "", "title", "article_title", "chapter"
    glava: str = ""            # the Roman number of a chapter that no article of the context names
    after: str = ""            # "", "article", "para", "item", "dash"
    old: bool = False
    renamed: tuple[str, str] = ()   # the paragraph of the context gets this number before the action

    def para(self) -> str:
        """The paragraph of the context; an article with one paragraph has no number."""
        return self.paras[0] if self.paras else "1"

    def places(self) -> list[str]:
        if self.place == "title":
            return [f"title({self.article})"]
        if self.place == "section":
            return [f"section({self.article})"]
        if self.place == "chapter":
            return [f"chapter({self.article or '=' + self.glava})"]
        if self.items:
            return [f"{self.article}.{self.para()}.{item}" for item in self.items]
        if len(self.paras) > 1 and not self.dashes:
            return [f"{self.article}.{para}" for para in self.paras]
        out = self.article
        if self.paras:
            out += "." + self.paras[0]
        if self.dashes:
            return [f"{out}/-{dash}" for dash in self.dashes]
        return [out]

    def mark(self) -> str:
        return " old" if self.old else ""

    def whole_article(self) -> bool:
        return bool(self.article) and not (self.paras or self.items or self.dashes or self.after or self.place)


def qn(name: str) -> str:
    return "q" + str(name)


def expand(a: str, b: str) -> list[str]:
    return [str(n) for n in range(int(a), int(b) + 1)]


def later(ctx: Context, out: list[str]) -> None:
    """The record that a locator of the form "stavku 3. koji postaje stavak 2." asks for. It comes
    after the action, because the action names the paragraph by its old number."""
    if ctx.renamed:
        out.append(f"{ctx.article} renumber old {ctx.renamed[0]} -> {ctx.renamed[1]}")
        ctx.paras, ctx.renamed = [ctx.renamed[1]] + ctx.paras[1:], ()
        ctx.old = False


def put(ctx: Context, out: list[str], body: str) -> None:
    """One record for each place of the context."""
    head, space, rest = body.partition(" ")
    out.extend(f"{place} {head}{ctx.mark()}{space}{rest}" for place in ctx.places())
    later(ctx, out)


def span(ctx: Context) -> str:
    places = ctx.places()
    return f"{places[0]}..{places[-1].rsplit('.', 1)[-1]}" if len(places) > 1 else places[0]


LIST = r"(?P<list>\d+(?:\.[a-z])?\.(?:,? \d+(?:\.[a-z])?\.)*(?: i \d+(?:\.[a-z])?\.)?)"
LOCATORS = [
    (r"U Zakonu o radu \(\[q\d+\],? br\. [^)]*\)", None),
    (r"[Pp]odnaslov iznad [čČ]lanka (?P<a>" + NUMS + r")\. i (?:u )?(?:[čČ]lank[aue]|[čČ]lanak) (?P=a)\.?", "article_with_title"),
    (r"[Pp]odnaslov iznad [čČ]lanka (?P<a>" + NUMS + r")\.?", "title"),
    (r"(?:[Uu] )?[Pp]odnaslovu iznad [čČ]lanka (?P<a>" + NUMS + r")\.?", "title"),
    (r"(?:[Uu] )?[Nn]aslovu iznad [čČ]lanka (?P<a>" + NUMS + r")\.?", "section"),
    (r"Iznad [čČ]lanka (?P<a>" + NUMS + r")\.?", "article"),
    (r"Iza [čČ]lanka (?P<a>" + NUMS + r")\.?", "after_article"),
    (r"[čČ]lanak (?P<a>" + NUMS + r")\.?", "article"),
    (r"[Uu] [čČ]lanku (?P<a>" + NUMS + r")\.?", "article"),
    (r"[Uu] [čČ]anku (?P<a>\d+)\.", "article"),
    (r"U dosadašnjem stavku (?P<p>\d+)\. koji postaje stavak (?P<n>\d+)\.", "old_para"),
    (r"[Ii]za (?:novog )?stavka (?P<p>\d+)\.", "after_para"),
    (r"(?:[Uu] )?[Ss]tavku (?P<p>\d+)\. koji postaje stavak (?P<n>\d+)\.", "renamed_para"),
    (r"(?:[Uu] )?[Ss]tav(?:ku|cima|ci) " + LIST, "paras"),
    (r"[Ss]tavc[ai] (?P<p>\d+)\. do (?P<r>\d+)\.", "paras"),
    (r"[Ss]tavak (?P<p>\d+)\.", "para"),
    (r"Iza točk[aieu]? (?P<t>" + NUMS + r")\.", "after_item"),
    (r"(?:[Uu] )?točk[aieu] (?P<list>\d+(?:\.[a-z])?\.(?:,? \d+(?:\.[a-z])?\.)*(?: i \d+(?:\.[a-z])?\.)?)", "items"),
    (r"[Tt]očk[aieu] (?P<t>" + NUMS + r")\.?", "item"),
    (r"[Aa]linej[aieu] (?P<d>\d+)\.", "dash"),
    (r"[Ii]za podstavka (?P<d>\d+)\.", "after_dash"),
    (r"(?:[Uu] )?podstavku (?P<d>\d+)\. i (?P<e>\d+)\.", "dashes"),
    (r"(?:[Uu] )?podstavku (?P<d>\d+)\.", "dash"),
    (r"u uvodnoj rečenici", None),
    (r"u zagradi", None),
    (r"u [^.]*? retku", None),
    (r"(?:[Nn]aziv [Gg]lave (?P<g>" + ROMAN + r")\.|[Rr]edni broj glave)", "chapter"),
    (r"Glave (?P<g>" + ROMAN + r")\.", "chapter"),
]
WITH_NUMBER = {"after_para", "paras", "para", "after_item", "items", "item", "dash", "after_dash", "dashes"}


def locate(reader: Reader, ctx: Context) -> bool:
    """Read one locator at the cursor. Return False when the cursor is not at a locator."""
    if ctx.after:
        return False
    for pattern, kind in LOCATORS:
        pos = reader.pos
        match = reader.take(pattern)
        if not match:
            continue
        if kind in WITH_NUMBER and reader.ahead(GLUE.pattern):
            reader.pos = pos
            continue
        g = match.groupdict()
        if kind in ("article", "after_article"):
            ctx.__init__(article=g["a"], after="article" if kind == "after_article" else "")
            ctx.glava = ""
        elif kind == "article_with_title":
            ctx.__init__(article=g["a"], place="article_title")
        elif kind == "title":
            ctx.__init__(article=g["a"], place="title")
        elif kind == "section":
            ctx.__init__(article=g["a"], place="section")
        elif kind == "chapter":
            ctx.place, ctx.after, ctx.glava = "chapter", "", g.get("g") or ""
        elif kind in ("para", "after_para", "paras", "old_para", "renamed_para"):
            ctx.paras = re.findall(r"\d+(?:\.[a-z])?", g["list"]) if kind == "paras" else [g["p"]]
            ctx.items, ctx.dashes, ctx.place, ctx.after = [], [], "", ""
            ctx.old, ctx.renamed = kind in ("old_para", "renamed_para"), (g["p"], g["n"]) if kind in ("old_para", "renamed_para") else ()
            if kind == "after_para":
                ctx.after = "para"
        elif kind in ("item", "after_item", "items"):
            ctx.items = re.findall(r"\d+(?:\.[a-z])?", g["t"] if kind != "items" else g["list"])
            ctx.dashes, ctx.place, ctx.old, ctx.renamed = [], "", False, ()
            ctx.after = "item" if kind == "after_item" else ""
        elif kind in ("dash", "dashes"):
            ctx.dashes, ctx.after, ctx.old, ctx.renamed = [g[key] for key in ("d", "e") if g.get(key)], "", False, ()
        elif kind == "after_dash":
            ctx.dashes, ctx.after, ctx.old, ctx.renamed = [g["d"]], "dash", False, ()
        return True
    return False


VERB = r"(?:zamjenjuju se|zamjenjuje se|zamjenjuju|zamjenjuje|supstituiraju se|supstituirana je|zamijenjena je)"
CASE = r"(?:riječima|rječima|riječju|rječju|rijecima|riječi|riječ|brojkama|brojkom|brojem|slovima|slovom|nazivom|tekstom|izrazom)"
ZAMJENA = VERB + r"\s*(?:" + CASE + r")?\s*:\s*"
ZAMJENA_BARE = r"(?:" + VERB + r")?\s*" + CASE + r"\s*:\s*"
ACTIONS: list[tuple[str, object]] = []
TAILS: list[tuple[str, object]] = []


def action(*patterns: str):
    def wrap(function):
        for pattern in patterns:
            ACTIONS.append((pattern, function))
        return function
    return wrap


def tail_pattern(pattern: str):
    def wrap(function):
        TAILS.append((pattern, function))
        return function
    return wrap


@tail_pattern(r", a (?:riječi|riječ|brojka|slovo):?\s*\[q(?P<a>\d+)\],?\s*(?:" + VERB + r")?\s*(?:" + CASE + r")?\s*:\s*\[q(?P<b>\d+)\]")
def _(reader, ctx, m, out):
    put(ctx, out, f"replace {qn(m.group('a'))} with {qn(m.group('b'))}")


@tail_pattern(r", a iza (?:riječi|brojke|broja):\s*\[q(?P<a>\d+)\] dodaju se riječi:\s*\[q(?P<b>\d+)\]")
def _(reader, ctx, m, out):
    put(ctx, out, f"after {qn(m.group('a'))} : +{qn(m.group('b'))}")


@tail_pattern(r", a (?:(?:riječi|riječ|slovo):\s*)?\[q(?P<a>\d+)\]\s*briš[uje] se")
def _(reader, ctx, m, out):
    put(ctx, out, f"delete {qn(m.group('a'))}")


@tail_pattern(r", a (?:(?:na kraju (?:teksta|rečenice) )?(?:briše se točk[ae]|umjesto točke stavlja se zarez|točka se zamjenjuje zarezom)"
              r" i dodaju (?:se )?riječi):\s*\[q(?P<a>\d+)\]")
def _(reader, ctx, m, out):
    put(ctx, out, f'end : -"." +"," +{qn(m.group("a"))}')


@tail_pattern(r", a (?:u )?(?:podnaslovu|naslovu) iznad [čČ]lanka (?P<x>" + NUMS + r")\. rije[či]:\s*\[q(?P<a>\d+)\]\s*" + ZAMJENA + r"\[q(?P<b>\d+)\]")
def _(reader, ctx, m, out):
    out.append(f"title({m.group('x')}) replace {qn(m.group('a'))} with {qn(m.group('b'))}")


def tail(reader: Reader, ctx: Context, out: list[str]) -> None:
    """More changes in the same sentence, after ", a"."""
    while True:
        for pattern, function in TAILS:
            match = reader.take(pattern)
            if match:
                function(reader, ctx, match, out)
                break
        else:
            return


@action(r"Podnaslov iznad [čČ]lanka (?P<a>" + NUMS + r")\. i [čČ]lanak (?P=a)\. mijenjaju se i glase:\s*\[q(?P<new>\d+)\]",
        r"Podnaslov i [čČ]lanak (?P<a>" + NUMS + r")\. mijenjaju se i glase:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    ctx.__init__(article=m.group("a"))
    out.append(f"{m.group('a')} = {qn(m.group('new'))} title")


@action(r"[Pp]odnaslov iznad [čČ]lanka (?P<a>" + NUMS + r")\. (?:se mijenja|mijenja se) i glasi:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    ctx.__init__(article=m.group("a"))
    out.append(f"title({m.group('a')}) = {qn(m.group('new'))}")


@action(r"Podnaslov iznad [čČ]lanka (?P<a>" + NUMS + r")\. i [čČ]lanak (?P=a)\. brišu se",
        r"Podnaslov i [čČ]lanak (?P<a>" + NUMS + r")\. brišu se")
def _(reader, ctx, m, out):
    out.append(f"{m.group('a')} delete")


@action(r"Podnaslovi iznad [čČ]lanka i [čČ]lanci (?P<a>" + NUMS + r")\. do (?P<b>" + NUMS + r")\. brišu se")
def _(reader, ctx, m, out):
    out.append(f"{m.group('a')}..{m.group('b')} delete")


@action(r"Podnaslovi iznad [čČ]lanka i [čČ]lanci (?P<a>\d+)\. i (?P<b>\d+)\. brišu se")
def _(reader, ctx, m, out):
    out.extend([f"title({m.group('a')}) delete", f"{m.group('a')} delete", f"{m.group('b')} delete"])


@action(r"[čČ]lanak (?P<a>" + NUMS + r")\. briše se")
def _(reader, ctx, m, out):
    out.append(f"{m.group('a')} delete")


@action(r"[čČ]lanak (?P<a>" + NUMS + r")\. (?:se mijenja|mijenja se) i glasi:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    ctx.__init__(article=m.group("a"))
    out.append(f"{m.group('a')} = {qn(m.group('new'))}")


@action(r"Glava:\s*\[q\d+\], podnaslov:\s*\[q\d+\] i [čČ]lanak (?P<a>" + NUMS + r")\. brišu se")
def _(reader, ctx, m, out):
    out.extend([f"chapter({m.group('a')}) delete", f"title({m.group('a')}) delete", f"{m.group('a')} delete"])


@action(r"naslov:\s*\[q(?P<a>\d+)\] briše se")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    out.append(f"section({ctx.article}) delete")


@action(r"[Ss]tavak (?P<p>\d+)\. (?:se mijenja|mijenja se) i glasi:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.append(f"{ctx.article}.{m.group('p')} = {qn(m.group('new'))}")


@action(r"[Ss]tavak (?P<p>\d+)\. koji postaje stavak (?P<n>\d+)\. (?:se mijenja|mijenja se) i glasi:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.append(f"{ctx.article}.{m.group('p')} = old {qn(m.group('new'))}")
    out.append(f"{ctx.article} renumber old {m.group('p')} -> {m.group('n')}")
    ctx.paras, ctx.old = [m.group("n")], False


@action(r"[Ss]tavci (?P<a>\d+)\. (?:i|do) (?P<b>\d+)\. (?:se mijenjaju|mijenjaju se) i glase:\s*\[q(?P<new>\d+)\]",
        r"[Ss]tavak (?P<a>\d+)\. i (?P<b>\d+)\. (?:se mijenjaju|mijenjaju se) i glase:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.append(f"{ctx.article}.{m.group('a')}..{m.group('b')} = {qn(m.group('new'))}")


@action(r"[Tt]očka (?P<t>" + NUMS + r")\. (?:se mijenja|mijenja se) i glasi:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and len(ctx.paras) == 1)
    out.append(f"{ctx.article}.{ctx.paras[0]}.{m.group('t')} = {qn(m.group('new'))}")


@action(r"[Ss]tavak (?P<p>\d+)\. briše se")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.append(f"{ctx.article}.{m.group('p')} delete")


@action(r"[Ss]tavci (?P<a>\d+)\. do (?P<b>\d+)\. brišu se")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.append(f"{ctx.article}.{m.group('a')}..{m.group('b')} delete")


@action(r"[Ss]tavci (?P<a>\d+)\. i (?P<b>\d+)\. brišu se")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.extend(f"{ctx.article}.{m.group(k)} delete" for k in "ab")


@action(r"[Tt]očke (?P<a>\d+)\. do (?P<b>\d+)\. brišu se")
def _(reader, ctx, m, out):
    need(ctx.article and len(ctx.paras) == 1)
    out.append(f"{ctx.article}.{ctx.paras[0]}.{m.group('a')}..{m.group('b')} delete")


@action(r"[Tt]očke (?P<a>\d+)\., (?P<b>\d+)\. (?:i (?P<c>\d+)\. )?brišu se")
def _(reader, ctx, m, out):
    need(ctx.article and len(ctx.paras) == 1)
    out.extend(f"{ctx.article}.{ctx.paras[0]}.{m.group(k)} delete" for k in "abc" if m.group(k))


@action(r"[Tt]očka (?P<t>" + NUMS + r")\. briše se")
def _(reader, ctx, m, out):
    need(ctx.article and len(ctx.paras) == 1)
    out.append(f"{ctx.article}.{ctx.paras[0]}.{m.group('t')} delete")


@action(r"Dosadašnj[ai] stavak (?P<a>\d+)\. (?:koji postaje stavak (?P<n>\d+)\. )?(?:se mijenja|mijenja se) i glasi:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.append(f"{ctx.article}.{m.group('a')} = old {qn(m.group('new'))}")
    if m.group("n"):
        out.append(f"{ctx.article} renumber old {m.group('a')} -> {m.group('n')}")
    ctx.paras, ctx.old = [m.group("n") or m.group("a")], False


@action(r"Dosadašnj[ai] stavci (?P<a>\d+)\. i (?P<b>\d+)\. postaju stavci (?P<c>\d+)\. i (?P<d>\d+)\.")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.append(f"{ctx.article} renumber old {m.group('a')}, {m.group('b')} -> {m.group('c')}, {m.group('d')}")


@action(r"(?:Dosadašnji stavci|[Ss]tavci) (?P<a>\d+)\. do (?P<b>\d+)\. postaju stavci (?P<c>\d+)\. do (?P<d>\d+)\.")
def _(reader, ctx, m, out):
    need(ctx.article)
    olds, news = expand(m.group("a"), m.group("b")), expand(m.group("c"), m.group("d"))
    old_mark = " old" if m.group(0).startswith("Dosadašnji") else ""
    out.append(f"{ctx.article} renumber{old_mark} {', '.join(olds)} -> {', '.join(news)}")


@action(r"Dosadašnj[ai] stavak (?P<a>\d+)\. postaje stavak (?P<b>\d+)\.")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.append(f"{ctx.article} renumber old {m.group('a')} -> {m.group('b')}")


@action(r"Dosadašnj[ai] stavak (?P<a>\d+)\. briše se")
def _(reader, ctx, m, out):
    need(ctx.article)
    out.append(f"{ctx.article}.{m.group('a')} delete old")


@action(r"Dosadašnja točka (?P<a>\d+)\. postaje točk[uja] (?P<b>\d+)\.")
def _(reader, ctx, m, out):
    need(ctx.article and len(ctx.paras) == 1)
    out.append(f"{ctx.article}.{ctx.paras[0]} relabel old {m.group('a')} -> {m.group('b')}")


@action(r"(?:Dosadašnj[ai] )?[Pp]odstavc[ei] \d+\. (?:i|do) \d+\. postaju podstavc[ei] \d+\. (?:i|do) \d+\.")
def _(reader, ctx, m, out):
    out.append("skip the items with a dash have no number in the text of the act, so the new order needs no record")


@action(r"[Dd]odaje se (?:novi )?stavak (?P<a>\d+)\. koji glasi\.?:?\s*\[q(?P<new>\d+)\]")
@action(r"[Dd]odaju se (?:novi )?stavci (?P<a>\d+)\. do (?P<b>\d+)\. koji glase:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and not (ctx.after or ctx.place))
    out.append(f"{ctx.article} insert_para_after {int(m.group('a')) - 1} = {qn(m.group('new'))}")


@action(r"dodaje se podnaslov:\s*\[q(?P<title>\d+)\]\s*i (?:novi )?[čČ]lanak [\da-z.]+ koji glasi:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.after == "article")
    out.append(f"{ctx.article} insert_article_after = {qn(m.group('new'))} title {qn(m.group('title'))}")


@action(r"dodaje se (?:nov[uai] )?Glav[aue] " + ROMAN + r"\.,? ?(?:s ?)?(?:podnaslov[ei]|naslov[ei]) i [čČ]lanc[ei] [\da-z., ]+ koji glase:\s*\[q(?P<new>\d+)\]",
        r"dodaju se (?:podnaslovi i )?[čČ]lanci [\da-z., ]+ koji glase:\s*\[q(?P<new>\d+)\]",
        r"dodaje se (?:novi )?[čČ]lanak [\da-z.]+ koji glasi:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.after == "article")
    out.append(f"{ctx.article} insert_article_after = {qn(m.group('new'))}")


@action(r"dodaju se (?:novi )?stavci [\d., i]+ koji glase:\s*\[q(?P<new>\d+)\]",
        r"dodaje se (?:novi )?stavak(?: [\da-z.]+)? koji glasi\.?:?\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.after == "para")
    out.append(f"{ctx.article} insert_para_after {ctx.paras[0]} = {qn(m.group('new'))}")


@action(r"dodaje se (?:nova )?točka [\da-z.]+ koja glasi:\s*\[q(?P<new>\d+)\]",
        r"dodaju se (?:nove )?točke [\da-z., ]+ koje glase:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.after == "item" and len(ctx.items) == 1)
    out.append(f"{ctx.article}.{ctx.para()}.{ctx.items[0]} insert_item_after = {qn(m.group('new'))}")


@action(r"dodaje se (?:novi )?podstavak(?: [\da-z.]+)? koji glasi:\s*\[q(?P<new>\d+)\]",
        r"dodaju se (?:novi )?podstavci [\d. i]+ koji glase:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.after == "dash")
    out.append(f"{ctx.article}.{ctx.para()}/-{ctx.dashes[0]} insert_dash_after = {qn(m.group('new'))}")


@action(r":\s*\[q(?P<x>\d+)\] zamjenjuje se rednim brojem:\s*\[q(?P<y>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.place == "chapter")
    out.append(f"chapter({ctx.article or '=' + ctx.glava}) replace {qn(m.group('x'))} with {qn(m.group('y'))}")


@action(r"(?:se mijenja|mijenja se) i glasi:\s*\[q(?P<new>\d+)\]", r"(?:se mijenjaju|mijenjaju se) i glase:\s*\[q(?P<new>\d+)\]",
        r"(?:glasi|glase):\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need((ctx.article or ctx.place == "chapter") and not ctx.after and not ctx.dashes)
    if ctx.place == "article_title":
        out.append(f"{ctx.article} = {qn(m.group('new'))} title")
    else:
        out.append(f"{span(ctx)} ={ctx.mark()} {qn(m.group('new'))}")
    later(ctx, out)


@action(r"(?:na kraju (?:teksta|rečenice) )?(?:umjesto točke stavlja se zarez|točka se zamjenjuje zarezom|briše se točk[ae])"
        r" i dodaju (?:se )?riječi:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'end : -"." +"," +{qn(m.group("new"))}')


@action(r"na kraju (?:teksta|rečenice) dodaje se rečenica(?: koja glasi)?:\s*\[q(?P<new>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f"end : +{qn(m.group('new'))}")


def micro_code(word: str) -> str:
    if "zarez" in word:
        return '+","' if "stavlja" in word or "dodaje" in word else '-","'
    if "dvotočk" in word or "dvotačk" in word:
        return '+":"' if "stavlja" in word or "dodaje" in word else '-":"'
    return '-"."' if "briše" in word else '+"."'


MICRO = r"(?P<micro>stavlja se zarez|dodaje se zarez|briše se zarez|briše se točku|briše se točka|briše se točke|dodaje se dvotačka|stavlja se dvotačka|briše se dvotočka)"
ADD = r"(?:i dodaju (?:se )?riječi|i dodaje riječ)"
ANCHOR = r"(?:iza|nakon) (?:riječi|brojke|broja|slova):\s*\[q(?P<a>\d+)\]"


@action(ANCHOR + r" umjesto zareza stavlja se točk[uja],? a (?:ostatak rečenice|ostali tekst) briše se")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after {qn(m.group("a"))} : -"," +"." cut_rest')


@action(ANCHOR + r" zarez se zamjenjuje točkom")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after {qn(m.group("a"))} : -"," +"."')


@action(ANCHOR + r" stavlja se zarez, a riječi:\s*\[q(?P<b>\d+)\] brišu se")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after {qn(m.group("a"))} : +","')
    put(ctx, out, f"delete {qn(m.group('b'))}")


@action(ANCHOR + r" zarez i riječi:\s*\[q(?P<b>\d+)\] brišu se")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after {qn(m.group("a"))} : -","')
    put(ctx, out, f"delete {qn(m.group('b'))}")


@action(ANCHOR + r",? (?P<micro>briše se točka|briše se točku|stavlja se zarez) i dodaju (?:se )?riječi:\s*\[q(?P<b>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after {qn(m.group("a"))} : {micro_code(m.group("micro"))} +{qn(m.group("b"))}')


@action(ANCHOR + r" " + MICRO + r" " + ADD + r":\s*\[q(?P<b>\d+)\]")
@action(ANCHOR + r" " + MICRO + r" i riječi:\s*\[q(?P<b>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after {qn(m.group("a"))} : {micro_code(m.group("micro"))} +{qn(m.group("b"))}')
    tail(reader, ctx, out)


@action(ANCHOR + r" " + MICRO)
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after {qn(m.group("a"))} : {micro_code(m.group("micro"))}')
    tail(reader, ctx, out)


@action(ANCHOR + r" (?:u zagradi )?dodaju se riječi:\s*\[q(?P<b>\d+)\]")
@action(ANCHOR + r" (?:u zagradi )?dodaje se riječ:\s*\[q(?P<b>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after {qn(m.group("a"))} : +{qn(m.group("b"))}')
    tail(reader, ctx, out)


@action(r"iza otvorene zagrade dodaju se riječi:\s*\[q(?P<b>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after "(" : +{qn(m.group("b"))}')


@action(r"iza zareza dodaju se riječi:\s*\[q(?P<b>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f'after "," : +{qn(m.group("b"))}')


@action(r"(?:riječi|riječ|brojka|brojke|brojevi|slovo|slova|rečenic[aue]|točk[aeu]|zarez|dvojbod|dvotočka|tekst|"
        r"dio rečenice|naziv|podatak|podatke|dalje|odatle):\s*\[q(?P<a>\d+)\]\s*(?:brišu se|briše se|treba brisati|se brišu|se briše)")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f"delete {qn(m.group('a'))}")
    tail(reader, ctx, out)


@action(r"(?:riječi|riječ|brojke|brojka|brojkom|brojem|brojevi|slova|slovo|naziva|oznake|točke|točka|nadatka|skraćenice|broja|"
        r"znamenke|dijela rečenice|datum[aue]?|izraz[aue]?|riječju|godine|broj):\s*"
        r"(?:u zagradi |u uvodnoj rečenici |poslije riječi )?\[q(?P<a>\d+)\],?\s*(?:u zagradi |u uvodnoj rečenici )?" + ZAMJENA + r"\[q(?P<b>\d+)\]")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, f"replace {qn(m.group('a'))} with {qn(m.group('b'))}")
    tail(reader, ctx, out)


@action(r"brišu se")
@action(r"briše se")
def _(reader, ctx, m, out):
    need(ctx.article and not ctx.after)
    put(ctx, out, "delete")


def act(reader: Reader, ctx: Context, out: list[str]) -> bool:
    """Read one action at the cursor. On a failure the cursor and the list are as before."""
    for pattern, function in ACTIONS:
        end, count = reader.pos, len(out)
        match = reader.take(pattern)
        if not match:
            continue
        try:
            function(reader, ctx, match, out)
        except ParseFail:
            del out[count:]
            reader.pos = end
            continue
        reader.take(r"\.")
        return True
    return False


def read_instruction(reader: Reader, ctx: Context, out: list[str]) -> None:
    """The instruction at the cursor: its subject first, or its locators and then its action."""
    ctx.after, ctx.old, ctx.place, ctx.renamed = "", False, "", ()
    if reader.ahead(SUBJECT.pattern):
        fresh = replace(ctx, items=[], dashes=[], after="", old=False, place="", renamed=())
        if act(reader, fresh, out):
            fresh.items, fresh.dashes, fresh.after, fresh.old, fresh.place, fresh.renamed = [], [], "", False, "", ()
            ctx.__dict__.update(fresh.__dict__)
            return
    start, count = reader.pos, len(out)
    while locate(reader, ctx):
        pass
    if act(reader, ctx, out):
        return
    del out[count:]
    reader.pos = start
    raise ParseFail


def compile_unit(unit: sources.Unit) -> tuple[list[tuple[str, list[str]]], list[str]]:
    """The block of one own article: for each instruction its text and its records; then the
    instructions that the compiler cannot read."""
    skel = records.skeleton(unit)[0]
    reader, ctx, out, missed, start = Reader(skel), Context(), [], [], 0
    while skel[start:].strip():
        reader.pos = start
        reader.take(r"[.,;]? ?(?:a |te |i )?")
        if not reader.rest():
            break
        batch = []
        try:
            read_instruction(reader, ctx, batch)
        except ParseFail:
            stop = RECOVERY.search(skel, reader.pos + 1)
            stop = stop.start() if stop else len(skel)
            text = skel[start:stop].strip(" ,")
            missed.append(text)
            out.append((text, []))
            start = stop
            continue
        out.append((skel[start:reader.pos].strip(" ,"), batch))
        start = reader.pos
    return out, missed


def compile_file(path: str, kind: str, repairs: list[tuple[str, str, str]], header: list[str]) -> tuple[list[str], int, int]:
    units = sources.load(path, kind, repairs)
    lines, missed_total, units_missed = list(header), 0, 0
    for unit in units:
        found, missed = compile_unit(unit)
        missed_total += len(missed)
        units_missed += bool(missed)
        lines.append(f"@{unit.number}")
        if len(found) == 1 and NOTHING.match(found[0][0]) and not found[0][1]:
            lines.append("nothing the own article gives authority or sets the day of entry into force (write the reason)")
        else:
            for text, records_ in found:
                lines.append(f"| {text}")
                lines.extend(records_)
            if missed:
                lines.append("manual the compiler cannot read the instructions above that have no record")
        lines.append("")
    return lines, missed_total, units_missed


def main() -> int:
    args = sys.argv[1:]
    header, repairs, index = [], [], 3
    while index < len(args):
        if args[index] != "--header":
            raise SystemExit(__doc__)
        for line in open(args[index + 1], encoding="utf-8").read().split("\n"):
            stripped = line.strip()
            if stripped.startswith(("source ", "title ", "#", "! ")):
                header.append(stripped)
                if stripped.startswith("! "):
                    tokens = records.tokenize(stripped[2:], "header")
                    repairs.append((records.literal(tokens[0]), records.literal(tokens[2]), "header"))
        index += 2
    lines, missed, units_missed = compile_file(args[0], args[1], repairs, header)
    open(args[2], "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"instructions that the compiler cannot read: {missed} in {units_missed} own articles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
