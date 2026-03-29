from __future__ import annotations

import csv
import html
import io
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

from nn_ingest.domain.normalization import canonicalize_document_type_label, normalize_act_metadata
from nn_ingest.domain.models import ActEmbodiment, ActIdentifier, ActMetadata, GazettePart
from nn_ingest.domain.ports import GazetteCatalog
from nn_ingest.infrastructure.legacy_issuer_resolver import HISTORICAL_ISSUER_ALIASES, normalize_issuer_text
from nn_ingest.infrastructure.nn_api import NnApiError, _parse_croatian_date
from nn_ingest.infrastructure.rate_limit import SharedRateLimiter


@dataclass(frozen=True, slots=True)
class LegacyIndexRow:
    part: GazettePart
    year: int
    issue_number: int
    act_number: str
    title: str
    document_type: str | None
    issuer: str | None
    eli: str


class LegacySearchCatalog(GazetteCatalog):
    def __init__(
        self,
        base_url: str = "https://narodne-novine.nn.hr",
        timeout_seconds: float = 30.0,
        requests_per_second: float = 3.0,
        max_retries: int = 4,
        rate_limiter: SharedRateLimiter | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self._base_url,
            timeout=timeout_seconds,
            headers={
                "User-Agent": "nn-ingest/0.1 (+https://narodne-novine.nn.hr)",
                "Accept": "text/html, text/csv, */*",
            },
            http2=False,
            follow_redirects=True,
        )
        self._max_retries = max_retries
        self._rate_limiter = rate_limiter or SharedRateLimiter(requests_per_second=requests_per_second)
        self._years_cache: list[int] | None = None
        self._year_index_cache: dict[tuple[str, int], list[LegacyIndexRow]] = {}
        self._html_cache: dict[str, str] = {}
        self._issue_search_cache: dict[tuple[str, int, int], str] = {}

    def __enter__(self) -> "LegacySearchCatalog":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def list_years(self) -> list[int]:
        if self._years_cache is not None:
            return self._years_cache
        html_text = self._request("GET", "/search.aspx").text
        years = sorted({int(value) for value in re.findall(r"\b(19\d{2}|20\d{2})\b", html_text)})
        self._years_cache = years
        return years

    def list_editions(self, part: GazettePart, year: int) -> list[int]:
        rows = self._load_year_index(part=part, year=year)
        return sorted({row.issue_number for row in rows})

    def list_acts(self, part: GazettePart, year: int, issue_number: int) -> list[str]:
        rows = self._load_year_index(part=part, year=year)
        return [
            row.act_number
            for row in rows
            if row.issue_number == issue_number
        ]

    def get_act_metadata(
        self,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
    ) -> ActMetadata:
        rows = self._load_year_index(part=part, year=year)
        match = next(
            (
                row
                for row in rows
                if row.issue_number == issue_number and row.act_number == act_number
            ),
            None,
        )
        if match is None:
            raise NnApiError(f"Legacy index row not found for {part.value} {year}/{issue_number}/{act_number}")

        html_url = f"{match.eli}/hrv/html"
        try:
            article_html = self._fetch_html(html_url)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 404:
                raise
            html_url = self._resolve_article_url_from_issue_search(
                part=part,
                year=year,
                issue_number=issue_number,
                act_number=act_number,
                title=match.title,
            )
            article_html = self._fetch_html(html_url)
        publication_date = self._extract_publication_date(article_html)
        document_date = self._extract_document_date(article_html, publication_date=publication_date)
        title = self._extract_article_title(article_html) or match.title
        passed_by = self._map_issuer_to_iri(match.issuer)
        document_type_iri = self._document_type_iri(match.document_type)
        embodiments = self._extract_embodiments(html_url=html_url, eli=match.eli, article_html=article_html)
        pdf_url = next((item.iri for item in embodiments if item.media_type == "http://www.iana.org/assignments/media-types/application/pdf"), None)

        return normalize_act_metadata(
            ActMetadata(
                identifier=ActIdentifier(
                    part=part,
                    year=year,
                    issue_number=issue_number,
                    act_number=act_number,
                ),
                eli=match.eli,
                title=title,
                document_type_iri=document_type_iri,
                passed_by_iri=passed_by,
                publication_date=publication_date,
                document_date=document_date,
                pdf_url=pdf_url,
                embodiments=tuple(embodiments),
                raw_jsonld=(),
            )
        )

    def fetch_year_index(self, year: int, file_format: str) -> bytes:
        if file_format not in {"csv", "xlsx"}:
            raise ValueError("file_format must be either 'csv' or 'xlsx'")
        response = self._request(
            "GET",
            "/get_index_file.aspx",
            params={"year": year, "type": file_format},
        )
        return response.content

    def _load_year_index(self, *, part: GazettePart, year: int) -> list[LegacyIndexRow]:
        cache_key = (part.value, year)
        if cache_key in self._year_index_cache:
            return self._year_index_cache[cache_key]

        content = self.fetch_year_index(year=year, file_format="csv").decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(content), delimiter="\t")
        rows: list[LegacyIndexRow] = []
        for row in reader:
            issue_value = row.get("Izdanje", "")
            issue_number = _parse_issue_number(issue_value)
            act_number = (row.get("Broj dokumenta") or "").strip()
            eli = (row.get("Poveznica") or "").strip()
            if issue_number is None or not act_number or not eli:
                continue
            entry_part = _part_from_eli(eli)
            if entry_part != part:
                continue
            rows.append(
                LegacyIndexRow(
                    part=part,
                    year=year,
                    issue_number=issue_number,
                    act_number=act_number,
                    title=(row.get("Naziv dokumenta") or "").strip(),
                    document_type=(row.get("Vrsta dokumenta") or "").strip() or None,
                    issuer=(row.get("Donositelj dokumenta") or "").strip() or None,
                    eli=eli,
                )
            )
        if not rows:
            raise NnApiError(f"No legacy index rows found for {part.value} {year}")
        rows.sort(key=_legacy_index_sort_key)
        self._year_index_cache[cache_key] = rows
        return rows

    def _fetch_html(self, url: str) -> str:
        if url not in self._html_cache:
            self._html_cache[url] = self._request("GET", url).text
        return self._html_cache[url]

    def _resolve_article_url_from_issue_search(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
        title: str,
    ) -> str:
        search_html = self._fetch_issue_search_html(part=part, year=year, issue_number=issue_number)
        candidates = list(_iter_search_results(search_html))
        normalized_title = _normalize_search_text(title)
        for candidate in candidates:
            if candidate.act_number == act_number:
                return _absolute_url(self._base_url, candidate.href)
        for candidate in candidates:
            if normalized_title and candidate.title == normalized_title:
                return _absolute_url(self._base_url, candidate.href)
        raise NnApiError(
            f"Legacy article fallback not found for {part.value} {year}/{issue_number}/{act_number}"
        )

    def _fetch_issue_search_html(self, *, part: GazettePart, year: int, issue_number: int) -> str:
        cache_key = (part.value, year, issue_number)
        if cache_key not in self._issue_search_cache:
            category = _search_category(part)
            response = self._request(
                "GET",
                "/search.aspx",
                params={
                    "sortiraj": 4,
                    "kategorija": category,
                    "godina": year,
                    "broj": issue_number,
                    "rpp": 200,
                    "qtype": 1,
                    "pretraga": "da",
                },
            )
            self._issue_search_cache[cache_key] = response.text
        return self._issue_search_cache[cache_key]

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            self._rate_limiter.wait()
            try:
                response = self._client.request(method, path, **kwargs)
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt >= self._max_retries:
                    raise
                time.sleep(0.5 * (attempt + 1))
                continue

            if response.status_code in {429, 500, 502, 503, 504}:
                if attempt >= self._max_retries:
                    response.raise_for_status()
                retry_after = response.headers.get("Retry-After")
                sleep_for = float(retry_after) if retry_after and retry_after.isdigit() else 0.5 * (attempt + 1)
                time.sleep(sleep_for)
                continue

            response.raise_for_status()
            return response

        if last_error:
            raise last_error
        raise NnApiError(f"Unable to complete request {method} {path}")

    def _extract_publication_date(self, article_html: str) -> str | None:
        match = re.search(
            r"<h3>\s*NN\s+[0-9A-Z]+/\d{4}\s+\((\d{1,2}\.\d{1,2}\.\d{4}\.)\)",
            article_html,
            flags=re.I,
        )
        return _parse_croatian_date(match.group(1)) if match else None

    def _extract_document_date(self, article_html: str, *, publication_date: str | None) -> str | None:
        article_html = re.sub(r"(?is)<!--.*?-->", " ", article_html)
        candidates = re.findall(
            r"\b(\d{1,2}\.\s*[A-Za-zČĆŽŠĐčćžšđ]+\s+\d{4}\.|\d{1,2}\.\d{1,2}\.\d{4}\.)",
            article_html,
            flags=re.I,
        )
        for value in candidates[:10]:
            parsed = _parse_croatian_or_textual_date(value)
            if parsed and (publication_date is None or parsed <= publication_date):
                return parsed
        return publication_date

    def _extract_article_title(self, article_html: str) -> str | None:
        match = re.search(r"<div id=\"sticky\" class=\"title\">\s*<h2>(.*?)</h2>", article_html, flags=re.I | re.S)
        if not match:
            match = re.search(r"<title>\s*(.*?)\s*</title>", article_html, flags=re.I | re.S)
        if not match:
            return None
        return re.sub(r"\s+", " ", html.unescape(match.group(1))).strip()

    def _extract_embodiments(
        self,
        *,
        html_url: str,
        eli: str,
        article_html: str,
    ) -> list[ActEmbodiment]:
        embodiments: list[ActEmbodiment] = [
            ActEmbodiment(
                iri=html_url,
                media_type="http://www.iana.org/assignments/media-types/text/html",
            )
        ]
        if re.search(r"/hrv/html", article_html, flags=re.I):
            embodiments.append(
                ActEmbodiment(
                    iri=eli,
                    media_type="http://www.iana.org/assignments/media-types/text/html",
                )
            )
        for href in re.findall(r"<a[^>]+href=['\"]([^'\"]+)['\"]", article_html, flags=re.I):
            lower = href.lower()
            if "/pdf" in lower or lower.endswith(".pdf"):
                embodiments.append(
                    ActEmbodiment(
                        iri=_absolute_url(self._base_url, href),
                        media_type="http://www.iana.org/assignments/media-types/application/pdf",
                    )
                )
        return _dedupe_embodiments(embodiments)

    def _document_type_iri(self, document_type: str | None) -> str | None:
        if not document_type:
            return None
        slug = canonicalize_document_type_label(document_type)
        return f"{self._base_url}/resource/authority/document-type/{slug}" if slug else None

    def _map_issuer_to_iri(self, issuer: str | None) -> str | None:
        if not issuer:
            return None
        return HISTORICAL_ISSUER_ALIASES.get(normalize_issuer_text(issuer))


