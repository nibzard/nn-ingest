from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from nn_ingest.domain.heuristics import infer_amendment_hint
from nn_ingest.domain.normalization import normalize_act_metadata
from nn_ingest.domain.models import ActMetadata, GazettePart
from nn_ingest.domain.ports import ArtifactStore, GazetteCatalog, MetadataRepository
from nn_ingest.infrastructure.api_snapshot import ApiSnapshotExporter
from nn_ingest.infrastructure.git_repo import GitMaterializer
from nn_ingest.infrastructure.hf_snapshot import HfDatasetExporter
from nn_ingest.infrastructure.legacy_issuer_resolver import LegacyIssuerBackfillStats, LegacyIssuerResolver, YearIndexIssuerLookup

CatalogFactory = Callable[[], GazetteCatalog]


class CrawlIssueService:
    def __init__(
        self,
        *,
        catalog_factory: CatalogFactory,
        artifact_store: ArtifactStore,
        metadata_repository: MetadataRepository,
    ) -> None:
        self._catalog_factory = catalog_factory
        self._artifact_store = artifact_store
        self._metadata_repository = metadata_repository

    def run(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        workers: int = 4,
        force: bool = False,
    ) -> Path:
        with self._catalog_factory() as catalog:
            act_numbers = tuple(catalog.list_acts(part=part, year=year, issue_number=issue_number))

        issue_manifest_path = self._artifact_store.write_issue_manifest(
            part=part,
            year=year,
            issue_number=issue_number,
            act_numbers=act_numbers,
            act_count=len(act_numbers),
            completed=False,
        )
        self._metadata_repository.upsert_issue_manifest(
            part=part,
            year=year,
            issue_number=issue_number,
            act_numbers=act_numbers,
            issue_path=str(issue_manifest_path),
            status="partial",
        )

        if force:
            missing_act_numbers = list(act_numbers)
        else:
            missing_act_numbers = self._metadata_repository.missing_act_numbers(
                part=part,
                year=year,
                issue_number=issue_number,
                act_numbers=act_numbers,
            )

        positions = {act_number: index for index, act_number in enumerate(act_numbers, start=1)}
        errors: list[str] = []

        if missing_act_numbers:
            with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
                futures = {
                    executor.submit(self._fetch_act, part, year, issue_number, act_number): act_number
                    for act_number in missing_act_numbers
                }
                for future in as_completed(futures):
                    act_number = futures[future]
                    try:
                        act = future.result()
                    except Exception as exc:
                        errors.append(f"{act_number}: {exc}")
                        continue
                    raw_path = self._artifact_store.write_act(act)
                    self._metadata_repository.save_act(
                        act=act,
                        position=positions[act_number],
                        raw_path=str(raw_path),
                    )

        remaining_missing = self._metadata_repository.missing_act_numbers(
            part=part,
            year=year,
            issue_number=issue_number,
            act_numbers=act_numbers,
        )
        completed = not remaining_missing and not errors
        issue_manifest_path = self._artifact_store.write_issue_manifest(
            part=part,
            year=year,
            issue_number=issue_number,
            act_numbers=act_numbers,
            act_count=len(act_numbers),
            completed=completed,
        )
        if completed:
            self._metadata_repository.mark_issue_complete(
                part=part,
                year=year,
                issue_number=issue_number,
                issue_path=str(issue_manifest_path),
            )
            self._metadata_repository.resolve_amendments(
                part=part,
                year=year,
                issue_number=issue_number,
                force=force,
            )
        else:
            self._metadata_repository.upsert_issue_manifest(
                part=part,
                year=year,
                issue_number=issue_number,
                act_numbers=act_numbers,
                issue_path=str(issue_manifest_path),
                status="partial",
            )

        if errors:
            raise RuntimeError("Issue crawl incomplete: " + "; ".join(errors))

        return issue_manifest_path.parent

    def _fetch_act(self, part: GazettePart, year: int, issue_number: int, act_number: str) -> ActMetadata:
        with self._catalog_factory() as catalog:
            act = catalog.get_act_metadata(
                part=part,
                year=year,
                issue_number=issue_number,
                act_number=act_number,
            )
        return ActMetadata(
            identifier=act.identifier,
            eli=act.eli,
            title=act.title,
            document_type_iri=act.document_type_iri,
            passed_by_iri=act.passed_by_iri,
            publication_date=act.publication_date,
            document_date=act.document_date,
            pdf_url=act.pdf_url,
            amendment_hint=infer_amendment_hint(act.title),
            embodiments=act.embodiments,
            raw_jsonld=act.raw_jsonld,
        )


