from __future__ import annotations

from collections import deque
import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from nn_ingest.domain.models import (
    ActEmbodiment,
    ActIdentifier,
    ActLink,
    ActMetadata,
    AmendmentHint,
    AmendmentKind,
    AmendmentResolution,
    GazettePart,
    GraphRelationType,
    StoredActRecord,
)
from nn_ingest.domain.normalization import normalize_act_metadata
from nn_ingest.domain.title_matching import normalize_title, title_similarity_score
from nn_ingest.domain.ports import MetadataRepository


class SqliteMetadataRepository(MetadataRepository):
    _GRAPH_RELATIONS: tuple[tuple[str, GraphRelationType], ...] = (
        ("http://data.europa.eu/eli/ontology#amends", GraphRelationType.AMENDS),
        ("http://data.europa.eu/eli/ontology#amended_by", GraphRelationType.AMENDED_BY),
        ("http://data.europa.eu/eli/ontology#changes", GraphRelationType.CHANGES),
        ("http://data.europa.eu/eli/ontology#changed_by", GraphRelationType.CHANGED_BY),
        ("http://data.europa.eu/eli/ontology#corrects", GraphRelationType.CORRECTS),
        ("http://data.europa.eu/eli/ontology#corrected_by", GraphRelationType.CORRECTED_BY),
        ("http://data.europa.eu/eli/ontology#repeals", GraphRelationType.REPEALS),
        ("http://data.europa.eu/eli/ontology#repealed_by", GraphRelationType.REPEALED_BY),
        ("http://data.europa.eu/eli/ontology#based_on", GraphRelationType.BASED_ON),
    )

    def __init__(self, path: Path) -> None:
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self._path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._initialize()

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "SqliteMetadataRepository":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def issue_is_complete(self, part: GazettePart, year: int, issue_number: int) -> bool:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT status
                FROM issues
                WHERE part = ? AND year = ? AND issue_number = ?
                """,
                (part.value, year, issue_number),
            ).fetchone()
        return bool(row and row["status"] == "complete")

    def upsert_issue_manifest(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_numbers: tuple[str, ...],
        issue_path: str | None = None,
        status: str = "partial",
    ) -> None:
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO issues (part, year, issue_number, act_numbers_json, act_count, status, issue_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(part, year, issue_number) DO UPDATE SET
                    act_numbers_json = excluded.act_numbers_json,
                    act_count = excluded.act_count,
                    status = excluded.status,
                    issue_path = COALESCE(excluded.issue_path, issues.issue_path),
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    part.value,
                    year,
                    issue_number,
                    json.dumps(list(act_numbers), ensure_ascii=False),
                    len(act_numbers),
                    status,
                    issue_path,
                ),
            )
            self._connection.commit()

    def missing_act_numbers(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_numbers: tuple[str, ...],
    ) -> list[str]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT act_number
                FROM acts
                WHERE part = ? AND year = ? AND issue_number = ?
                """,
                (part.value, year, issue_number),
            ).fetchall()
        existing = {row["act_number"] for row in rows}
        return [act_number for act_number in act_numbers if act_number not in existing]

    def save_act(self, *, act: ActMetadata, position: int, raw_path: str | None) -> None:
        normalized_act = normalize_act_metadata(act)
        serialized = self._serialize_act(normalized_act)

        with self._lock:
            self._connection.execute(
                """
                INSERT INTO acts (
                    part, year, issue_number, act_number, position, eli, title,
                    document_type_iri, passed_by_iri, publication_date, document_date,
                    pdf_url, amendment_kind, target_title_guess, embodiments_json,
                    raw_jsonld_json, raw_path
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(part, year, issue_number, act_number) DO UPDATE SET
                    position = excluded.position,
                    eli = excluded.eli,
                    title = excluded.title,
                    document_type_iri = excluded.document_type_iri,
                    passed_by_iri = excluded.passed_by_iri,
                    publication_date = excluded.publication_date,
                    document_date = excluded.document_date,
                    pdf_url = excluded.pdf_url,
                    amendment_kind = excluded.amendment_kind,
                    target_title_guess = excluded.target_title_guess,
                    embodiments_json = excluded.embodiments_json,
                    raw_jsonld_json = excluded.raw_jsonld_json,
                    raw_path = excluded.raw_path,
                    resolved_target_eli = NULL,
                    resolved_target_title = NULL,
                    resolution_confidence = NULL,
                    resolution_method = NULL,
                    git_commit_sha = NULL,
                    git_materialized_at = NULL,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    normalized_act.identifier.part.value,
                    normalized_act.identifier.year,
                    normalized_act.identifier.issue_number,
                    normalized_act.identifier.act_number,
                    position,
                    normalized_act.eli,
                    normalized_act.title,
                    normalized_act.document_type_iri,
                    normalized_act.passed_by_iri,
                    normalized_act.publication_date,
                    normalized_act.document_date,
                    normalized_act.pdf_url,
                    serialized["amendment_kind"],
                    serialized["target_title_guess"],
                    serialized["embodiments_json"],
                    serialized["raw_jsonld_json"],
                    raw_path,
                ),
            )
            self._replace_act_links_locked(normalized_act)
            self._refresh_link_targets_for_eli_locked(normalized_act.eli)
            self._connection.commit()

    def refresh_stored_act(
        self,
        *,
        act: ActMetadata,
        position: int,
        raw_path: str | None,
    ) -> None:
        normalized_act = normalize_act_metadata(act)
        serialized = self._serialize_act(normalized_act)

        with self._lock:
            self._connection.execute(
                """
                UPDATE acts
                SET position = ?,
                    eli = ?,
                    title = ?,
                    document_type_iri = ?,
                    passed_by_iri = ?,
                    publication_date = ?,
                    document_date = ?,
                    pdf_url = ?,
                    amendment_kind = ?,
                    target_title_guess = ?,
                    embodiments_json = ?,
                    raw_jsonld_json = ?,
                    raw_path = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE part = ? AND year = ? AND issue_number = ? AND act_number = ?
                """,
                (
                    position,
                    normalized_act.eli,
                    normalized_act.title,
                    normalized_act.document_type_iri,
                    normalized_act.passed_by_iri,
                    normalized_act.publication_date,
                    normalized_act.document_date,
                    normalized_act.pdf_url,
                    serialized["amendment_kind"],
                    serialized["target_title_guess"],
                    serialized["embodiments_json"],
                    serialized["raw_jsonld_json"],
                    raw_path,
                    normalized_act.identifier.part.value,
                    normalized_act.identifier.year,
                    normalized_act.identifier.issue_number,
                    normalized_act.identifier.act_number,
                ),
            )
            self._replace_act_links_locked(normalized_act)
            self._refresh_link_targets_for_eli_locked(normalized_act.eli)
            self._connection.commit()

    def mark_issue_complete(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        issue_path: str | None,
    ) -> None:
        with self._lock:
            self._connection.execute(
                """
                UPDATE issues
                SET status = 'complete',
                    issue_path = COALESCE(?, issue_path),
                    updated_at = CURRENT_TIMESTAMP
                WHERE part = ? AND year = ? AND issue_number = ?
                """,
                (issue_path, part.value, year, issue_number),
            )
            self._connection.commit()

    def save_year_index(self, *, year: int, file_format: str, path: str) -> None:
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO year_indexes (year, file_format, path)
                VALUES (?, ?, ?)
                ON CONFLICT(year, file_format) DO UPDATE SET
                    path = excluded.path,
                    fetched_at = CURRENT_TIMESTAMP
                """,
                (year, file_format, path),
            )
            self._connection.commit()

    def list_acts_for_git_materialization(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        only_unmaterialized: bool = True,
        limit: int | None = None,
    ) -> list[StoredActRecord]:
        clauses: list[str] = []
        params: list[object] = []
        if part:
            clauses.append("part = ?")
            params.append(part.value)
        if year is not None:
            clauses.append("year = ?")
            params.append(year)
        if issue_number is not None:
            clauses.append("issue_number = ?")
            params.append(issue_number)
        if only_unmaterialized:
            clauses.append("git_commit_sha IS NULL")

        query = """
            SELECT *
            FROM acts
        """
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += """
            ORDER BY
                COALESCE(publication_date, document_date, ''),
                year,
                issue_number,
                position,
                act_number
        """
        if limit is not None:
            query += f" LIMIT {int(limit)}"

        with self._lock:
            rows = self._connection.execute(query, params).fetchall()
        return [self._row_to_stored_act(row) for row in rows]

    def mark_git_materialized(
        self,
        *,
        identifier: ActIdentifier,
        commit_sha: str,
    ) -> None:
        with self._lock:
            self._connection.execute(
                """
                UPDATE acts
                SET git_commit_sha = ?,
                    git_materialized_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
                WHERE part = ? AND year = ? AND issue_number = ? AND act_number = ?
                """,
                (
                    commit_sha,
                    identifier.part.value,
                    identifier.year,
                    identifier.issue_number,
                    identifier.act_number,
                ),
            )
            self._connection.commit()

    def resolve_amendments(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        force: bool = False,
        limit: int | None = None,
    ) -> int:
        clauses = ["amendment_kind IS NOT NULL"]
        params: list[object] = []
        if part is not None:
            clauses.append("part = ?")
            params.append(part.value)
        if year is not None:
            clauses.append("year = ?")
            params.append(year)
        if issue_number is not None:
            clauses.append("issue_number = ?")
            params.append(issue_number)
        if not force:
            clauses.append("resolved_target_eli IS NULL")

        query = """
            SELECT *
            FROM acts
            WHERE """ + " AND ".join(clauses) + """
            ORDER BY COALESCE(publication_date, document_date, ''), year, issue_number, position
        """
        if limit is not None:
            query += f" LIMIT {int(limit)}"

        with self._lock:
            amendment_rows = self._connection.execute(query, params).fetchall()

        resolved_count = 0
        for row in amendment_rows:
            candidate = self._find_best_resolution(row)
            if not candidate and force:
                with self._lock:
                    self._connection.execute(
                        """
                        UPDATE acts
                        SET resolved_target_eli = NULL,
                            resolved_target_title = NULL,
                            resolution_confidence = NULL,
                            resolution_method = NULL,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE part = ? AND year = ? AND issue_number = ? AND act_number = ?
                        """,
                        (row["part"], row["year"], row["issue_number"], row["act_number"]),
                    )
                    self._connection.commit()
                continue
            if not candidate:
                continue
            with self._lock:
                self._connection.execute(
                    """
                    UPDATE acts
                    SET resolved_target_eli = ?,
                        resolved_target_title = ?,
                        resolution_confidence = ?,
                        resolution_method = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE part = ? AND year = ? AND issue_number = ? AND act_number = ?
                    """,
                    (
                        candidate["eli"],
                        candidate["title"],
                        candidate["confidence"],
                        candidate["method"],
                        row["part"],
                        row["year"],
                        row["issue_number"],
                        row["act_number"],
                    ),
                )
                self._connection.commit()
            resolved_count += 1
        return resolved_count

    def rebuild_graph_links(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        limit: int | None = None,
    ) -> int:
        clauses: list[str] = []
        params: list[object] = []
        if part is not None:
            clauses.append("part = ?")
            params.append(part.value)
        if year is not None:
            clauses.append("year = ?")
            params.append(year)
        if issue_number is not None:
            clauses.append("issue_number = ?")
            params.append(issue_number)

        query = """
            SELECT *
            FROM acts
        """
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += """
            ORDER BY year, issue_number, position, act_number
        """
        if limit is not None:
            query += f" LIMIT {int(limit)}"

        with self._lock:
            rows = self._connection.execute(query, params).fetchall()
        if not rows:
            return 0

        with self._lock:
            if clauses:
                delete_query = """
                    DELETE FROM act_links
                """
                delete_clauses: list[str] = []
                delete_params: list[object] = []
                if part is not None:
                    delete_clauses.append("source_part = ?")
                    delete_params.append(part.value)
                if year is not None:
                    delete_clauses.append("source_year = ?")
                    delete_params.append(year)
                if issue_number is not None:
                    delete_clauses.append("source_issue_number = ?")
                    delete_params.append(issue_number)
                if delete_clauses:
                    delete_query += " WHERE " + " AND ".join(delete_clauses)
                self._connection.execute(delete_query, delete_params)
            else:
                self._connection.execute("DELETE FROM act_links")
            self._connection.commit()

        batch_size = 250
        for index in range(0, len(rows), batch_size):
            batch = rows[index : index + batch_size]
            with self._lock:
                for row in batch:
                    record = self._row_to_stored_act(row)
                    self._replace_act_links_locked(record.metadata)
                self._connection.commit()

        with self._lock:
            self._refresh_all_link_targets_locked()
            self._connection.commit()
            return self._count_graph_links(part=part, year=year, issue_number=issue_number)

    def get_act_lineage(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
        depth: int = 1,
        include_incoming: bool = True,
        include_outgoing: bool = True,
    ) -> dict[str, Any]:
        with self._lock:
            root = self._connection.execute(
                """
                SELECT *
                FROM acts
                WHERE part = ? AND year = ? AND issue_number = ? AND act_number = ?
                LIMIT 1
                """,
                (part.value, year, issue_number, act_number),
            ).fetchone()
            if not root:
                raise ValueError(f"Act not found: {part.value} {year}/{issue_number} {act_number}")

            root_eli = str(root["eli"])
            queue: deque[tuple[str, int]] = deque([(root_eli, 0)])
            seen = {root_eli}
            nodes: dict[str, dict[str, Any]] = {}
            edges: list[dict[str, Any]] = []
            edge_keys: set[tuple[str, str, str, str]] = set()

            while queue:
                current_eli, current_depth = queue.popleft()
                node_row = self._connection.execute(
                    "SELECT * FROM acts WHERE eli = ? LIMIT 1",
                    (current_eli,),
                ).fetchone()
                if node_row and current_eli not in nodes:
                    nodes[current_eli] = self._lineage_node_from_row(node_row)
                if current_depth >= depth:
                    continue

                if include_outgoing:
                    outgoing_rows = self._connection.execute(
                        """
                        SELECT *
                        FROM act_links
                        WHERE source_part = ?
                          AND source_year = ?
                          AND source_issue_number = ?
                          AND source_act_number = ?
                        ORDER BY relation_type, target_eli
                        """,
                        (
                            node_row["part"],
                            node_row["year"],
                            node_row["issue_number"],
                            node_row["act_number"],
                        ),
                    ).fetchall() if node_row else []
                    for link_row in outgoing_rows:
                        edge = self._lineage_edge_from_outgoing_row(link_row)
                        edge_key = (
                            edge["source_eli"],
                            edge["relation_type"],
                            edge["target_eli"],
                            edge["direction"],
                        )
                        if edge_key not in edge_keys:
                            edges.append(edge)
                            edge_keys.add(edge_key)
                        target_eli = edge["target_eli"]
                        if edge["target_local"] and target_eli not in seen:
                            seen.add(target_eli)
                            queue.append((target_eli, current_depth + 1))
                            target_row = self._connection.execute(
                                "SELECT * FROM acts WHERE eli = ? LIMIT 1",
                                (target_eli,),
                            ).fetchone()
                            if target_row:
                                nodes[target_eli] = self._lineage_node_from_row(target_row)
                        elif target_eli not in nodes:
                            nodes[target_eli] = {
                                "eli": target_eli,
                                "title": edge["target_title"],
                                "part": edge["target_part"],
                                "year": edge["target_year"],
                                "issue_number": edge["target_issue_number"],
                                "act_number": edge["target_act_number"],
                                "local": edge["target_local"],
                            }

                if include_incoming:
                    incoming_rows = self._connection.execute(
                        """
                        SELECT *
                        FROM act_links
                        WHERE target_eli = ?
                        ORDER BY relation_type, source_year, source_issue_number, source_act_number
                        """,
                        (current_eli,),
                    ).fetchall()
                    for link_row in incoming_rows:
                        edge = self._lineage_edge_from_incoming_row(link_row)
                        edge_key = (
                            edge["source_eli"],
                            edge["relation_type"],
                            edge["target_eli"],
                            edge["direction"],
                        )
                        if edge_key not in edge_keys:
                            edges.append(edge)
                            edge_keys.add(edge_key)
                        source_eli = edge["source_eli"]
                        if source_eli not in nodes:
                            source_row = self._connection.execute(
                                """
                                SELECT *
                                FROM acts
                                WHERE part = ? AND year = ? AND issue_number = ? AND act_number = ?
                                LIMIT 1
                                """,
                                (
                                    link_row["source_part"],
                                    link_row["source_year"],
                                    link_row["source_issue_number"],
                                    link_row["source_act_number"],
                                ),
                            ).fetchone()
                            if source_row:
                                nodes[source_eli] = self._lineage_node_from_row(source_row)
                        if source_eli not in seen:
                            seen.add(source_eli)
                            queue.append((source_eli, current_depth + 1))

        return {
            "root": nodes[root_eli],
            "depth": depth,
            "include_incoming": include_incoming,
            "include_outgoing": include_outgoing,
            "nodes": sorted(nodes.values(), key=lambda item: (item.get("year") or 0, item.get("issue_number") or 0, item.get("act_number") or "")),
            "edges": edges,
        }

    def export_graph_links(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        relation_types: tuple[str, ...] | None = None,
        local_only: bool = False,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[object] = []
        if part is not None:
            clauses.append("source_part = ?")
            params.append(part.value)
        if year is not None:
            clauses.append("source_year = ?")
            params.append(year)
        if issue_number is not None:
            clauses.append("source_issue_number = ?")
            params.append(issue_number)
        if local_only:
            clauses.append("target_part IS NOT NULL")
        if relation_types:
            placeholders = ", ".join("?" for _ in relation_types)
            clauses.append(f"relation_type IN ({placeholders})")
            params.extend(relation_types)

        query = """
            SELECT *
            FROM act_links
        """
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += """
            ORDER BY source_year, source_issue_number, source_act_number, relation_type, target_eli
        """
        if limit is not None:
            query += f" LIMIT {int(limit)}"

        with self._lock:
            rows = self._connection.execute(query, params).fetchall()
        return [self._export_link_row(row) for row in rows]

    def get_amendment_chain(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
        relation_types: tuple[str, ...] | None = None,
    ) -> dict[str, Any]:
        supported_relations = (
            GraphRelationType.AMENDS.value,
            GraphRelationType.CHANGES.value,
            GraphRelationType.CORRECTS.value,
            GraphRelationType.REPEALS.value,
        )
        effective_relations = relation_types or supported_relations
        invalid_relations = sorted(set(effective_relations) - set(supported_relations))
        if invalid_relations:
            raise ValueError(
                "amendment-chain only supports direct modifier relations: "
                + ", ".join(supported_relations)
                + f" (got: {', '.join(invalid_relations)})"
            )
        placeholders = ", ".join("?" for _ in effective_relations)

        with self._lock:
            root = self._connection.execute(
                """
                SELECT *
                FROM acts
                WHERE part = ? AND year = ? AND issue_number = ? AND act_number = ?
                LIMIT 1
                """,
                (part.value, year, issue_number, act_number),
            ).fetchone()
            if not root:
                raise ValueError(f"Act not found: {part.value} {year}/{issue_number} {act_number}")

            root_payload = self._lineage_node_from_row(root)
            rows = self._connection.execute(
                f"""
                SELECT
                    links.source_part,
                    links.source_year,
                    links.source_issue_number,
                    links.source_act_number,
                    links.target_eli,
                    acts.eli AS source_eli,
                    acts.title AS source_title,
                    acts.publication_date AS source_publication_date,
                    acts.document_date AS source_document_date,
                    acts.document_type_iri AS source_document_type_iri,
                    acts.amendment_kind AS source_amendment_kind,
                    GROUP_CONCAT(DISTINCT links.relation_type) AS relation_types
                FROM act_links AS links
                JOIN acts
                  ON acts.part = links.source_part
                 AND acts.year = links.source_year
                 AND acts.issue_number = links.source_issue_number
                 AND acts.act_number = links.source_act_number
                WHERE links.target_eli = ?
                  AND links.relation_type IN ({placeholders})
                GROUP BY
                    links.source_part,
                    links.source_year,
                    links.source_issue_number,
                    links.source_act_number,
                    links.target_eli,
                    acts.eli,
                    acts.title,
                    acts.publication_date,
                    acts.document_date,
                    acts.document_type_iri,
                    acts.amendment_kind
                ORDER BY
                    COALESCE(acts.publication_date, acts.document_date, ''),
                    links.source_year,
                    links.source_issue_number,
                    links.source_act_number
                """,
                (root["eli"], *effective_relations),
            ).fetchall()

        events = [
            {
                "source_eli": row["source_eli"],
                "source_part": row["source_part"],
                "source_year": row["source_year"],
                "source_issue_number": row["source_issue_number"],
                "source_act_number": row["source_act_number"],
                "source_title": row["source_title"],
                "source_publication_date": row["source_publication_date"],
                "source_document_date": row["source_document_date"],
                "source_document_type_iri": row["source_document_type_iri"],
                "source_amendment_kind": row["source_amendment_kind"],
                "relation_types": sorted(filter(None, str(row["relation_types"]).split(","))),
            }
            for row in rows
        ]
        return {
            "root": root_payload,
            "relation_types": list(effective_relations),
            "event_count": len(events),
            "events": events,
        }

    def get_status(self) -> dict[str, int]:
        with self._lock:
            issues_total = self._scalar("SELECT COUNT(*) FROM issues")
            issues_complete = self._scalar("SELECT COUNT(*) FROM issues WHERE status = 'complete'")
            acts_total = self._scalar("SELECT COUNT(*) FROM acts")
            amendments_total = self._scalar("SELECT COUNT(*) FROM acts WHERE amendment_kind IS NOT NULL")
            amendments_resolved = self._scalar("SELECT COUNT(*) FROM acts WHERE resolved_target_eli IS NOT NULL")
            graph_links_total = self._scalar("SELECT COUNT(*) FROM act_links")
            graph_links_local_targets = self._scalar(
                "SELECT COUNT(*) FROM act_links WHERE target_part IS NOT NULL"
            )
            git_materialized = self._scalar("SELECT COUNT(*) FROM acts WHERE git_commit_sha IS NOT NULL")
            year_indexes = self._scalar("SELECT COUNT(*) FROM year_indexes")
        return {
            "issues_total": issues_total,
            "issues_complete": issues_complete,
            "issues_partial": issues_total - issues_complete,
            "acts_total": acts_total,
            "amendments_total": amendments_total,
            "amendments_resolved": amendments_resolved,
            "amendments_unresolved": amendments_total - amendments_resolved,
            "graph_links_total": graph_links_total,
            "graph_links_local_targets": graph_links_local_targets,
            "git_materialized": git_materialized,
            "year_indexes": year_indexes,
        }

    def _initialize(self) -> None:
        with self._lock:
            self._connection.executescript(
                """
                PRAGMA journal_mode = WAL;

                CREATE TABLE IF NOT EXISTS issues (
                    part TEXT NOT NULL,
                    year INTEGER NOT NULL,
                    issue_number INTEGER NOT NULL,
                    act_numbers_json TEXT NOT NULL,
                    act_count INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'partial',
                    issue_path TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (part, year, issue_number)
                );

                CREATE TABLE IF NOT EXISTS acts (
                    part TEXT NOT NULL,
                    year INTEGER NOT NULL,
                    issue_number INTEGER NOT NULL,
                    act_number TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    eli TEXT NOT NULL,
                    title TEXT NOT NULL,
                    document_type_iri TEXT,
                    passed_by_iri TEXT,
                    publication_date TEXT,
                    document_date TEXT,
                    pdf_url TEXT,
                    amendment_kind TEXT,
                    target_title_guess TEXT,
                    resolved_target_eli TEXT,
                    resolved_target_title TEXT,
                    resolution_confidence TEXT,
                    resolution_method TEXT,
                    embodiments_json TEXT NOT NULL,
                    raw_jsonld_json TEXT NOT NULL,
                    raw_path TEXT,
                    git_commit_sha TEXT,
                    git_materialized_at TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (part, year, issue_number, act_number)
                );

                CREATE TABLE IF NOT EXISTS year_indexes (
                    year INTEGER NOT NULL,
                    file_format TEXT NOT NULL,
                    path TEXT NOT NULL,
                    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (year, file_format)
                );

                CREATE TABLE IF NOT EXISTS act_links (
                    source_part TEXT NOT NULL,
                    source_year INTEGER NOT NULL,
                    source_issue_number INTEGER NOT NULL,
                    source_act_number TEXT NOT NULL,
                    relation_type TEXT NOT NULL,
                    target_eli TEXT NOT NULL,
                    target_title TEXT,
                    target_part TEXT,
                    target_year INTEGER,
                    target_issue_number INTEGER,
                    target_act_number TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (
                        source_part,
                        source_year,
                        source_issue_number,
                        source_act_number,
                        relation_type,
                        target_eli
                    )
                );

                CREATE INDEX IF NOT EXISTS idx_acts_publication
                    ON acts (publication_date, year, issue_number, position);
                CREATE INDEX IF NOT EXISTS idx_acts_eli
                    ON acts (eli);
                CREATE INDEX IF NOT EXISTS idx_act_links_target_eli
                    ON act_links (target_eli);
                CREATE INDEX IF NOT EXISTS idx_act_links_source
                    ON act_links (source_part, source_year, source_issue_number, source_act_number);
                """
            )
            self._ensure_column("acts", "resolved_target_eli", "TEXT")
            self._ensure_column("acts", "resolved_target_title", "TEXT")
            self._ensure_column("acts", "resolution_confidence", "TEXT")
            self._ensure_column("acts", "resolution_method", "TEXT")
            self._connection.commit()

    @staticmethod
    def _row_to_stored_act(row: sqlite3.Row) -> StoredActRecord:
        amendment_hint = None
        if row["amendment_kind"]:
            amendment_hint = AmendmentHint(
                kind=AmendmentKind(row["amendment_kind"]),
                target_title_guess=row["target_title_guess"],
            )
        amendment_resolution = None
        if row["resolved_target_eli"]:
            amendment_resolution = AmendmentResolution(
                target_eli=row["resolved_target_eli"],
                target_title=row["resolved_target_title"],
                confidence=row["resolution_confidence"],
                method=row["resolution_method"],
            )

        embodiments = tuple(
            ActEmbodiment(iri=item["iri"], media_type=item.get("media_type"))
            for item in json.loads(row["embodiments_json"])
        )
        metadata = ActMetadata(
            identifier=ActIdentifier(
                part=GazettePart(row["part"]),
                year=row["year"],
                issue_number=row["issue_number"],
                act_number=row["act_number"],
            ),
            eli=row["eli"],
            title=row["title"],
            document_type_iri=row["document_type_iri"],
            passed_by_iri=row["passed_by_iri"],
            publication_date=row["publication_date"],
            document_date=row["document_date"],
            pdf_url=row["pdf_url"],
            amendment_hint=amendment_hint,
            embodiments=embodiments,
            raw_jsonld=tuple(json.loads(row["raw_jsonld_json"])),
        )
        return StoredActRecord(
            metadata=metadata,
            position=row["position"],
            raw_path=row["raw_path"],
            git_commit_sha=row["git_commit_sha"],
            git_materialized_at=row["git_materialized_at"],
            amendment_resolution=amendment_resolution,
        )

    def _find_best_resolution(self, row: sqlite3.Row) -> dict[str, str] | None:
        explicit = self._find_graph_resolution(row)
        if explicit:
            return explicit

        target_guess = row["target_title_guess"]
        if not target_guess:
            return None
        normalized_target = normalize_title(target_guess)
        if not normalized_target:
            return None

        publication_cutoff = row["publication_date"] or row["document_date"] or "9999-12-31"
        with self._lock:
            candidates = self._connection.execute(
                """
                SELECT eli, title, amendment_kind
                FROM acts
                WHERE part = ?
                  AND COALESCE(publication_date, document_date, '') <= ?
                  AND NOT (part = ? AND year = ? AND issue_number = ? AND act_number = ?)
                """,
                (
                    row["part"],
                    publication_cutoff,
                    row["part"],
                    row["year"],
                    row["issue_number"],
                    row["act_number"],
                ),
            ).fetchall()

        best: dict[str, str] | None = None
        best_score = 0.0
        for candidate in candidates:
            normalized_candidate = normalize_title(candidate["title"])
            if candidate["amendment_kind"] is not None:
                continue
            if not normalized_candidate:
                continue
            if normalized_candidate == normalized_target:
                score = 1.0
                confidence = "high"
                method = "normalized_exact"
            elif normalized_candidate in normalized_target or normalized_target in normalized_candidate:
                score = title_similarity_score(target_guess, candidate["title"])
                if score < 0.85:
                    continue
                confidence = "medium"
                method = "normalized_contains"
            else:
                continue
            if score <= best_score:
                continue
            best = {
                "eli": candidate["eli"],
                "title": candidate["title"],
                "confidence": confidence,
                "method": method,
            }
            best_score = score
        return best

    def _find_graph_resolution(self, row: sqlite3.Row) -> dict[str, str] | None:
        relation_methods = {
            GraphRelationType.AMENDS.value: "eli_relation_amends",
            GraphRelationType.CHANGES.value: "eli_relation_changes",
            GraphRelationType.CORRECTS.value: "eli_relation_corrects",
            GraphRelationType.REPEALS.value: "eli_relation_repeals",
        }
        with self._lock:
            links = self._connection.execute(
                """
                SELECT relation_type, target_eli, target_title
                FROM act_links
                WHERE source_part = ?
                  AND source_year = ?
                  AND source_issue_number = ?
                  AND source_act_number = ?
                  AND relation_type IN (?, ?, ?, ?)
                  AND target_title IS NOT NULL
                ORDER BY relation_type, target_eli
                """,
                (
                    row["part"],
                    row["year"],
                    row["issue_number"],
                    row["act_number"],
                    GraphRelationType.AMENDS.value,
                    GraphRelationType.CHANGES.value,
                    GraphRelationType.CORRECTS.value,
                    GraphRelationType.REPEALS.value,
                ),
            ).fetchall()
        for link in links:
            method = relation_methods.get(link["relation_type"])
            if not method:
                continue
            return {
                "eli": link["target_eli"],
                "title": link["target_title"],
                "confidence": "high",
                "method": method,
            }
        return None

    def _replace_act_links_locked(self, act: ActMetadata) -> None:
        identifier = act.identifier
        self._connection.execute(
            """
            DELETE FROM act_links
            WHERE source_part = ? AND source_year = ? AND source_issue_number = ? AND source_act_number = ?
            """,
            (
                identifier.part.value,
                identifier.year,
                identifier.issue_number,
                identifier.act_number,
            ),
        )
        for link in self._extract_links(act):
            self._connection.execute(
                """
                INSERT INTO act_links (
                    source_part, source_year, source_issue_number, source_act_number,
                    relation_type, target_eli, target_title, target_part, target_year,
                    target_issue_number, target_act_number
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(
                    source_part, source_year, source_issue_number, source_act_number, relation_type, target_eli
                ) DO UPDATE SET
                    target_title = excluded.target_title,
                    target_part = excluded.target_part,
                    target_year = excluded.target_year,
                    target_issue_number = excluded.target_issue_number,
                    target_act_number = excluded.target_act_number,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    link.source.part.value,
                    link.source.year,
                    link.source.issue_number,
                    link.source.act_number,
                    link.relation_type.value,
                    link.target_eli,
                    link.target_title,
                    link.target_identifier.part.value if link.target_identifier else None,
                    link.target_identifier.year if link.target_identifier else None,
                    link.target_identifier.issue_number if link.target_identifier else None,
                    link.target_identifier.act_number if link.target_identifier else None,
                ),
            )

    def _refresh_link_targets_for_eli_locked(self, target_eli: str) -> None:
        self._connection.execute(
            """
            UPDATE act_links
            SET target_title = (
                    SELECT title
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                target_part = (
                    SELECT part
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                target_year = (
                    SELECT year
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                target_issue_number = (
                    SELECT issue_number
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                target_act_number = (
                    SELECT act_number
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                updated_at = CURRENT_TIMESTAMP
            WHERE target_eli = ?
            """,
            (target_eli,),
        )

    def _refresh_all_link_targets_locked(self) -> None:
        self._connection.execute(
            """
            UPDATE act_links
            SET target_title = (
                    SELECT title
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                target_part = (
                    SELECT part
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                target_year = (
                    SELECT year
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                target_issue_number = (
                    SELECT issue_number
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                target_act_number = (
                    SELECT act_number
                    FROM acts
                    WHERE acts.eli = act_links.target_eli
                    LIMIT 1
                ),
                updated_at = CURRENT_TIMESTAMP
            """
        )

    def _extract_links(self, act: ActMetadata) -> list[ActLink]:
        resources = self._graph_resources(act.raw_jsonld)
        act_resource = resources.get(act.eli)
        if not act_resource:
            return []

        links: list[ActLink] = []
        for field, relation_type in self._GRAPH_RELATIONS:
            for target_eli in self._read_graph_ids(act_resource, field):
                links.append(
                    ActLink(
                        source=act.identifier,
                        relation_type=relation_type,
                        target_eli=target_eli,
                    )
                )
        return links

    @staticmethod
    def _lineage_node_from_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "eli": row["eli"],
            "title": row["title"],
            "part": row["part"],
            "year": row["year"],
            "issue_number": row["issue_number"],
            "act_number": row["act_number"],
            "publication_date": row["publication_date"],
            "document_date": row["document_date"],
            "document_type_iri": row["document_type_iri"],
            "local": True,
        }

    @staticmethod
    def _lineage_edge_from_outgoing_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "direction": "outgoing",
            "source_eli": SqliteMetadataRepository._source_eli_from_link_row(row),
            "source_part": row["source_part"],
            "source_year": row["source_year"],
            "source_issue_number": row["source_issue_number"],
            "source_act_number": row["source_act_number"],
            "relation_type": row["relation_type"],
            "target_eli": row["target_eli"],
            "target_title": row["target_title"],
            "target_part": row["target_part"],
            "target_year": row["target_year"],
            "target_issue_number": row["target_issue_number"],
            "target_act_number": row["target_act_number"],
            "target_local": row["target_part"] is not None,
        }

    @staticmethod
    def _lineage_edge_from_incoming_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "direction": "incoming",
            "source_eli": SqliteMetadataRepository._source_eli_from_link_row(row),
            "source_part": row["source_part"],
            "source_year": row["source_year"],
            "source_issue_number": row["source_issue_number"],
            "source_act_number": row["source_act_number"],
            "relation_type": row["relation_type"],
            "target_eli": row["target_eli"],
            "target_title": row["target_title"],
            "target_part": row["target_part"],
            "target_year": row["target_year"],
            "target_issue_number": row["target_issue_number"],
            "target_act_number": row["target_act_number"],
            "target_local": row["target_part"] is not None,
        }

    @staticmethod
    def _export_link_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "source_part": row["source_part"],
            "source_year": row["source_year"],
            "source_issue_number": row["source_issue_number"],
            "source_act_number": row["source_act_number"],
            "source_eli": SqliteMetadataRepository._source_eli_from_link_row(row),
            "relation_type": row["relation_type"],
            "target_eli": row["target_eli"],
            "target_title": row["target_title"],
            "target_part": row["target_part"],
            "target_year": row["target_year"],
            "target_issue_number": row["target_issue_number"],
            "target_act_number": row["target_act_number"],
            "target_local": row["target_part"] is not None,
        }

    @staticmethod
    def _source_eli_from_link_row(row: sqlite3.Row) -> str:
        part = GazettePart(row["source_part"])
        return f"https://narodne-novine.nn.hr/eli/{part.eli_segment}/{row['source_year']}/{row['source_issue_number']}/{row['source_act_number']}"

    @staticmethod
    def _graph_resources(raw_jsonld_json: str | tuple[dict[str, Any], ...] | list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        graph = json.loads(raw_jsonld_json) if isinstance(raw_jsonld_json, str) else list(raw_jsonld_json)
        resources: dict[str, dict[str, Any]] = {}
        for item in graph:
            if isinstance(item, dict) and item.get("@id"):
                resources[str(item["@id"])] = item
        return resources

    @staticmethod
    def _read_graph_ids(resource: dict[str, Any], field: str) -> list[str]:
        values = resource.get(field, [])
        ids: list[str] = []
        for value in values:
            if isinstance(value, dict) and value.get("@id"):
                ids.append(str(value["@id"]))
        return ids

    @staticmethod
    def _serialize_act(act: ActMetadata) -> dict[str, str | None]:
        return {
            "embodiments_json": json.dumps(
                [{"iri": item.iri, "media_type": item.media_type} for item in act.embodiments],
                ensure_ascii=False,
            ),
            "raw_jsonld_json": json.dumps(list(act.raw_jsonld), ensure_ascii=False),
            "amendment_kind": act.amendment_hint.kind.value if act.amendment_hint else None,
            "target_title_guess": act.amendment_hint.target_title_guess if act.amendment_hint else None,
        }

    def _ensure_column(self, table: str, column: str, column_type: str) -> None:
        existing = {
            row["name"]
            for row in self._connection.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if column not in existing:
            self._connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {column_type}")

    def _scalar(self, query: str) -> int:
        return int(self._connection.execute(query).fetchone()[0])

    def _count_graph_links(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
    ) -> int:
        clauses: list[str] = []
        params: list[object] = []
        if part is not None:
            clauses.append("source_part = ?")
            params.append(part.value)
        if year is not None:
            clauses.append("source_year = ?")
            params.append(year)
        if issue_number is not None:
            clauses.append("source_issue_number = ?")
            params.append(issue_number)

        query = "SELECT COUNT(*) FROM act_links"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        return int(self._connection.execute(query, params).fetchone()[0])