class HybridNnCatalog(GazetteCatalog):
    def __init__(
        self,
        *,
        primary: GazetteCatalog,
        legacy: GazetteCatalog,
        eli_start_year: int = 2015,
    ) -> None:
        self._primary = primary
        self._legacy = legacy
        self._eli_start_year = eli_start_year

    def __enter__(self) -> "HybridNnCatalog":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        close_primary = getattr(self._primary, "close", None)
        if callable(close_primary):
            close_primary()
        close_legacy = getattr(self._legacy, "close", None)
        if callable(close_legacy):
            close_legacy()

    def list_years(self) -> list[int]:
        return sorted(set(self._primary.list_years()) | set(self._legacy.list_years()))

    def list_editions(self, part: GazettePart, year: int) -> list[int]:
        return self._catalog_for_year(year).list_editions(part=part, year=year)

    def list_acts(self, part: GazettePart, year: int, issue_number: int) -> list[str]:
        return self._catalog_for_year(year).list_acts(part=part, year=year, issue_number=issue_number)

    def get_act_metadata(
        self,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
    ) -> ActMetadata:
        return self._catalog_for_year(year).get_act_metadata(
            part=part,
            year=year,
            issue_number=issue_number,
            act_number=act_number,
        )

    def fetch_year_index(self, year: int, file_format: str) -> bytes:
        return self._catalog_for_year(year).fetch_year_index(year=year, file_format=file_format)

    def _catalog_for_year(self, year: int) -> GazetteCatalog:
        return self._primary if year >= self._eli_start_year else self._legacy


