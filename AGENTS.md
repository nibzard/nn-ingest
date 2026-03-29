# AGENTS.md

## Purpose

This repo is `nn-ingest`, a metadata-first crawler and local graph builder for Narodne novine.

It currently does three important things:

- ingests archive metadata across two source surfaces
- stores normalized metadata in SQLite
- exposes graph-style legal queries like lineage and amendment chains

## Current Architectural Direction

Use a monorepo.

Planned shape:

- keep Python ingest/publish logic in this repo
- add the public Cloudflare Worker API in this repo
- keep shared schema and docs in this repo

Do not treat the API as a separate product repo unless there is a very strong reason.

## Current Recommendation For Serving

- Worker in TypeScript
- D1 for serving relational data
- R2 for raw act JSON, yearly indexes, and later text artifacts
- Python stays the offline ingest and publish runtime

FastAPI on Cloudflare Workers is not the default plan.

## Key Facts

- archive span: `1990-2026`
- current local snapshot is about `217 MB`
- current local snapshot has about `74,965` acts and `37,183` graph links
- current local data is `SL` only
- project is metadata-first, not yet a consolidated-law engine

## Important Files

- `README.md`
  - project overview and CLI workflows
- `src/nn_ingest/cli.py`
  - current CLI entrypoints
- `src/nn_ingest/application/services.py`
  - application services for crawl, rebuild, lineage, amendment chain, status
- `src/nn_ingest/infrastructure/sqlite_repository.py`
  - SQLite schema and core query logic
- `src/nn_ingest/domain/models.py`
  - main domain models
- `docs/api-serving-spec.md`
  - current API and deployment direction
- `docs/network-science-product-strategy.md`
  - network-science framing, LLM enrichment direction, and product strategy

## Existing Query Surface

The most important existing queries are already implemented in SQLite-backed services:

- `status`
- `lineage`
- `export-links`
- `amendment-chain`

Start there before inventing new abstractions.

## Current Public API Surface

The Worker currently serves:

- `/`
- `/openapi.json`
- `/docs`
- `/swagger`
- `/v1/health`
- `/v1/status`
- `/v1/issues`
- `/v1/issues/{part}/{year}/{issue}`
- `/v1/issues/{part}/{year}/{issue}/acts`
- `/v1/acts`
- `/v1/acts/{part}/{year}/{issue}/{act}`
- `/v1/subjects`
- `/v1/subjects/{slug}`
- `/v1/subjects/{slug}/acts`

## Important Data Model Notes

- `acts` is the primary serving entity
- `act_links` contains first-class legal relations
- amendment resolution is stored on `acts`
- raw JSON-LD is preserved per act
- the raw graph contains richer data like `is_about`, but that is not yet normalized into first-class tables

If adding API discovery features, extract and normalize:

- subjects
- issuer labels
- document type labels

## Working Norms

- preserve the existing Python package unless there is a clear migration plan
- prefer incremental extensions over repo-wide rewrites
- keep ingestion and public serving as separate runtimes, even though they live in one repo
- keep stable identifiers centered on part/year/issue/act and canonical ELI
- use `pnpm` for the JS/Worker side of the monorepo, not `npm`
- if `pnpm` is not on `PATH`, use `corepack pnpm`
- when adding public API features, document them in `docs/api-serving-spec.md`

## Useful Commands

- `uv sync`
- `corepack pnpm install`
- `uv run nn-ingest status`
- `uv run nn-ingest lineage --year 2026 --number 30 --act 361 --depth 1`
- `uv run nn-ingest amendment-chain --year 2020 --number 1 --act 1`
- `uv run nn-ingest export-links --part SL --relation amends --local-only --limit 100`
- `uv run nn-ingest publish-api-snapshot --output-dir build/api-snapshot`
- `uv run nn-ingest build-api-import-sql --snapshot-dir build/api-snapshot --sql-dir build/api-snapshot/sql`
- `corepack pnpm run api:d1:schema:local`
- `corepack pnpm run api:d1:seed:local`
- `corepack pnpm run api:deploy:staging`
- `corepack pnpm run api:deploy:production`
- `corepack pnpm run api:r2:sync:staging`
- `corepack pnpm run api:r2:sync:production`
- `corepack pnpm run api:release:staging`
- `corepack pnpm run api:release:production`

## First Good Next Steps

If starting a new coding session, likely priorities are:

1. add publish/export logic from local SQLite to serving tables
2. normalize subjects/issuers/document types
3. scaffold `apps/api-worker/`
4. expose `/v1/status`, `/v1/acts`, `/v1/issues`, `/v1/acts/{id}/lineage`, `/v1/acts/{id}/amendment-chain`
