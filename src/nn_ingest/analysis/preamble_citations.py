# ABOUTME: Extract Narodne novine legal citations from act preambles and Article 1.
# ABOUTME: Parses 'broj X/Y' tokens, infers relation kind from Croatian keywords, resolves to (year, issue).
from __future__ import annotations

import html as html_mod
import re
from dataclasses import dataclass
from html.parser import HTMLParser

import httpx

# Croatian keywords mapped to graph relation kinds. When several appear in the
# clause preceding a citation, the one closest to the citation wins (see _infer_kind).
_KIND_KEYWORDS: tuple[tuple[str, str], ...] = (
    ("izvan snage", "repeals"),
    ("stavlja se izvan", "repeals"),
    ("prestaje", "repeals"),
    ("ukida", "repeals"),
    ("izmjen", "amends"),
    ("dopun", "amends"),
    ("mijenja", "amends"),
    ("dopunjuje", "amends"),
    ("temelj", "based_on"),
    ("svezi", "cites"),
    ("skladu", "cites"),
    ("sukladno", "cites"),
    ("primjeni", "cites"),
)

# A citation anchor: 'Narodne novine', 'broj', or 'br.' Word boundaries keep this
# from matching the 'broj' inside administrative tokens like 'Urbroj'.
_ANCHOR = re.compile(r"\b(?:narodne\s+novine|broj|br\.)", re.IGNORECASE)
# A citation token: issue/year, e.g. 67/25, 134/13, 151/2022.
_TOKEN = re.compile(r"(\d{1,3})\s*/\s*(\d{2,4})")
_ARTICLE_2 = "Članak 2."
# Plausible publication span of the archive; tokens outside this are non-citations.
_LEGAL_YEARS = range(1990, 2027)
_KIND_PRIORITY = {"repeals": 4, "amends": 3, "based_on": 2, "cites": 1}
# Title formula marking the act as an amendment ('Pravilnik o izmjeni / o dopuni ...').
_AMENDMENT_ACT = re.compile(r"o\s+izmjen|o\s+dopun", re.IGNORECASE)
# 'U <doctype> ... (NN X/Y)' pattern of an Article-1 amendment target.
_DOCTYPE = re.compile(r"pravilniku|zakonu|uredbi|odluci|naredbi|statutu", re.IGNORECASE)


@dataclass(frozen=True)
class PreambleCitation:
    """A single NN citation recovered from an act's introductory matter."""

    year: int
    issue: int
    kind: str  # based_on | amends | repeals | cites
    raw: str
    context: str


def normalize_year(token: str) -> int:
    """Resolve a NN year token to four digits.

    Two-digit 00-30 map to 2000s, 31-99 to 1900s; four-digit tokens pass through.
    """
    value = int(token)
    if value < 100:
        return 2000 + value if value <= 30 else 1900 + value
    return value


class _Stripper(HTMLParser):
    """HTMLParser that flattens markup to plain text, dropping script/style."""

    def __init__(self) -> None:
        super().__init__()
        self._out: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ARG002
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag in ("p", "div", "br", "li", "tr", "h1", "h2", "h3"):
            self._out.append(" ")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._out.append(data)

    def result(self) -> str:
        return html_mod.unescape("".join(self._out))


def html_to_text(html_str: str) -> str:
    parser = _Stripper()
    parser.feed(html_str)
    return re.sub(r"\s+", " ", parser.result()).strip()


def head_region(text: str, self_issue_year: tuple[int, int] | None) -> str:
    """Return the act's introductory matter: preamble plus Article 1.

    Bounded from the act's own 'NN <issue>/<year>' marker up to 'Članak 2.', so
    amendment targets declared in Article 1 are included along with the preamble.
    """
    start = 0
    if self_issue_year is not None:
        year, issue = self_issue_year
        marker = re.search(rf"\bNN\s+{issue}\s*/\s*{year}\b", text)
        if marker:
            start = marker.start()
    end = text.find(_ARTICLE_2)
    return text[start:end].strip() if end > start else text[start : start + 3000].strip()