class CrawlYearService:
    def __init__(
        self,
        *,
        catalog_factory: CatalogFactory,
        artifact_store: ArtifactStore,
        metadata_repository: MetadataRepository,
    ) -> None:
        self._catalog_factory = catalog_factory
        self._metadata_repository = metadata_repository
        self._issue_service = CrawlIssueService(
            catalog_factory=catalog_factory,
            artifact_store=artifact_store,
            metadata_repository=metadata_repository,
        )

    def run(
        self,
        *,
        part: GazettePart,
        year: int,
        workers: int = 4,
        force: bool = False,
    ) -> list[Path]:
        with self._catalog_factory() as catalog:
            edition_numbers = catalog.list_editions(part=part, year=year)

        outputs: list[Path] = []
        errors: list[str] = []
        for number in edition_numbers:
            if not force and self._metadata_repository.issue_is_complete(part=part, year=year, issue_number=number):
                continue
            try:
                output = self._issue_service.run(
                    part=part,
                    year=year,
                    issue_number=number,
                    workers=workers,
                    force=force,
                )
            except Exception as exc:
                errors.append(f"{year}/{number}: {exc}")
                continue
            outputs.append(output)
        if errors:
            raise RuntimeError("Year crawl completed with errors: " + " | ".join(errors))
        return outputs


class FetchYearIndexService:
    def __init__(
        self,
        *,
        catalog_factory: CatalogFactory,
        artifact_store: ArtifactStore,
        metadata_repository: MetadataRepository,
    ) -> None:
        self._catalog_factory = catalog_factory
        self._artifact_store = artifact_store
        self._metadata_repository = metadata_repository

    def run(self, *, year: int, file_format: str) -> Path:
        with self._catalog_factory() as catalog:
            content = catalog.fetch_year_index(year=year, file_format=file_format)
        output = self._artifact_store.write_year_index(year=year, file_format=file_format, content=content)
        self._metadata_repository.save_year_index(year=year, file_format=file_format, path=str(output))
        return output


class MaterializeGitService:
    def __init__(
        self,
        *,
        metadata_repository: MetadataRepository,
        materializer: GitMaterializer,
    ) -> None:
        self._metadata_repository = metadata_repository
        self._materializer = materializer

    def run(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        limit: int | None = None,
        force: bool = False,
    ) -> list[str]:
        records = self._metadata_repository.list_acts_for_git_materialization(
            part=part,
            year=year,
            issue_number=issue_number,
            only_unmaterialized=not force,
            limit=limit,
        )
        shas: list[str] = []
        for record in records:
            sha = self._materializer.materialize(record)
            self._metadata_repository.mark_git_materialized(
                identifier=record.metadata.identifier,
                commit_sha=sha,
            )
            shas.append(sha)
        return shas


class NormalizeMetadataService:
    def __init__(
        self,
        *,
        artifact_store: ArtifactStore,
        metadata_repository: MetadataRepository,
    ) -> None:
        self._artifact_store = artifact_store
        self._metadata_repository = metadata_repository

    def run(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        limit: int | None = None,
    ) -> int:
        records = self._metadata_repository.list_acts_for_git_materialization(
            part=part,
            year=year,
            issue_number=issue_number,
            only_unmaterialized=False,
            limit=limit,
        )
        normalized_count = 0
        for record in records:
            normalized_metadata = normalize_act_metadata(record.metadata)
            raw_path = self._artifact_store.write_act(normalized_metadata)
            self._metadata_repository.refresh_stored_act(
                act=normalized_metadata,
                position=record.position,
                raw_path=str(raw_path),
            )
            normalized_count += 1
        return normalized_count


class RebuildGraphLinksService:
    def __init__(self, *, metadata_repository: MetadataRepository) -> None:
        self._metadata_repository = metadata_repository

    def run(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        limit: int | None = None,
    ) -> int:
        return self._metadata_repository.rebuild_graph_links(
            part=part,
            year=year,
            issue_number=issue_number,
            limit=limit,
        )


class ActLineageService:
    def __init__(self, *, metadata_repository: MetadataRepository) -> None:
        self._metadata_repository = metadata_repository

    def run(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
        depth: int = 1,
        include_incoming: bool = True,
        include_outgoing: bool = True,
    ) -> dict:
        return self._metadata_repository.get_act_lineage(
            part=part,
            year=year,
            issue_number=issue_number,
            act_number=act_number,
            depth=depth,
            include_incoming=include_incoming,
            include_outgoing=include_outgoing,
        )


class ExportGraphLinksService:
    def __init__(self, *, metadata_repository: MetadataRepository) -> None:
        self._metadata_repository = metadata_repository

    def run(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        relation_types: tuple[str, ...] | None = None,
        local_only: bool = False,
        limit: int | None = None,
    ) -> list[dict]:
        return self._metadata_repository.export_graph_links(
            part=part,
            year=year,
            issue_number=issue_number,
            relation_types=relation_types,
            local_only=local_only,
            limit=limit,
        )


