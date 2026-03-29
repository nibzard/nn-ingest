# NN API Serving Spec

## Purpose

This document proposes how to serve the collected `nn-ingest` corpus as a public API and how to make the project materially more useful than the original Narodne novine archive.

It is based on the current repository shape:

- hybrid ingest for `1990-2014` legacy archive and `2015+` structured API
- normalized SQLite metadata store
- first-class legal graph links in `act_links`
- amendment resolution state
- raw JSON-LD preserved per act

At the time of writing, the local snapshot is approximately:

- `74,965` acts
- `37,183` graph links
- `13,867` amendment-like acts
- `4,570` resolved amendment targets
- `217 MB` SQLite database

## Product Goal

Expose a stable, queryable legal metadata API that is better than the source archive at:

- cross-year lookup
- graph traversal
- amendment history
- machine-readable filtering
- downstream integration

This should be a read API first, not a text-consolidation engine.

## Non-Goals For V1

- full consolidated law text
- legal interpretation or editorial correctness claims
- arbitrary full-text OCR across the whole corpus
- write APIs for end users

## Recommendation

Use a split architecture:

1. Keep the current Python project as the ingestion and normalization pipeline.
2. Keep the public API in the same repository, using a monorepo layout.
3. Store read-optimized relational data in Cloudflare D1.
4. Store raw act JSON, yearly indexes, and future extracted text artifacts in R2.
5. Use Cron + Queues for refresh, rebuild, and backfill jobs.

## Repository Strategy

Use a monorepo.

Reason:

- the ingest logic, serving schema, and publish logic are tightly coupled
- API work will need direct access to domain knowledge already in this repo
- keeping crawler, publisher, and Worker code together reduces drift
- one repository makes agent sessions, refactors, and schema changes much easier

Recommended target layout:

- `src/nn_ingest/`
  - current Python ingest and normalization package
- `apps/api-worker/`
  - Cloudflare Worker API
- `apps/api-worker/src/`
  - Worker routes, queries, and bindings
- `apps/api-worker/migrations/`
  - D1 migrations
- `docs/`
  - architecture and API documents
- `scripts/`
  - publish/import utilities if they do not belong in the Python package
- `tests/`
  - Python tests
- `apps/api-worker/test/`
  - Worker tests

## Why This Stack

### Best Initial Stack

- `Cloudflare Worker` in TypeScript for the public API
- `D1` for relational query serving
- `R2` for raw objects and large payloads
- `Queues` for asynchronous ingest/import/reindex tasks
- `Cron Triggers` for scheduled refreshes
- optional `KV` for cached hot responses and small lookup maps

### Why Not FastAPI First

FastAPI on Cloudflare Workers is possible, but it is not the best first move here.

Reasons:

- the public API is thin and query-oriented, so TypeScript Worker handlers are simpler
- the data model is already relational and can be served directly with SQL
- the existing Python code is better used offline for crawling and transformation
- keeping ingestion Python and serving TypeScript reduces runtime coupling

FastAPI only becomes attractive if:

- you want to reuse large amounts of Python validation/business logic directly in the serving tier
- you need Python-native libraries in request handling
- you accept higher operational uncertainty versus a plain Worker

## Data Flow

### Offline Pipeline

1. Python crawler fetches NN metadata and legacy index data.
2. Raw outputs continue to land under `data/raw/` and `data/indexes/`.
3. SQLite remains the local build database.
4. A publish job inside the monorepo transforms SQLite rows into serving tables.
5. Publish job uploads:
   - relational serving data to D1
   - raw JSON/index files to R2
   - optional search sidecar data to KV or Vectorize later

### Online Serving

1. Client calls Worker API.
2. Worker reads from D1 for structured queries.
3. Worker optionally resolves raw payload URLs from R2.
4. Worker returns normalized JSON with cursor pagination and cache headers.

## Storage Design

### D1

D1 should hold only serving-critical structured data.

Recommended tables:

- `issues`
- `acts`
- `act_links`
- `year_indexes`
- `issuers`
- `document_types`
- `subjects`
- `act_subjects`
- `publish_snapshots`

### R2

R2 should store:

- raw act JSON
- yearly CSV/XLSX files
- future text extraction outputs
- future PDF manifests or OCR artifacts

Suggested keys:

- `raw/sl/2026/issue-30/acts/361.json`
- `indexes/2026.csv`
- `indexes/2026.xlsx`
- `text/sl/2026/issue-30/acts/361.txt`

### KV

Use only for:

- cached hot responses
- small lookup maps
- generated sitemap or feed fragments

Do not use KV as the primary corpus database.

## Schema Extensions

The current schema is enough for lineage and link export, but not enough for a compelling discovery API.

Add the following derived tables during publish:

### `issuers`

- `issuer_iri` primary key
- `label`
- `slug`

### `document_types`

- `document_type_iri` primary key
- `label`
- `slug`

### `subjects`

- `subject_iri` primary key
- `scheme`
- `label`
- `slug`

### `act_subjects`

- `part`
- `year`
- `issue_number`
- `act_number`
- `subject_iri`

### `publish_snapshots`

- `snapshot_id`
- `published_at`
- `source_db_hash`
- `acts_count`
- `links_count`

## Important Gap To Close

The raw JSON-LD already contains richer fields like `is_about`, but the current persistence layer only extracts legal relation edges into `act_links`.

That means the first schema improvement should be:

1. extract `is_about` subject IRIs
2. extract stable issuer labels
3. normalize document type labels

Without this, the API will be useful for graph traversal but weak for discovery.

## API Design Principles

- versioned under `/v1`
- read-only in V1
- stable identifiers
- cursor pagination for collections
- exact ELI lookup
- low-friction filters for downstream consumers
- source transparency on inferred data

## Identifier Strategy

Use both:

- path identifiers: `{part}/{year}/{issue_number}/{act_number}`
- canonical ELI: `https://narodne-novine.nn.hr/eli/...`

Path IDs are ergonomic for humans. ELI is the durable external identifier.

## Core Response Shapes

### Act Summary

```json
{
  "id": {
    "part": "SL",
    "year": 2026,
    "issue_number": 30,
    "act_number": "361"
  },
  "eli": "https://narodne-novine.nn.hr/eli/sluzbeni/2026/30/361",
  "title": "Naredba o izmjenama ...",
  "document_type": {
    "iri": "https://narodne-novine.nn.hr/resource/authority/document-type/NAREDBA",
    "label": "Naredba",
    "slug": "naredba"
  },
  "issuer": {
    "iri": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/23262",
    "label": "Unknown yet"
  },
  "publication_date": "2026-03-25",
  "document_date": "2026-03-19",
  "pdf_url": "https://narodne-novine.nn.hr/eli/sluzbeni/2026/30/361/hrv/pdf",
  "canonical_url": "https://narodne-novine.nn.hr/eli/sluzbeni/2026/30/361/hrv/pdf",
  "subjects": [],
  "amendment_hint": {
    "kind": "amendment",
    "target_title_guess": "Naredbe o smanjenju brojnog stanja pojedine vrste divljači",
    "confidence": "heuristic"
  },
  "amendment_resolution": {
    "target_eli": "https://narodne-novine.nn.hr/eli/sluzbeni/2025/101/1400",
    "target_title": "Naredba o smanjenju brojnog stanja pojedine vrste divljači",
    "confidence": "high",
    "method": "eli_relation_amends"
  },
  "source": {
    "raw_available": true,
    "raw_path": "raw/sl/2026/issue-30/acts/361.json"
  }
}
```

### Link Edge

```json
{
  "source_eli": "https://narodne-novine.nn.hr/eli/sluzbeni/2026/30/361",
  "relation_type": "amends",
  "target_eli": "https://narodne-novine.nn.hr/eli/sluzbeni/2025/101/1400",
  "target_title": "Naredba o smanjenju brojnog stanja pojedine vrste divljači",
  "target_local": true
}
```

