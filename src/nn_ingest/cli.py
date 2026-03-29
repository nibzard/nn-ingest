from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from nn_ingest.application.services import (
    ActLineageService,
    AmendmentChainService,
    BackfillLegacyIssuersService,
    BuildApiImportSqlService,
    CrawlIssueService,
    CrawlYearService,
    ExportGraphLinksService,
    FetchYearIndexService,
    MaterializeGitService,
    NormalizeMetadataService,
    PublishApiSnapshotService,
    PublishHfSnapshotService,
    RebuildGraphLinksService,
    ResolveAmendmentsService,
    StatusService,
)
from nn_ingest.domain.models import GazettePart
from nn_ingest.infrastructure.filesystem import JsonFileArtifactStore
from nn_ingest.infrastructure.git_repo import GitMaterializer
from nn_ingest.infrastructure.nn_api import NnApiCatalog
from nn_ingest.infrastructure.nn_legacy import HybridNnCatalog, LegacySearchCatalog
from nn_ingest.infrastructure.legacy_issuer_resolver import LegacyIssuerResolver, YearIndexIssuerLookup
from nn_ingest.infrastructure.rate_limit import SharedRateLimiter
from nn_ingest.infrastructure.sqlite_repository import SqliteMetadataRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nn-ingest")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--db-path", type=Path, default=Path("data/nn.sqlite3"))
    parser.add_argument("--requests-per-second", type=float, default=3.0)

    subparsers = parser.add_subparsers(dest="command", required=True)

    years = subparsers.add_parser("years", help="List years available through the NN API.")
    years.set_defaults(handler=handle_years)

    crawl_issue = subparsers.add_parser("crawl-issue", help="Crawl one NN issue into the local data directory.")
    crawl_issue.add_argument("--part", choices=[part.value for part in GazettePart], default=GazettePart.SL.value)
    crawl_issue.add_argument("--year", type=int, required=True)
    crawl_issue.add_argument("--number", type=int, required=True)
    crawl_issue.add_argument("--workers", type=int, default=4)
    crawl_issue.add_argument("--force", action="store_true")
    crawl_issue.set_defaults(handler=handle_crawl_issue)

    crawl_year = subparsers.add_parser("crawl-year", help="Crawl all issues for a year.")
    crawl_year.add_argument("--part", choices=[part.value for part in GazettePart], default=GazettePart.SL.value)
    crawl_year.add_argument("--year", type=int, required=True)
    crawl_year.add_argument("--workers", type=int, default=4)
    crawl_year.add_argument("--force", action="store_true")
    crawl_year.set_defaults(handler=handle_crawl_year)

    fetch_year_index = subparsers.add_parser("fetch-year-index", help="Download the NN yearly CSV/XLSX index.")
    fetch_year_index.add_argument("--year", type=int, required=True)
    fetch_year_index.add_argument("--format", choices=["csv", "xlsx"], default="csv")
    fetch_year_index.set_defaults(handler=handle_fetch_year_index)

    resolve_amendments = subparsers.add_parser(
        "resolve-amendments",
        help="Resolve heuristic amendment targets against previously ingested acts.",
    )
    resolve_amendments.add_argument("--part", choices=[part.value for part in GazettePart])
    resolve_amendments.add_argument("--year", type=int)
    resolve_amendments.add_argument("--number", type=int)
    resolve_amendments.add_argument("--limit", type=int)
    resolve_amendments.add_argument("--force", action="store_true")
    resolve_amendments.set_defaults(handler=handle_resolve_amendments)

    materialize_git = subparsers.add_parser("materialize-git", help="Commit stored act metadata into a git repo.")
    materialize_git.add_argument("--repo-dir", type=Path, default=Path("materialized-git"))
    materialize_git.add_argument("--part", choices=[part.value for part in GazettePart])
    materialize_git.add_argument("--year", type=int)
    materialize_git.add_argument("--number", type=int)
    materialize_git.add_argument("--limit", type=int)
    materialize_git.add_argument("--force", action="store_true")
    materialize_git.set_defaults(handler=handle_materialize_git)

    normalize_metadata = subparsers.add_parser(
        "normalize-metadata",
        help="Normalize stored act metadata and rewrite raw JSON artifacts.",
    )
    normalize_metadata.add_argument("--part", choices=[part.value for part in GazettePart])
    normalize_metadata.add_argument("--year", type=int)
    normalize_metadata.add_argument("--number", type=int)
    normalize_metadata.add_argument("--limit", type=int)
    normalize_metadata.set_defaults(handler=handle_normalize_metadata)

    backfill_legacy_issuers = subparsers.add_parser(
        "backfill-legacy-issuers",
        help="Fill missing legacy passed_by_iri values from yearly index issuer text.",
    )
    backfill_legacy_issuers.add_argument("--part", choices=[part.value for part in GazettePart], default=GazettePart.SL.value)
    backfill_legacy_issuers.add_argument("--year", type=int)
    backfill_legacy_issuers.add_argument("--number", type=int)
    backfill_legacy_issuers.add_argument("--limit", type=int)
    backfill_legacy_issuers.add_argument("--force", action="store_true")
    backfill_legacy_issuers.set_defaults(handler=handle_backfill_legacy_issuers)

    rebuild_links = subparsers.add_parser(
        "rebuild-links",
        help="Extract and resolve ELI graph links into first-class SQLite tables.",
    )
    rebuild_links.add_argument("--part", choices=[part.value for part in GazettePart])
    rebuild_links.add_argument("--year", type=int)
    rebuild_links.add_argument("--number", type=int)
    rebuild_links.add_argument("--limit", type=int)
    rebuild_links.set_defaults(handler=handle_rebuild_links)

    lineage = subparsers.add_parser(
        "lineage",
        help="Show incoming/outgoing graph lineage for a single act as JSON.",
    )
    lineage.add_argument("--part", choices=[part.value for part in GazettePart], default=GazettePart.SL.value)
    lineage.add_argument("--year", type=int, required=True)
    lineage.add_argument("--number", type=int, required=True)
    lineage.add_argument("--act", required=True)
    lineage.add_argument("--depth", type=int, default=1)
    lineage.add_argument("--incoming", action="store_true")
    lineage.add_argument("--outgoing", action="store_true")
    lineage.set_defaults(handler=handle_lineage)

    export_links = subparsers.add_parser(
        "export-links",
        help="Export graph links as JSON.",
    )
    export_links.add_argument("--part", choices=[part.value for part in GazettePart])
    export_links.add_argument("--year", type=int)
    export_links.add_argument("--number", type=int)
    export_links.add_argument("--relation", action="append")
    export_links.add_argument("--local-only", action="store_true")
    export_links.add_argument("--limit", type=int)
    export_links.set_defaults(handler=handle_export_links)

    amendment_chain = subparsers.add_parser(
        "amendment-chain",
        help="Show direct modifying acts for one target act in chronological order.",
    )
    amendment_chain.add_argument("--part", choices=[part.value for part in GazettePart], default=GazettePart.SL.value)
    amendment_chain.add_argument("--year", type=int, required=True)
    amendment_chain.add_argument("--number", type=int, required=True)
    amendment_chain.add_argument("--act", required=True)
    amendment_chain.add_argument("--relation", action="append")
    amendment_chain.set_defaults(handler=handle_amendment_chain)

    status = subparsers.add_parser("status", help="Show crawl/materialization status from SQLite.")
    status.set_defaults(handler=handle_status)

    publish_api_snapshot = subparsers.add_parser(
        "publish-api-snapshot",
        help="Export a serving snapshot for the API layer as NDJSON files.",
    )
    publish_api_snapshot.add_argument("--output-dir", type=Path, default=Path("build/api-snapshot"))
    publish_api_snapshot.set_defaults(handler=handle_publish_api_snapshot)

    publish_hf_snapshot = subparsers.add_parser(
        "publish-hf-snapshot",
        help="Export a Hugging Face-friendly dataset snapshot as Parquet files.",
    )
    publish_hf_snapshot.add_argument("--output-dir", type=Path, default=Path("build/hf-dataset"))
    publish_hf_snapshot.set_defaults(handler=handle_publish_hf_snapshot)

    build_api_import_sql = subparsers.add_parser(
        "build-api-import-sql",
        help="Build D1 seed SQL files from a published API snapshot.",
    )
    build_api_import_sql.add_argument("--snapshot-dir", type=Path, default=Path("build/api-snapshot"))
    build_api_import_sql.add_argument("--sql-dir", type=Path, default=Path("build/api-snapshot/sql"))
    build_api_import_sql.add_argument("--rows-per-insert", type=int, default=100)
    build_api_import_sql.add_argument("--max-statement-bytes", type=int, default=90000)
    build_api_import_sql.set_defaults(handler=handle_build_api_import_sql)

    return parser


