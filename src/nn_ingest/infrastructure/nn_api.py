from __future__ import annotations

import html
import re
import time
from typing import Any

import httpx

from nn_ingest.domain.normalization import derive_pdf_url, normalize_act_metadata, normalize_jsonld_graph
from nn_ingest.domain.models import ActEmbodiment, ActIdentifier, ActMetadata, GazettePart
from nn_ingest.domain.ports import GazetteCatalog
from nn_ingest.infrastructure.rate_limit import SharedRateLimiter


class NnApiError(RuntimeError):
    """Raised when the NN API returns invalid or unusable data."""


class NnApiCatalog(GazetteCatalog):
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
                "Accept": "application/json, application/ld+json, */*",
            },
            http2=False,
            follow_redirects=True,
        )
        self._max_retries = max_retries
        self._rate_limiter = rate_limiter or SharedRateLimiter(requests_per_second=requests_per_second)
        self._issue_search_cache: dict[tuple[str, int, int], dict[str, dict[str, str]]] = {}

    def __enter__(self) -> "NnApiCatalog":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def list_years(self) -> list[int]:
        return self._get_json("/api/index")

    def list_editions(self, part: GazettePart, year: int) -> list[int]:
        payload = {"part": part.value, "year": year}
        return self._post_json("/api/editions", payload)

    def list_acts(self, part: GazettePart, year: int, issue_number: int) -> list[str]:
        payload = {"part": part.value, "year": year, "number": issue_number}
        return self._post_json("/api/acts", payload)

    def get_act_metadata(
        self,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
    ) -> ActMetadata:
        payload = {
            "part": part.value,
            "year": year,
            "number": issue_number,
            "act_num": act_number,
            "format": "JSON-LD",
        }
        act_iri = f"{self._base_url}/eli/{part.eli_segment}/{year}/{issue_number}/{act_number}"
        identifier = ActIdentifier(
            part=part,
            year=year,
            issue_number=issue_number,
            act_number=act_number,
        )
        try:
            graph = self._post_json("/api/act", payload)
            if not isinstance(graph, list):
                raise NnApiError("Expected JSON-LD list from /api/act")
            return normalize_act_metadata(
                self._parse_act_graph(
                    identifier=identifier,
                    act_iri=act_iri,
                    graph=graph,
                )
            )
        except Exception:
            fallback = self._get_act_from_issue_search(identifier=identifier, act_iri=act_iri)
            if fallback is None:
                raise
            return normalize_act_metadata(fallback)

    def fetch_year_index(self, year: int, file_format: str) -> bytes:
        if file_format not in {"csv", "xlsx"}:
            raise ValueError("file_format must be either 'csv' or 'xlsx'")
        response = self._request(
            "GET",
            "/get_index_file.aspx",
            params={"year": year, "type": file_format},
        )
        return response.content

    def _get_json(self, path: str) -> Any:
        return self._request("GET", path).json()

    def _post_json(self, path: str, payload: dict[str, Any]) -> Any:
        return self._request("POST", path, json=payload).json()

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

    def _parse_act_graph(
        self,
        *,
        identifier: ActIdentifier,
        act_iri: str,
        graph: list[dict[str, Any]],
    ) -> ActMetadata:
        graph = list(normalize_jsonld_graph(graph))
        resources = {item.get("@id"): item for item in graph if isinstance(item, dict) and item.get("@id")}
        act_resource = resources.get(act_iri)
        if not act_resource:
            raise NnApiError(f"Act resource {act_iri} not present in JSON-LD graph")

        expression_refs = self._read_ids(act_resource, "http://data.europa.eu/eli/ontology#is_realized_by")
        expression = resources.get(expression_refs[0]) if expression_refs else None

        title = self._read_literal(expression, "http://data.europa.eu/eli/ontology#title") if expression else None
        passed_by = self._first_id(act_resource, "http://data.europa.eu/eli/ontology#passed_by")
        document_type = self._first_id(act_resource, "http://data.europa.eu/eli/ontology#type_document")
        publication_date = self._read_literal(act_resource, "http://data.europa.eu/eli/ontology#date_publication")
        document_date = self._read_literal(act_resource, "http://data.europa.eu/eli/ontology#date_document")

        embodiments: list[ActEmbodiment] = []
        if expression:
            for embodiment_iri in self._read_ids(expression, "http://data.europa.eu/eli/ontology#is_embodied_by"):
                embodiment_resource = resources.get(embodiment_iri, {})
                media_type = self._first_id(embodiment_resource, "http://data.europa.eu/eli/ontology#format")
                embodiments.append(ActEmbodiment(iri=embodiment_iri, media_type=media_type))
        normalized_embodiments = tuple(embodiments)

        return ActMetadata(
            identifier=identifier,
            eli=act_iri,
            title=title or "",
            document_type_iri=document_type,
            passed_by_iri=passed_by,
            publication_date=publication_date,
            document_date=document_date,
            pdf_url=derive_pdf_url(normalized_embodiments),
            embodiments=normalized_embodiments,
            raw_jsonld=tuple(graph),
        )

    def _get_act_from_issue_search(
        self,
        *,
        identifier: ActIdentifier,
        act_iri: str,
    ) -> ActMetadata | None:
        cache_key = (identifier.part.value, identifier.year, identifier.issue_number)
        if cache_key not in self._issue_search_cache:
            html_text = self._request(
                "GET",
                "/search.aspx",
                params={
                    "sortiraj": 4,
                    "kategorija": 1 if identifier.part == GazettePart.SL else 2,
                    "godina": identifier.year,
                    "broj": identifier.issue_number,
                    "rpp": 200,
                    "qtype": 1,
                    "pretraga": "da",
                },
            ).text
            self._issue_search_cache[cache_key] = self._parse_issue_search_html(html_text)

        item = self._issue_search_cache[cache_key].get(identifier.act_number)
        if not item:
            return None

        document_type = item.get("document_type")
        document_type_iri = (
            f"{self._base_url}/resource/authority/document-type/{document_type.upper()}"
            if document_type
            else None
        )
        pdf_url = item.get("pdf_url")
        embodiments = (ActEmbodiment(iri=pdf_url, media_type="http://www.iana.org/assignments/media-types/application/pdf"),) if pdf_url else ()
        return ActMetadata(
            identifier=identifier,
            eli=act_iri,
            title=item["title"],
            document_type_iri=document_type_iri,
            passed_by_iri=None,
            publication_date=item.get("publication_date"),
            document_date=item.get("publication_date"),
            pdf_url=pdf_url,
            embodiments=embodiments,
            raw_jsonld=(),
        )

    def _parse_issue_search_html(self, html_text: str) -> dict[str, dict[str, str]]:
        results: dict[str, dict[str, str]] = {}
        for block in re.findall(r'<div class="searchListItem">(.*?)</table>\s*</div>', html_text, flags=re.S):
            title_match = re.search(r'<div class="resultTitle">.*?<a href="([^"]+)"[^>]*>\s*(.*?)\s*<span class="score"', block, flags=re.S)
            pdf_match = re.search(r"<a target='_blank' href='([^']+)'", block)
            meta_match = re.search(
                r"NN\s+\d+/\d+,\s+\((?P<act>\d+)\),\s+(?P<doctype>[^,]+),\s+(?P<date>\d{1,2}\.\d{1,2}\.\d{4}\.)",
                block,
            )
            if not title_match or not meta_match:
                continue
            act_number = meta_match.group("act")
            title = re.sub(r"\s+", " ", html.unescape(title_match.group(2))).strip()
            publication_date = _parse_croatian_date(meta_match.group("date"))
            pdf_url = f"{self._base_url}{pdf_match.group(1)}" if pdf_match else ""
            results[act_number] = {
                "title": title,
                "pdf_url": pdf_url,
                "document_type": meta_match.group("doctype").strip(),
                "publication_date": publication_date,
            }
        return results

    @staticmethod
    def _read_ids(resource: dict[str, Any], field: str) -> list[str]:
        values = resource.get(field, [])
        return [value["@id"] for value in values if isinstance(value, dict) and "@id" in value]

    @staticmethod
    def _first_id(resource: dict[str, Any], field: str) -> str | None:
        ids = NnApiCatalog._read_ids(resource, field)
        return ids[0] if ids else None

    @staticmethod
    def _read_literal(resource: dict[str, Any], field: str) -> str | None:
        values = resource.get(field, [])
        for value in values:
            if isinstance(value, dict) and "@value" in value:
                literal = str(value["@value"])
                for _ in range(2):
                    literal = html.unescape(literal)
                return literal
        return None


def _parse_croatian_date(value: str) -> str | None:
    match = re.match(r"(?P<day>\d{1,2})\.(?P<month>\d{1,2})\.(?P<year>\d{4})\.", value.strip())
    if not match:
        return None
    return f"{match.group('year')}-{int(match.group('month')):02d}-{int(match.group('day')):02d}"
