from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from nn_ingest.domain.models import ActEmbodiment
from nn_ingest.domain.normalization import derive_canonical_url, normalize_document_type_iri


class HfDatasetExporter:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    def export(self, output_dir: Path) -> dict[str, Any]:
        output_dir.mkdir(parents=True, exist_ok=True)
        snapshot_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

        with sqlite3.connect(self._db_path) as connection:
            connection.row_factory = sqlite3.Row

            acts_payload = self._collect_acts(connection)
            issues_payload = self._collect_issues(connection)
            act_links_payload = self._collect_act_links(connection)
            year_indexes_payload = self._collect_year_indexes(connection)
            subjects_payload, act_subjects_payload = self._collect_subjects(acts_payload)

        tables = {
            "acts": self._write_parquet(output_dir / "acts.parquet", acts_payload),
            "issues": self._write_parquet(output_dir / "issues.parquet", issues_payload),
            "act_links": self._write_parquet(output_dir / "act_links.parquet", act_links_payload),
            "year_indexes": self._write_parquet(output_dir / "year_indexes.parquet", year_indexes_payload),
            "subjects": self._write_parquet(output_dir / "subjects.parquet", subjects_payload),
            "act_subjects": self._write_parquet(output_dir / "act_subjects.parquet", act_subjects_payload),
        }

        metadata = {
            "snapshot_id": snapshot_id,
            "generated_at": datetime.now(UTC).isoformat(),
            "source_db_path": str(self._db_path),
            "source_db_sha256": self._sha256(self._db_path),
            "issues_count": len(issues_payload),
            "acts_count": len(acts_payload),
            "links_count": len(act_links_payload),
            "tables": tables,
            "document_types": self._document_type_summary(acts_payload),
            "years": self._year_span(acts_payload),
        }
        (output_dir / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (output_dir / ".gitattributes").write_text(
            "*.parquet filter=lfs diff=lfs merge=lfs -text\n",
            encoding="utf-8",
        )
        (output_dir / "README.md").write_text(
            self._dataset_card(metadata),
            encoding="utf-8",
        )
        return metadata

    def _collect_issues(self, connection: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT
                part,
                year,
                issue_number,
                act_numbers_json,
                act_count,
                status,
                issue_path,
                created_at,
                updated_at
            FROM issues
            ORDER BY year, issue_number
            """
        )
        return [
            {
                "part": row["part"],
                "year": row["year"],
                "issue_number": row["issue_number"],
                "act_numbers_json": row["act_numbers_json"],
                "act_count": row["act_count"],
                "status": row["status"],
                "issue_path": row["issue_path"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def _collect_acts(self, connection: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT
                part,
                year,
                issue_number,
                act_number,
                position,
                eli,
                title,
                document_type_iri,
                passed_by_iri,
                publication_date,
                document_date,
                pdf_url,
                amendment_kind,
                target_title_guess,
                resolved_target_eli,
                resolved_target_title,
                resolution_confidence,
                resolution_method,
                embodiments_json,
                raw_jsonld_json,
                raw_path,
                created_at,
                updated_at
            FROM acts
            ORDER BY year, issue_number, position, act_number
            """
        )
        payload: list[dict[str, Any]] = []
        for row in rows:
            embodiments = json.loads(row["embodiments_json"])
            normalized_embodiments = tuple(
                ActEmbodiment(
                    iri=str(item.get("iri") or ""),
                    media_type=item.get("media_type"),
                )
                for item in embodiments
            )
            payload.append(
                {
                    "part": row["part"],
                    "year": row["year"],
                    "issue_number": row["issue_number"],
                    "act_number": row["act_number"],
                    "position": row["position"],
                    "eli": row["eli"],
                    "title": row["title"],
                    "document_type_iri": normalize_document_type_iri(row["document_type_iri"]),
                    "passed_by_iri": row["passed_by_iri"],
                    "publication_date": row["publication_date"],
                    "document_date": row["document_date"],
                    "pdf_url": row["pdf_url"],
                    "canonical_url": derive_canonical_url(row["pdf_url"], normalized_embodiments),
                    "amendment_kind": row["amendment_kind"],
                    "target_title_guess": row["target_title_guess"],
                    "resolved_target_eli": row["resolved_target_eli"],
                    "resolved_target_title": row["resolved_target_title"],
                    "resolution_confidence": row["resolution_confidence"],
                    "resolution_method": row["resolution_method"],
                    "source_layer": "structured" if int(row["year"]) >= 2015 else "legacy",
                    "raw_path": row["raw_path"],
                    "embodiments_json": row["embodiments_json"],
                    "raw_jsonld_json": row["raw_jsonld_json"],
                    "has_pdf": bool(row["pdf_url"]),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            )
        return payload

    def _collect_act_links(self, connection: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT
                source_part,
                source_year,
                source_issue_number,
                source_act_number,
                relation_type,
                target_eli,
                target_title,
                target_part,
                target_year,
                target_issue_number,
                target_act_number,
                created_at,
                updated_at
            FROM act_links
            ORDER BY source_year, source_issue_number, source_act_number, relation_type, target_eli
            """
        )
        return [
            {
                "source_part": row["source_part"],
                "source_year": row["source_year"],
                "source_issue_number": row["source_issue_number"],
                "source_act_number": row["source_act_number"],
                "source_eli": self._source_eli_from_row(row),
                "relation_type": row["relation_type"],
                "target_eli": row["target_eli"],
                "target_title": row["target_title"],
                "target_part": row["target_part"],
                "target_year": row["target_year"],
                "target_issue_number": row["target_issue_number"],
                "target_act_number": row["target_act_number"],
                "target_local": row["target_part"] is not None,
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def _collect_year_indexes(self, connection: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT year, file_format, path, fetched_at
            FROM year_indexes
            ORDER BY year, file_format
            """
        )
        return [
            {
                "year": row["year"],
                "file_format": row["file_format"],
                "path": row["path"],
                "fetched_at": row["fetched_at"],
            }
            for row in rows
        ]

    def _collect_subjects(self, acts_payload: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        subjects: dict[str, dict[str, Any]] = {}
        act_subjects: list[dict[str, Any]] = []
        for act in acts_payload:
            try:
                graph = json.loads(act["raw_jsonld_json"])
            except json.JSONDecodeError:
                continue
            act_resource = next(
                (
                    item
                    for item in graph
                    if isinstance(item, dict) and item.get("@id") == act["eli"]
                ),
                None,
            )
            if not act_resource:
                continue
            subject_refs = act_resource.get("http://data.europa.eu/eli/ontology#is_about", [])
            seen: set[str] = set()
            for subject_ref in subject_refs:
                if not isinstance(subject_ref, dict):
                    continue
                subject_iri = subject_ref.get("@id")
                if not isinstance(subject_iri, str) or not subject_iri or subject_iri in seen:
                    continue
                seen.add(subject_iri)
                scheme = self._subject_scheme(subject_iri)
                subjects.setdefault(
                    subject_iri,
                    {
                        "subject_iri": subject_iri,
                        "scheme": scheme,
                        "label": None,
                        "slug": self._subject_slug(scheme, subject_iri),
                    },
                )
                act_subjects.append(
                    {
                        "part": act["part"],
                        "year": act["year"],
                        "issue_number": act["issue_number"],
                        "act_number": act["act_number"],
                        "subject_iri": subject_iri,
                    }
                )
        return [subjects[key] for key in sorted(subjects)], act_subjects

    def _write_parquet(self, path: Path, rows: list[dict[str, Any]]) -> int:
        table = pa.Table.from_pylist(rows)
        pq.write_table(table, path, compression="zstd")
        return len(rows)

    def _document_type_summary(self, acts_payload: list[dict[str, Any]]) -> list[dict[str, Any]]:
        counter = Counter(act["document_type_iri"] for act in acts_payload)
        summary: list[dict[str, Any]] = []
        for iri, count in counter.most_common():
            summary.append(
                {
                    "label": iri.rsplit("/", 1)[-1] if iri else None,
                    "count": count,
                    "iri": iri,
                }
            )
        return summary

    def _year_span(self, acts_payload: list[dict[str, Any]]) -> dict[str, int]:
        years = [int(act["year"]) for act in acts_payload]
        return {
            "min_year": min(years),
            "max_year": max(years),
        }

    def _dataset_card(self, metadata: dict[str, Any]) -> str:
        years = metadata["years"]
        top_types = metadata["document_types"][:10]
        type_lines = "\n".join(
            f"- `{item['label'] or 'uncategorized'}`: {item['count']}"
            for item in top_types
        )
        return f"""---
pretty_name: Narodne Novine Metadata Graph
language:
- hr
license: other
annotations_creators:
- machine-generated
source_datasets:
- original
size_categories:
- 100K<n<1M
task_categories:
- other
tags:
- law
- legislation
- government-documents
- croatian
- metadata
---

# Narodne Novine Metadata Graph

Structured metadata snapshot of the Croatian official gazette archive mirrored from `narodne-novine.nn.hr`.

## Coverage

- Years: `{years['min_year']}-{years['max_year']}`
- Issues: `{metadata['issues_count']}`
- Acts: `{metadata['acts_count']}`
- Graph links: `{metadata['links_count']}`

## Files

- `acts.parquet`
- `issues.parquet`
- `act_links.parquet`
- `year_indexes.parquet`
- `subjects.parquet`
- `act_subjects.parquet`
- `metadata.json`

## Notes

- `2015+` records come from NN API / ELI metadata.
- `1990-2014` records come from legacy search and yearly index exports.
- This dataset stores metadata, links, and source URLs. It does not provide article-level legal consolidation.
- PDF links are preserved when NN exposes them. Many records are HTML-only by source design.

## Tables

- `acts.parquet`: one row per act with identifiers, titles, dates, source links, issuer/type IRIs, amendment resolution fields, and raw JSON-LD payloads as JSON strings
- `issues.parquet`: one row per issue with ordered act-number lists and crawl status
- `act_links.parquet`: explicit ELI graph links such as `amends`, `changes`, `repeals`, `based_on`
- `subjects.parquet`: unique legal subject IRIs extracted from JSON-LD
- `act_subjects.parquet`: many-to-many join between acts and extracted subjects
- `year_indexes.parquet`: fetched yearly CSV/XLSX index metadata

## Caveats

- This dataset is a derived mirror of public official-publication metadata, not the canonical legal source.
- Some `1990-2014` fields are inferred from legacy HTML and yearly indexes rather than ELI-native structured metadata.
- `resolved_target_eli` identifies target documents, not article-level legal diffs.
- `passed_by_iri` is strongest for `2015+`; many legacy issuer IRIs are historically normalized from issuer text.
- `raw_jsonld_json` is empty for most legacy records because the legacy site does not expose equivalent JSON-LD.

## Top Document Types

{type_lines}

## Example

```python
from datasets import load_dataset

acts = load_dataset("parquet", data_files="acts.parquet")["train"]
print(acts[0]["title"])
```

## Provenance

Source website: `https://narodne-novine.nn.hr`

This is a derived metadata/graph mirror built from public NN endpoints, yearly indexes, and legacy article pages. Downstream users should review source-site terms, preserve source attribution, and verify legal-critical interpretations against the official publication.

## Intended Use

- research and corpus analysis
- legal-document discovery
- citation and amendment-graph exploration
- dataset prototyping for Croatian legislation metadata

## Not Intended Use

- treating this dataset as the sole authoritative legal source
- deriving article-level consolidated law without additional verification
- legal advice or compliance decisions without checking the official publication
"""

    @staticmethod
    def _source_eli_from_row(row: sqlite3.Row) -> str:
        part_segment = "sluzbeni" if row["source_part"] == "SL" else "medunarodni"
        return (
            f"https://narodne-novine.nn.hr/eli/{part_segment}/"
            f"{row['source_year']}/{row['source_issue_number']}/{row['source_act_number']}"
        )

    @staticmethod
    def _subject_scheme(subject_iri: str) -> str:
        if "/resource/authority/subject-classification/" in subject_iri:
            return "subject-classification"
        return "other"

    @staticmethod
    def _subject_slug(scheme: str, subject_iri: str) -> str:
        if scheme == "subject-classification":
            return subject_iri.rsplit("/", 1)[-1]
        return hashlib.sha1(subject_iri.encode("utf-8")).hexdigest()

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