## V1 Endpoints

### Health And Metadata

- `GET /v1/health`
- `GET /v1/status`
- `GET /v1/meta/snapshot`

### Issues

- `GET /v1/issues`
  - filters: `part`, `year`, `status`, `cursor`, `limit`
- `GET /v1/issues/{part}/{year}/{issue_number}`
- `GET /v1/issues/{part}/{year}/{issue_number}/acts`

### Acts

- `GET /v1/acts`
  - filters:
    - `q`
    - `part`
    - `year`
    - `year_from`
    - `year_to`
    - `issue_number`
    - `document_type`
    - `issuer`
    - `subject`
    - `amendment_kind`
    - `has_pdf`
    - `has_local_links`
    - `sort`
    - `cursor`
    - `limit`
- `GET /v1/acts/{part}/{year}/{issue_number}/{act_number}`
- `GET /v1/acts/by-eli?eli=...`
- `GET /v1/acts/{part}/{year}/{issue_number}/{act_number}/raw`

### Graph

- `GET /v1/acts/{part}/{year}/{issue_number}/{act_number}/lineage`
  - params: `depth`, `incoming`, `outgoing`
- `GET /v1/acts/{part}/{year}/{issue_number}/{act_number}/amendment-chain`
- `GET /v1/links`
  - filters:
    - `relation_type`
    - `source_year`
    - `source_part`
    - `target_year`
    - `target_local`
    - `cursor`
    - `limit`

### Facets

- `GET /v1/issuers`
- `GET /v1/issuers/{slug}`
- `GET /v1/document-types`
- `GET /v1/document-types/{slug}`
- `GET /v1/subjects`
- `GET /v1/subjects/{slug}`
- `GET /v1/subjects/{slug}/acts`

### Stats And Feeds

- `GET /v1/stats/overview`
- `GET /v1/stats/top-amended`
- `GET /v1/stats/top-cited-basis`
- `GET /v1/stats/by-year`
- `GET /v1/updates/recent`

## Endpoints That Make The Project Better Than The Source

These are the endpoints that matter strategically:

### `GET /v1/acts/{id}/lineage`

Reason:

- source archive does not present a compact local legal graph around an act

### `GET /v1/acts/{id}/amendment-chain`

Reason:

- source archive does not present a normalized modifier history cleanly

### `GET /v1/stats/top-amended`

Reason:

- creates a corpus-level research view, not just a publication lookup

### `GET /v1/subjects/{slug}/acts`

Reason:

- enables topical discovery across years and archive surfaces

### `GET /v1/updates/recent`

Reason:

- turns the project into a feed source for downstream apps and monitors

## Search Strategy

### V1

Use title-prefix and title-substring search in D1.

This is enough to ship:

- act title search
- issuer filter
- document type filter
- subject filter

### V1.5

Add an FTS-backed sidecar index if D1 query quality is not good enough.

Options:

- D1 FTS if operationally acceptable
- separate SQLite build artifact imported to D1
- external Postgres if ranking and search complexity grow quickly

### V2

Add semantic search only after text extraction exists.

At that point, consider:

- Vectorize for embeddings
- Workers AI or external embeddings provider

Do not make semantic search the first milestone.

## Pagination

Use cursor pagination for all list endpoints.

Cursor should encode the active sort key, for example:

- publication date
- year
- issue number
- act number

Avoid offset pagination for large scans.

## Sorting

Supported sorts for `/v1/acts`:

- `publication_date_desc`
- `publication_date_asc`
- `year_desc`
- `year_asc`
- `title_asc`

Default:

- `publication_date_desc`

## Error Model

Standard JSON error envelope:

```json
{
  "error": {
    "code": "not_found",
    "message": "Act not found",
    "details": {}
  }
}
```

Suggested codes:

- `bad_request`
- `not_found`
- `conflict`
- `rate_limited`
- `internal_error`

## Caching

Cache aggressively for read traffic.

Suggested policy:

- `status`, `stats`, `subjects`, `document-types`, `issuers`: long TTL
- issue and act detail: medium TTL
- raw payload redirects: long TTL
- recent updates feed: short TTL

Use:

- Worker cache for hot GET responses
- ETag on act and issue resources
- snapshot version in response headers

## Rate Limiting

Public API should ship with simple anonymous limits:

- per-IP request limit
- stricter limits on broad list endpoints
- higher limits for API keys later if needed

## Authentication

V1 can be public and unauthenticated.

If abuse appears:

- add optional API keys in KV or D1
- gate bulk export endpoints separately

## Suggested D1 Serving Schema

Minimal V1 indexes:

- `acts(part, year, issue_number, act_number)` primary key
- `acts(eli)` unique
- `acts(publication_date, year, issue_number, act_number)`
- `acts(document_type_iri)`
- `acts(passed_by_iri)`
- `acts(amendment_kind)`
- `act_links(source_part, source_year, source_issue_number, source_act_number)`
- `act_links(target_eli)`
- `act_links(relation_type, source_year)`
- `act_subjects(subject_iri, year)`

## Publish Process

Add a new publish command in this project:

- `uv run nn-ingest publish-api-snapshot`

Responsibilities:

1. read local SQLite
2. produce serving rows
3. enrich labels for issuers/document types/subjects
4. upload raw files to R2 if missing
5. upsert D1 serving tables
6. stamp a new snapshot record

## Implementation Plan

### Phase 1: Serving Data Prep

Add a publish layer in Python that:

- exports `issues`
- exports `acts`
- exports `act_links`
- extracts `subjects` from `raw_jsonld`
- normalizes issuer and document type labels

Deliverable:

- repeatable snapshot export from local SQLite

### Phase 2: Cloudflare API

Build a Worker service with:

- D1 binding
- R2 binding
- `/v1/health`
- `/v1/status`
- `/v1/issues`
- `/v1/acts`
- `/v1/acts/{id}`
- `/v1/acts/{id}/lineage`
- `/v1/acts/{id}/amendment-chain`
- `/v1/links`

Deliverable:

- public read API with stable JSON

### Phase 3: Discovery Features

Add:

- `subjects`
- `issuers`
- `document-types`
- `recent updates`
- `top amended`
- `top cited basis`

Deliverable:

- API that is materially more useful than the original archive

### Phase 4: Search And Text

Add:

- title FTS
- extracted text storage in R2
- optional semantic search

Deliverable:

- better discovery and downstream analysis

## Concrete First Milestone

If only one milestone is funded or built now, it should be:

1. publish current SQLite into D1
2. expose `acts`, `issues`, `lineage`, `amendment-chain`, `links`, and `status`
3. add `subjects` extraction from raw JSON-LD

That is the shortest path to a genuinely differentiated API.

## Risks

### Source Quality Variance

`1990-2014` metadata is weaker than `2015+`.

Mitigation:

- expose `source_quality` or `source_layer` in API responses
- clearly mark inferred resolutions

### Amendment Resolution Quality

Many amendment targets are still unresolved or heuristic.

Mitigation:

- keep confidence and method in responses
- distinguish explicit graph relation from title-based inference

### Search Expectations

Users will expect full-text legal search, but the project is metadata-first.

Mitigation:

- market V1 as metadata and relationship API
- defer full-text until extraction quality is acceptable

## Optional Future Features

- diff endpoint between two related acts
- timeline view for one law
- machine-readable repeal state
- CSV/Parquet bulk exports
- web UI for graph exploration
- webhook or Atom/JSON feed for new publications

## Final Recommendation

Build a read-only Cloudflare Worker API backed by D1 and R2, using this repository as a monorepo and this Python project as the offline publisher.

Do not start with FastAPI on Workers.

The highest-value differentiators are:

- lineage
- amendment chain
- graph link export
- subject/issuer/type facets
- recent change feed
- corpus-level stats

That combination makes the project meaningfully better than the original source instead of just being a mirrored archive.