def _parse_issue_number(issue_value: str) -> int | None:
    match = re.search(r"NN\s+(\d+)/\d{4}", issue_value, flags=re.I)
    return int(match.group(1)) if match else None


def _part_from_eli(eli: str) -> GazettePart | None:
    if "/eli/sluzbeni/" in eli:
        return GazettePart.SL
    if "/eli/medunarodni/" in eli:
        return GazettePart.MU
    return None


@dataclass(frozen=True, slots=True)
class LegacySearchResult:
    href: str
    title: str
    act_number: str


def _legacy_index_sort_key(item: LegacyIndexRow) -> tuple[int, int, int | str]:
    act_number = item.act_number.strip()
    if act_number.isdigit():
        return (item.issue_number, 0, int(act_number))
    return (item.issue_number, 1, act_number)


def _iter_search_results(search_html: str) -> list[LegacySearchResult]:
    results: list[LegacySearchResult] = []
    pattern = re.compile(
        r'<div class="searchListItem">.*?<a href="(?P<href>/clanci/sluzbeni/[^"]+)"[^>]*>'
        r'\s*(?P<title>.*?)\s*<span class="score".*?data-tip="Dokument (?P<act_number>[^"]+)"',
        flags=re.I | re.S,
    )
    for match in pattern.finditer(search_html):
        results.append(
            LegacySearchResult(
                href=match.group("href"),
                title=_normalize_search_text(match.group("title")),
                act_number=html.unescape(match.group("act_number")).strip(),
            )
        )
    return results


