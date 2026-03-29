from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable

from nn_ingest.domain.models import ActEmbodiment
from nn_ingest.domain.normalization import derive_canonical_url


class ApiSnapshotExporter:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    def export(self, output_dir: Path) -> dict[str, Any]:
        output_dir.mkdir(parents=True, exist_ok=True)

        with sqlite3.connect(self._db_path) as connection:
            connection.row_factory = sqlite3.Row

            snapshot_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

            act_export = self._export_acts(
                connection,
                acts_path=output_dir / "acts.ndjson",
                subjects_path=output_dir / "subjects.ndjson",
                act_subjects_path=output_dir / "act_subjects.ndjson",
            )

            tables = {
                "issues": self._export_issues(connection, output_dir / "issues.ndjson"),
                "acts": act_export["acts"],
                "act_links": self._export_act_links(connection, output_dir / "act_links.ndjson"),
                "year_indexes": self._export_year_indexes(connection, output_dir / "year_indexes.ndjson"),
                "subjects": act_export["subjects"],
                "act_subjects": act_export["act_subjects"],
            }

        metadata = {
            "snapshot_id": snapshot_id,
            "generated_at": datetime.now(UTC).isoformat(),
            "source_db_path": str(self._db_path),
            "source_db_sha256": self._sha256(self._db_path),
            "issues_count": tables["issues"],
            "acts_count": tables["acts"],
            "links_count": tables["act_links"],
            "tables": tables,
        }
        (output_dir / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return metadata

    def build_d1_seed_sql(
        self,
        *,
        snapshot_dir: Path,
        sql_dir: Path,
        rows_per_insert: int = 100,
        max_statement_bytes: int = 90_000,
    ) -> dict[str, Any]:
        sql_dir.mkdir(parents=True, exist_ok=True)
        for stale_file in sql_dir.glob("*.sql"):
            stale_file.unlink()

        metadata_path = snapshot_dir / "metadata.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

        clear_path = sql_dir / "0001_clear_tables.sql"
        clear_path.write_text(
            "\n".join(
                [
                    "DELETE FROM publish_snapshots;",
                    "DELETE FROM act_subjects;",
                    "DELETE FROM subjects;",
                    "DELETE FROM document_types;",
                    "DELETE FROM issuers;",
                    "DELETE FROM year_indexes;",
                    "DELETE FROM act_links;",
                    "DELETE FROM acts;",
                    "DELETE FROM issues;",
                    "",
                ]
            ),
            encoding="utf-8",
        )

        files = {
            "issues": self._write_table_seed_sql(
                json_path=snapshot_dir / "issues.ndjson",
                sql_path=sql_dir / "0002_seed_issues.sql",
                table="issues",
                columns=(
                    "part",
                    "year",
                    "issue_number",
                    "act_numbers_json",
                    "act_count",
                    "status",
                    "issue_path",
                    "issue_r2_key",
                    "created_at",
                    "updated_at",
                ),
                row_mapper=self._issue_seed_row,
                rows_per_insert=rows_per_insert,
                max_statement_bytes=max_statement_bytes,
            ),
            "acts": self._write_table_seed_sql(
                json_path=snapshot_dir / "acts.ndjson",
                sql_path=sql_dir / "0003_seed_acts.sql",
                table="acts",
                columns=(
                    "part",
                    "year",
                    "issue_number",
                    "act_number",
                    "position",
                    "eli",
                    "title",
                    "document_type_iri",
                    "passed_by_iri",
                    "publication_date",
                    "document_date",
                    "pdf_url",
                    "canonical_url",
                    "amendment_kind",
                    "target_title_guess",
                    "resolved_target_eli",
                    "resolved_target_title",
                    "resolution_confidence",
                    "resolution_method",
                    "source_layer",
                    "raw_r2_key",
                    "embodiments_json",
                    "has_pdf",
                    "created_at",
                    "updated_at",
                ),
                row_mapper=self._identity_row,
                rows_per_insert=rows_per_insert,
                max_statement_bytes=max_statement_bytes,
            ),
            "act_links": self._write_table_seed_sql(
                json_path=snapshot_dir / "act_links.ndjson",
                sql_path=sql_dir / "0004_seed_act_links.sql",
                table="act_links",
                columns=(
                    "source_part",
                    "source_year",
                    "source_issue_number",
                    "source_act_number",
                    "source_eli",
                    "relation_type",
                    "target_eli",
                    "target_title",
                    "target_part",
                    "target_year",
                    "target_issue_number",
                    "target_act_number",
                    "target_local",
                    "created_at",
                    "updated_at",
                ),
                row_mapper=self._identity_row,
                rows_per_insert=rows_per_insert,
                max_statement_bytes=max_statement_bytes,
            ),
            "year_indexes": self._write_table_seed_sql(
                json_path=snapshot_dir / "year_indexes.ndjson",
                sql_path=sql_dir / "0005_seed_year_indexes.sql",
                table="year_indexes",
                columns=(
                    "year",
                    "file_format",
                    "path",
                    "r2_key",
                    "fetched_at",
                ),
                row_mapper=self._identity_row,
                rows_per_insert=rows_per_insert,
                max_statement_bytes=max_statement_bytes,
            ),
            "subjects": self._write_table_seed_sql(
                json_path=snapshot_dir / "subjects.ndjson",
                sql_path=sql_dir / "0006_seed_subjects.sql",
                table="subjects",
                columns=(
                    "subject_iri",
                    "scheme",
                    "label",
                    "slug",
                ),
                row_mapper=self._identity_row,
                rows_per_insert=rows_per_insert,
                max_statement_bytes=max_statement_bytes,
            ),
            "act_subjects": self._write_table_seed_sql(
                json_path=snapshot_dir / "act_subjects.ndjson",
                sql_path=sql_dir / "0007_seed_act_subjects.sql",
                table="act_subjects",
                columns=(
                    "part",
                    "year",
                    "issue_number",
                    "act_number",
                    "subject_iri",
                ),
                row_mapper=self._identity_row,
                rows_per_insert=rows_per_insert,
                max_statement_bytes=max_statement_bytes,
            ),
        }

        snapshot_sql_path = sql_dir / "0008_seed_publish_snapshot.sql"
        snapshot_sql_path.write_text(
            self._insert_statement(
                table="publish_snapshots",
                columns=(
                    "snapshot_id",
                    "published_at",
                    "source_db_hash",
                    "issues_count",
                    "acts_count",
                    "links_count",
                ),
                rows=(
                    (
                        metadata["snapshot_id"],
                        metadata["generated_at"],
                        metadata["source_db_sha256"],
                        metadata["issues_count"],
                        metadata["acts_count"],
                        metadata["links_count"],
                    ),
                ),
            )
            + "\n",
            encoding="utf-8",
        )

        return {
            "snapshot_dir": str(snapshot_dir),
            "sql_dir": str(sql_dir),
            "rows_per_insert": rows_per_insert,
            "max_statement_bytes": max_statement_bytes,
            "files": {
                "clear": str(clear_path),
                **{name: str(path) for name, path in files.items()},
                "publish_snapshots": str(snapshot_sql_path),
            },
        }

    def _export_issues(self, connection: sqlite3.Connection, path: Path) -> int:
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
        return self._write_ndjson(
            path,
            (
                {
                    "part": row["part"],
                    "year": row["year"],
                    "issue_number": row["issue_number"],
                    "act_numbers": json.loads(row["act_numbers_json"]),
                    "act_count": row["act_count"],
                    "status": row["status"],
                    "issue_path": row["issue_path"],
                    "issue_r2_key": self._to_r2_key(row["issue_path"]),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ),
        )

    def _export_acts(
        self,
        connection: sqlite3.Connection,
        *,
        acts_path: Path,
        subjects_path: Path,
        act_subjects_path: Path,
    ) -> dict[str, int]:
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
        acts_count = 0
        act_subject_count = 0
        subjects: dict[str, dict[str, Any]] = {}

        with acts_path.open("w", encoding="utf-8") as acts_handle, act_subjects_path.open("w", encoding="utf-8") as act_subjects_handle:
            for row in rows:
                acts_handle.write(json.dumps(self._act_row_to_payload(row), ensure_ascii=False))
                acts_handle.write("\n")
                acts_count += 1

                for subject in self._extract_subjects(row):
                    subjects.setdefault(subject["subject_iri"], subject)
                    act_subjects_handle.write(
                        json.dumps(
                            {
                                "part": row["part"],
                                "year": row["year"],
                                "issue_number": row["issue_number"],
                                "act_number": row["act_number"],
                                "subject_iri": subject["subject_iri"],
                            },
                            ensure_ascii=False,
                        )
                    )
                    act_subjects_handle.write("\n")
                    act_subject_count += 1

        self._write_ndjson(
            subjects_path,
            (subjects[key] for key in sorted(subjects)),
        )

        return {
            "acts": acts_count,
            "subjects": len(subjects),
            "act_subjects": act_subject_count,
        }

    def _export_act_links(self, connection: sqlite3.Connection, path: Path) -> int:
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
        return self._write_ndjson(
            path,
            (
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
            ),
        )

    def _export_year_indexes(self, connection: sqlite3.Connection, path: Path) -> int:
        rows = connection.execute(
            """
            SELECT year, file_format, path, fetched_at
            FROM year_indexes
            ORDER BY year, file_format
            """
        )
        return self._write_ndjson(
            path,
            (
                {
                    "year": row["year"],
                    "file_format": row["file_format"],
                    "path": row["path"],
                    "r2_key": self._to_r2_key(row["path"]),
                    "fetched_at": row["fetched_at"],
                }
                for row in rows
            ),
        )

    def _act_row_to_payload(self, row: sqlite3.Row) -> dict[str, Any]:
        embodiments = json.loads(row["embodiments_json"])
        normalized_embodiments = tuple(
            ActEmbodiment(
                iri=str(item.get("iri") or ""),
                media_type=item.get("media_type"),
            )
            for item in embodiments
        )
        return {
            "part": row["part"],
            "year": row["year"],
            "issue_number": row["issue_number"],
            "act_number": row["act_number"],
            "position": row["position"],
            "eli": row["eli"],
            "title": row["title"],
            "document_type_iri": row["document_type_iri"],
            "passed_by_iri": row["passed_by_iri"],
            "publication_date": row["publication_date"],
            "document_date": row["document_date"],
            "pdf_url": row["pdf_url"],
            "canonical_url": derive_canonical_url(
                row["pdf_url"],
                normalized_embodiments,
            ),
            "amendment_kind": row["amendment_kind"],
            "target_title_guess": row["target_title_guess"],
            "resolved_target_eli": row["resolved_target_eli"],
            "resolved_target_title": row["resolved_target_title"],
            "resolution_confidence": row["resolution_confidence"],
            "resolution_method": row["resolution_method"],
            "source_layer": "structured" if int(row["year"]) >= 2015 else "legacy",
            "raw_r2_key": self._to_r2_key(row["raw_path"]),
            "embodiments_json": json.dumps(embodiments, ensure_ascii=False),
            "has_pdf": bool(row["pdf_url"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def _extract_subjects(self, row: sqlite3.Row) -> list[dict[str, Any]]:
        try:
            graph = json.loads(row["raw_jsonld_json"])
        except json.JSONDecodeError:
            return []

        act_resource = next(
            (
                item
                for item in graph
                if isinstance(item, dict) and item.get("@id") == row["eli"]
            ),
            None,
        )
        if not act_resource:
            return []

        subject_refs = act_resource.get("http://data.europa.eu/eli/ontology#is_about", [])
        subjects: list[dict[str, Any]] = []
        seen: set[str] = set()
        for subject_ref in subject_refs:
            if not isinstance(subject_ref, dict):
                continue
            subject_iri = subject_ref.get("@id")
            if not isinstance(subject_iri, str) or not subject_iri or subject_iri in seen:
                continue
            seen.add(subject_iri)
            scheme = self._subject_scheme(subject_iri)
            subjects.append(
                {
                    "subject_iri": subject_iri,
                    "scheme": scheme,
                    "label": None,
                    "slug": self._subject_slug(scheme, subject_iri),
                }
            )
        return subjects

    @staticmethod
    def _issue_seed_row(payload: dict[str, Any]) -> dict[str, Any]:
        row = dict(payload)
        row["act_numbers_json"] = json.dumps(payload["act_numbers"], ensure_ascii=False)
        row.pop("act_numbers", None)
        return row

    @staticmethod
    def _identity_row(payload: dict[str, Any]) -> dict[str, Any]:
        return payload

    @staticmethod
    def _subject_scheme(subject_iri: str) -> str:
        if "eurovoc.europa.eu" in subject_iri:
            return "eurovoc"
        if "/nn-index-terms/" in subject_iri:
            return "nn_index_terms"
        if "/nn-legal-area/" in subject_iri:
            return "nn_legal_area"
        if "/nn-content-type/" in subject_iri:
            return "nn_content_type"
        return "unknown"

    @staticmethod
    def _subject_slug(scheme: str, subject_iri: str) -> str:
        tail = subject_iri.rstrip("/").rsplit("/", 1)[-1]
        safe_tail = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in tail).strip("-")
        return f"{scheme}-{safe_tail}".lower()

    @staticmethod
    def _source_eli_from_row(row: sqlite3.Row) -> str:
        segment = "sluzbeni" if row["source_part"] == "SL" else "medunarodni"
        return (
            f"https://narodne-novine.nn.hr/eli/{segment}/"
            f"{row['source_year']}/{row['source_issue_number']}/{row['source_act_number']}"
        )

    @staticmethod
    def _write_ndjson(path: Path, rows: Any) -> int:
        count = 0
        with path.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False))
                handle.write("\n")
                count += 1
        return count

    @staticmethod
    def _to_r2_key(path_value: str | None) -> str | None:
        if not path_value:
            return None
        normalized = path_value.replace("\\", "/")
        return normalized[5:] if normalized.startswith("data/") else normalized

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _write_table_seed_sql(
        self,
        *,
        json_path: Path,
        sql_path: Path,
        table: str,
        columns: tuple[str, ...],
        row_mapper: Any,
        rows_per_insert: int,
        max_statement_bytes: int,
    ) -> Path:
        batch: list[tuple[Any, ...]] = []
        statements: list[str] = []
        prefix = f"INSERT OR REPLACE INTO {table} ({', '.join(columns)})\nVALUES\n"
        current_bytes = len(prefix.encode("utf-8")) + 1

        with json_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                payload = row_mapper(json.loads(line))
                row = tuple(payload.get(column) for column in columns)
                row_sql = "(" + ", ".join(self._sql_literal(value) for value in row) + ")"
                row_bytes = len(row_sql.encode("utf-8")) + 2
                if batch and (
                    len(batch) >= rows_per_insert
                    or current_bytes + row_bytes > max_statement_bytes
                ):
                    statements.append(
                        self._insert_statement(table=table, columns=columns, rows=batch)
                    )
                    batch = []
                    current_bytes = len(prefix.encode("utf-8")) + 1

                batch.append(row)
                current_bytes += row_bytes

        if batch:
            statements.append(
                self._insert_statement(table=table, columns=columns, rows=batch)
            )

        sql_path.write_text("\n".join(statements) + "\n", encoding="utf-8")
        return sql_path

    def _insert_statement(
        self,
        *,
        table: str,
        columns: tuple[str, ...],
        rows: Iterable[tuple[Any, ...]],
    ) -> str:
        values_sql = ",\n".join(
            "(" + ", ".join(self._sql_literal(value) for value in row) + ")"
            for row in rows
        )
        return (
            f"INSERT OR REPLACE INTO {table} ({', '.join(columns)})\n"
            f"VALUES\n{values_sql};"
        )

    @staticmethod
    def _sql_literal(value: Any) -> str:
        if value is None:
            return "NULL"
        if isinstance(value, bool):
            return "1" if value else "0"
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            return repr(value)
        return "'" + str(value).replace("'", "''") + "'"