class AmendmentChainService:
    def __init__(self, *, metadata_repository: MetadataRepository) -> None:
        self._metadata_repository = metadata_repository

    def run(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_number: str,
        relation_types: tuple[str, ...] | None = None,
    ) -> dict:
        return self._metadata_repository.get_amendment_chain(
            part=part,
            year=year,
            issue_number=issue_number,
            act_number=act_number,
            relation_types=relation_types,
        )


class ResolveAmendmentsService:
    def __init__(self, *, metadata_repository: MetadataRepository) -> None:
        self._metadata_repository = metadata_repository

    def run(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        force: bool = False,
        limit: int | None = None,
    ) -> int:
        return self._metadata_repository.resolve_amendments(
            part=part,
            year=year,
            issue_number=issue_number,
            force=force,
            limit=limit,
        )


class StatusService:
    def __init__(self, *, metadata_repository: MetadataRepository) -> None:
        self._metadata_repository = metadata_repository

    def run(self) -> dict[str, int]:
        return self._metadata_repository.get_status()


class BackfillLegacyIssuersService:
    def __init__(
        self,
        *,
        artifact_store: ArtifactStore,
        metadata_repository: MetadataRepository,
        issuer_lookup: YearIndexIssuerLookup,
        issuer_resolver: LegacyIssuerResolver,
    ) -> None:
        self._artifact_store = artifact_store
        self._metadata_repository = metadata_repository
        self._issuer_lookup = issuer_lookup
        self._issuer_resolver = issuer_resolver

    def run(
        self,
        *,
        part: GazettePart | None = None,
        year: int | None = None,
        issue_number: int | None = None,
        limit: int | None = None,
        force: bool = False,
    ) -> LegacyIssuerBackfillStats:
        records = self._metadata_repository.list_acts_for_git_materialization(
            part=part,
            year=year,
            issue_number=issue_number,
            only_unmaterialized=False,
            limit=limit,
        )
        scanned = 0
        updated = 0
        unresolved = 0
        skipped_with_existing_iri = 0
        skipped_no_issuer = 0

        for record in records:
            identifier = record.metadata.identifier
            if identifier.year >= 2015:
                continue
            scanned += 1
            if record.metadata.passed_by_iri and not force:
                skipped_with_existing_iri += 1
                continue
            issuer = self._issuer_lookup.get_issuer(
                year=identifier.year,
                issue_number=identifier.issue_number,
                act_number=identifier.act_number,
            )
            if not issuer or issuer == "-":
                skipped_no_issuer += 1
                continue
            passed_by_iri = self._issuer_resolver.resolve(issuer)
            if not passed_by_iri:
                unresolved += 1
                continue
            refreshed_act = ActMetadata(
                identifier=record.metadata.identifier,
                eli=record.metadata.eli,
                title=record.metadata.title,
                document_type_iri=record.metadata.document_type_iri,
                passed_by_iri=passed_by_iri,
                publication_date=record.metadata.publication_date,
                document_date=record.metadata.document_date,
                pdf_url=record.metadata.pdf_url,
                amendment_hint=record.metadata.amendment_hint,
                embodiments=record.metadata.embodiments,
                raw_jsonld=record.metadata.raw_jsonld,
            )
            raw_path = self._artifact_store.write_act(refreshed_act)
            self._metadata_repository.refresh_stored_act(
                act=refreshed_act,
                position=record.position,
                raw_path=str(raw_path),
            )
            updated += 1

        return LegacyIssuerBackfillStats(
            scanned=scanned,
            updated=updated,
            unresolved=unresolved,
            skipped_with_existing_iri=skipped_with_existing_iri,
            skipped_no_issuer=skipped_no_issuer,
        )


class PublishApiSnapshotService:
    def __init__(self, *, db_path: Path) -> None:
        self._exporter = ApiSnapshotExporter(db_path)

    def run(self, *, output_dir: Path) -> dict:
        return self._exporter.export(output_dir)


class BuildApiImportSqlService:
    def __init__(self, *, db_path: Path) -> None:
        self._exporter = ApiSnapshotExporter(db_path)

    def run(
        self,
        *,
        snapshot_dir: Path,
        sql_dir: Path,
        rows_per_insert: int = 100,
        max_statement_bytes: int = 90_000,
    ) -> dict:
        return self._exporter.build_d1_seed_sql(
            snapshot_dir=snapshot_dir,
            sql_dir=sql_dir,
            rows_per_insert=rows_per_insert,
            max_statement_bytes=max_statement_bytes,
        )


class PublishHfSnapshotService:
    def __init__(self, *, db_path: Path) -> None:
        self._exporter = HfDatasetExporter(db_path)

    def run(self, *, output_dir: Path) -> dict:
        return self._exporter.export(output_dir)