def handle_years(args: argparse.Namespace) -> int:
    rate_limiter = SharedRateLimiter(requests_per_second=args.requests_per_second)
    with build_catalog(rate_limiter, args.requests_per_second) as catalog:
        years = catalog.list_years()
    print(json.dumps(years, ensure_ascii=False, indent=2))
    return 0


def handle_crawl_issue(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        artifact_store = JsonFileArtifactStore(root=args.data_dir)
        rate_limiter = SharedRateLimiter(requests_per_second=args.requests_per_second)
        service = CrawlIssueService(
            catalog_factory=lambda: build_catalog(rate_limiter, args.requests_per_second),
            artifact_store=artifact_store,
            metadata_repository=repository,
        )
        output = service.run(
            part=GazettePart(args.part),
            year=args.year,
            issue_number=args.number,
            workers=args.workers,
            force=args.force,
        )
    print(output)
    return 0


def handle_crawl_year(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        artifact_store = JsonFileArtifactStore(root=args.data_dir)
        rate_limiter = SharedRateLimiter(requests_per_second=args.requests_per_second)
        service = CrawlYearService(
            catalog_factory=lambda: build_catalog(rate_limiter, args.requests_per_second),
            artifact_store=artifact_store,
            metadata_repository=repository,
        )
        outputs = service.run(
            part=GazettePart(args.part),
            year=args.year,
            workers=args.workers,
            force=args.force,
        )
    for output in outputs:
        print(output)
    return 0


def handle_fetch_year_index(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        artifact_store = JsonFileArtifactStore(root=args.data_dir)
        rate_limiter = SharedRateLimiter(requests_per_second=args.requests_per_second)
        service = FetchYearIndexService(
            catalog_factory=lambda: build_catalog(rate_limiter, args.requests_per_second),
            artifact_store=artifact_store,
            metadata_repository=repository,
        )
        output = service.run(year=args.year, file_format=args.format)
    print(output)
    return 0


def handle_materialize_git(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        service = MaterializeGitService(
            metadata_repository=repository,
            materializer=GitMaterializer(args.repo_dir),
        )
        shas = service.run(
            part=GazettePart(args.part) if args.part else None,
            year=args.year,
            issue_number=args.number,
            limit=args.limit,
            force=args.force,
        )
    for sha in shas:
        print(sha)
    return 0


def handle_normalize_metadata(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        artifact_store = JsonFileArtifactStore(root=args.data_dir)
        service = NormalizeMetadataService(
            artifact_store=artifact_store,
            metadata_repository=repository,
        )
        normalized_count = service.run(
            part=GazettePart(args.part) if args.part else None,
            year=args.year,
            issue_number=args.number,
            limit=args.limit,
        )
    print(normalized_count)
    return 0


def handle_rebuild_links(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        service = RebuildGraphLinksService(metadata_repository=repository)
        link_count = service.run(
            part=GazettePart(args.part) if args.part else None,
            year=args.year,
            issue_number=args.number,
            limit=args.limit,
        )
    print(link_count)
    return 0


def handle_backfill_legacy_issuers(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        artifact_store = JsonFileArtifactStore(root=args.data_dir)
        service = BackfillLegacyIssuersService(
            artifact_store=artifact_store,
            metadata_repository=repository,
            issuer_lookup=YearIndexIssuerLookup(index_dir=args.data_dir / "indexes"),
            issuer_resolver=LegacyIssuerResolver.build_from_local_data(
                db_path=args.db_path,
                index_dir=args.data_dir / "indexes",
            ),
        )
        stats = service.run(
            part=GazettePart(args.part) if args.part else None,
            year=args.year,
            issue_number=args.number,
            limit=args.limit,
            force=args.force,
        )
    print(json.dumps(asdict(stats), ensure_ascii=False, indent=2))
    return 0


def handle_lineage(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        service = ActLineageService(metadata_repository=repository)
        include_incoming = args.incoming or not args.outgoing
        include_outgoing = args.outgoing or not args.incoming
        payload = service.run(
            part=GazettePart(args.part),
            year=args.year,
            issue_number=args.number,
            act_number=args.act,
            depth=max(1, args.depth),
            include_incoming=include_incoming,
            include_outgoing=include_outgoing,
        )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def handle_export_links(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        service = ExportGraphLinksService(metadata_repository=repository)
        payload = service.run(
            part=GazettePart(args.part) if args.part else None,
            year=args.year,
            issue_number=args.number,
            relation_types=tuple(args.relation) if args.relation else None,
            local_only=args.local_only,
            limit=args.limit,
        )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def handle_amendment_chain(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        service = AmendmentChainService(metadata_repository=repository)
        payload = service.run(
            part=GazettePart(args.part),
            year=args.year,
            issue_number=args.number,
            act_number=args.act,
            relation_types=tuple(args.relation) if args.relation else None,
        )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def handle_resolve_amendments(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        service = ResolveAmendmentsService(metadata_repository=repository)
        resolved_count = service.run(
            part=GazettePart(args.part) if args.part else None,
            year=args.year,
            issue_number=args.number,
            force=args.force,
            limit=args.limit,
        )
    print(resolved_count)
    return 0


def handle_status(args: argparse.Namespace) -> int:
    with SqliteMetadataRepository(args.db_path) as repository:
        service = StatusService(metadata_repository=repository)
        status = service.run()
    print(json.dumps(status, ensure_ascii=False, indent=2))
    return 0


def handle_publish_api_snapshot(args: argparse.Namespace) -> int:
    service = PublishApiSnapshotService(db_path=args.db_path)
    payload = service.run(output_dir=args.output_dir)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def handle_build_api_import_sql(args: argparse.Namespace) -> int:
    service = BuildApiImportSqlService(db_path=args.db_path)
    payload = service.run(
        snapshot_dir=args.snapshot_dir,
        sql_dir=args.sql_dir,
        rows_per_insert=max(1, args.rows_per_insert),
        max_statement_bytes=max(10_000, args.max_statement_bytes),
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def handle_publish_hf_snapshot(args: argparse.Namespace) -> int:
    service = PublishHfSnapshotService(db_path=args.db_path)
    payload = service.run(output_dir=args.output_dir)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


def build_catalog(rate_limiter: SharedRateLimiter, requests_per_second: float) -> HybridNnCatalog:
    return HybridNnCatalog(
        primary=NnApiCatalog(
            rate_limiter=rate_limiter,
            requests_per_second=requests_per_second,
        ),
        legacy=LegacySearchCatalog(
            rate_limiter=rate_limiter,
            requests_per_second=requests_per_second,
        ),
    )