def _infer_clause_kind(text: str, pos: int, *, is_amendment: bool) -> str:
    """Classify a citation clause from the Croatian text preceding the anchor.

    Explicit keywords (temelj -> based_on, izmjen/dopun/mijenja -> amends, ...) win
    when present, so an entire citation list under one clause shares one kind. When no
    keyword is found and the act is itself an amendment, an Article-1 'U <doctype> ...
    (NN X/Y)' target is classified as amends.
    """
    before = text[max(0, pos - 140) : pos].lower()
    best_kind = "cites"
    best_end = -1
    for keyword, kind in _KIND_KEYWORDS:
        idx = before.rfind(keyword)
        if idx != -1 and idx + len(keyword) > best_end:
            best_end = idx + len(keyword)
            best_kind = kind
    if best_kind != "cites":
        return best_kind
    if is_amendment and _DOCTYPE.search(text[max(0, pos - 200) : pos].lower()):
        return "amends"
    return "cites"


def extract_citations(
    text: str,
    *,
    self_issue_year: tuple[int, int] | None = None,
) -> list[PreambleCitation]:
    """Extract NN citations from an act's introductory text.

    Citations appear in legal context only (after 'Narodne novine'/'broj'/'br.'),
    which filters out administrative fragments like 'Klasa: .../.../..' and 'Hz'.
    All tokens in one citation list inherit the clause's kind; duplicate (year, issue)
    references collapse to the highest-priority kind.
    """
    region = head_region(text, self_issue_year) if self_issue_year is not None else text
    is_amendment = bool(_AMENDMENT_ACT.search(region[:500]))
    by_target: dict[tuple[int, int], PreambleCitation] = {}

    for anchor in _ANCHOR.finditer(region):
        kind = _infer_clause_kind(region, anchor.start(), is_amendment=is_amendment)
        clause = region[anchor.end() : anchor.end() + 160]
        for match in _TOKEN.finditer(clause):
            issue_raw, year_raw = match.group(1), match.group(2)
            try:
                year = normalize_year(year_raw)
            except ValueError:
                continue
            issue = int(issue_raw)
            if not 1 <= issue <= 200 or year not in _LEGAL_YEARS:
                continue
            if self_issue_year is not None and (year, issue) == self_issue_year:
                continue
            key = (year, issue)
            existing = by_target.get(key)
            if existing is not None and _KIND_PRIORITY[existing.kind] >= _KIND_PRIORITY[kind]:
                continue
            context = re.sub(
                r"\s+", " ", region[max(0, anchor.start() - 60) : anchor.start()]
            ).strip()
            by_target[key] = PreambleCitation(
                year=year,
                issue=issue,
                kind=kind,
                raw=f"{issue_raw}/{year_raw}",
                context=context,
            )
    return list(by_target.values())


def extract_from_html(
    html_str: str,
    *,
    self_issue_year: tuple[int, int] | None = None,
) -> list[PreambleCitation]:
    """Strip markup and extract citations from an act's HTML embodiment."""
    return extract_citations(html_to_text(html_str), self_issue_year=self_issue_year)


def fetch_html(year: int, issue: int, act: int, *, client: httpx.Client | None = None) -> str:
    """Fetch an act's HTML embodiment, following the ELI -> /clanci/ redirect."""
    url = f"https://narodne-novine.nn.hr/eli/sluzbeni/{year}/{issue}/{act}/hrv/html"

    def _get(c: httpx.Client) -> str:
        response = c.get(url)
        response.raise_for_status()
        return response.text

    if client is None:
        with httpx.Client(
            follow_redirects=True,
            timeout=30.0,
            headers={"user-agent": "nn-ingest-research/1.0"},
        ) as own:
            return _get(own)
    return _get(client)