def _normalize_search_text(value: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", html.unescape(cleaned)).strip()


def _search_category(part: GazettePart) -> int:
    if part == GazettePart.SL:
        return 1
    if part == GazettePart.MU:
        return 2
    raise ValueError(f"Unsupported gazette part for search category: {part}")


def _absolute_url(base_url: str, href: str) -> str:
    return href if href.startswith("http") else f"{base_url}{href}"


def _dedupe_embodiments(items: list[ActEmbodiment]) -> list[ActEmbodiment]:
    seen: set[tuple[str, str | None]] = set()
    result: list[ActEmbodiment] = []
    for item in items:
        key = (item.iri, item.media_type)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _parse_croatian_or_textual_date(value: str) -> str | None:
    numeric = _parse_croatian_date(value)
    if numeric:
        return numeric
    match = re.match(r"(?P<day>\d{1,2})\.\s*(?P<month>[A-Za-zČĆŽŠĐčćžšđ]+)\s+(?P<year>\d{4})\.", value.strip())
    if not match:
        return None
    months = {
        "sijecnja": 1,
        "veljace": 2,
        "ozujka": 3,
        "travnja": 4,
        "svibnja": 5,
        "lipnja": 6,
        "srpnja": 7,
        "kolovoza": 8,
        "rujna": 9,
        "listopada": 10,
        "studenoga": 11,
        "studenog": 11,
        "prosinca": 12,
    }
    month_key = (
        match.group("month")
        .lower()
        .replace("č", "c")
        .replace("ć", "c")
        .replace("ž", "z")
        .replace("š", "s")
        .replace("đ", "d")
    )
    month = months.get(month_key)
    if not month:
        return None
    return f"{match.group('year')}-{month:02d}-{int(match.group('day')):02d}"
