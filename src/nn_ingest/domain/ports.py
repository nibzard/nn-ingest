from __future__ import annotations

from typing import Any
from pathlib import Path
from typing import Protocol

from nn_ingest.domain.models import ActIdentifier, ActMetadata, GazettePart, StoredActRecord


class GazetteCatalog(Protocol):
    def list_years(self) -> list[int]: ...

    def list_editions(self, part: GazettePart, year: int) -> list[int]: ...

    def list_acts(self, part: GazettePart, year: int, issue_number: int) -> list[str]: ...

    def get_act_metadata(
        self,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
    ) -> ActMetadata: ...

    def fetch_year_index(self, year: int, file_format: str) -> bytes: ...


class ArtifactStore(Protocol):
    def write_issue_manifest(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_numbers: tuple[str, ...],
        act_count: int,
        completed: bool,
    ) -> Path: ...

    def write_act(self, act: ActMetadata) -> Path: ...

    def write_year_index(self, year: int, file_format: str, content: bytes) -> Path: ...


class MetadataRepository(Protocol):
    def issue_is_complete(self, part: GazettePart, year: int, issue_number: int) -> bool: ...

    def upsert_issue_manifest(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_numbers: tuple[str, ...],
        issue_path: str | None = None,
        status: str = "partial",
    ) -> None: ...

    def missing_act_numbers(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_numbers: tuple[str, ...],
    ) -> list[str]: ...

    def save_act(self, *, act: ActMetadata, position: int, raw_path: str | None) -> None: ...

    def refresh_stored_act(
        self,
        *,
        act: ActMetadata,
        position: int,
        raw_path: str | None,
    ) -> None: ...

    def mark_issue_complete(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        issue_path: str | None,
    ) -> None: ...

    def save_year_index(self, *, year: int, file_format: str, path: str) -> None: ...

    def list_acts_for_git_materialization(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        only_unmaterialized: bool = True,
        limit: int | None = None,
    ) -> list[StoredActRecord]: ...

    def mark_git_materialized(
        self,
        *,
        identifier: ActIdentifier,
        commit_sha: str,
    ) -> None: ...

    def resolve_amendments(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        force: bool = False,
        limit: int | None = None,
    ) -> int: ...

    def rebuild_graph_links(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        limit: int | None = None,
    ) -> int: ...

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
    ) -> dict[str, Any]: ...

    def export_graph_links(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        relation_types: tuple[str, ...] | None = None,
        local_only: bool = False,
        limit: int | None = None,
    ) -> list[dict[str, Any]]: ...

    def get_amendment_chain(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
        relation_types: tuple[str, ...] | None = None,
    ) -> dict[str, Any]: ...

    def get_status(self) -> dict[str, int]: ...
