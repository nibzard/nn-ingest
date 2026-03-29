from __future__ import annotations

import html
import re
from typing import Any

from nn_ingest.domain.models import ActEmbodiment, ActMetadata

PDF_MEDIA_TYPE = "http://www.iana.org/assignments/media-types/application/pdf"
HTML_MEDIA_TYPE = "http://www.iana.org/assignments/media-types/text/html"


def normalize_iri(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    if not normalized:
        return None
    normalized = html.unescape(normalized)
    normalized = re.sub(r"^(https?):/+(?=[^/])", r"\1://", normalized)
    return normalized


def normalize_jsonld_graph(graph: tuple[dict[str, Any], ...] | list[dict[str, Any]]) -> tuple[dict[str, Any], ...]:
    normalized = _normalize_json_value(list(graph))
    return tuple(item for item in normalized if isinstance(item, dict))


def normalize_act_metadata(act: ActMetadata) -> ActMetadata:
    normalized_embodiments = tuple(
        ActEmbodiment(
            iri=normalize_iri(embodiment.iri) or embodiment.iri,
            media_type=normalize_iri(embodiment.media_type) or embodiment.media_type,
        )
        for embodiment in act.embodiments
    )
    normalized_graph = normalize_jsonld_graph(act.raw_jsonld)
    normalized_pdf_url = derive_pdf_url(normalized_embodiments) or normalize_iri(act.pdf_url)
    return ActMetadata(
        identifier=act.identifier,
        eli=normalize_iri(act.eli) or act.eli,
        title=html.unescape(act.title).strip(),
        document_type_iri=normalize_document_type_iri(act.document_type_iri),
        passed_by_iri=normalize_iri(act.passed_by_iri),
        publication_date=act.publication_date,
        document_date=act.document_date,
        pdf_url=normalized_pdf_url,
        amendment_hint=act.amendment_hint,
        embodiments=normalized_embodiments,
        raw_jsonld=normalized_graph,
    )


def derive_pdf_url(embodiments: tuple[ActEmbodiment, ...]) -> str | None:
    for embodiment in embodiments:
        iri = normalize_iri(embodiment.iri)
        media_type = normalize_iri(embodiment.media_type)
        if media_type == PDF_MEDIA_TYPE:
            return iri
    for embodiment in embodiments:
        iri = normalize_iri(embodiment.iri)
        if iri and iri.endswith("/pdf"):
            return iri
    return None


def normalize_document_type_iri(value: str | None) -> str | None:
    normalized = normalize_iri(value)
    if not normalized:
        return None
    marker = "/resource/authority/document-type/"
    if marker not in normalized:
        return normalized
    prefix, label = normalized.rsplit("/", 1)
    canonical_label = canonicalize_document_type_label(label)
    return f"{prefix}/{canonical_label}" if canonical_label else normalized


def canonicalize_document_type_label(value: str) -> str:
    normalized = html.unescape(value).strip().upper()
    normalized = re.sub(r"\s+", "_", normalized)
    translation = str.maketrans(
        {
            "Č": "C",
            "Ć": "C",
            "Ž": "Z",
            "Š": "S",
            "Đ": "D",
        }
    )
    normalized = normalized.translate(translation)
    return re.sub(r"[^A-Z0-9_]", "", normalized)


def derive_canonical_url(pdf_url: str | None, embodiments: tuple[ActEmbodiment, ...]) -> str | None:
    normalized_pdf = normalize_iri(pdf_url)
    if normalized_pdf:
        return normalized_pdf

    preferred = (
        _first_matching_embodiment(
            embodiments,
            lambda iri, media_type: media_type == HTML_MEDIA_TYPE and not iri.endswith("/printhtml"),
        )
        or _first_matching_embodiment(
            embodiments,
            lambda iri, media_type: media_type == HTML_MEDIA_TYPE,
        )
        or _first_matching_embodiment(
            embodiments,
            lambda iri, media_type: media_type == PDF_MEDIA_TYPE or iri.endswith("/pdf"),
        )
    )
    if preferred:
        return preferred

    for embodiment in embodiments:
        iri = normalize_iri(embodiment.iri)
        if iri:
            return iri
    return None


def _first_matching_embodiment(
    embodiments: tuple[ActEmbodiment, ...],
    predicate: Any,
) -> str | None:
    for embodiment in embodiments:
        iri = normalize_iri(embodiment.iri)
        media_type = normalize_iri(embodiment.media_type)
        if iri and predicate(iri, media_type):
            return iri
    return None


def _normalize_json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _normalize_json_value(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_normalize_json_value(item) for item in value]
    if isinstance(value, str):
        literal = html.unescape(value)
        normalized_iri = normalize_iri(literal)
        return normalized_iri if normalized_iri else literal
    return value
