# NN Ingest

`nn-ingest` is a metadata-first crawler and local graph builder for [Narodne novine](https://narodne-novine.nn.hr/).

It is designed for two different archive surfaces that NN exposes:

- `2015+`: structured API and ELI metadata
- `1990-2014`: legacy yearly CSV exports plus article HTML

The CLI hides that split behind a hybrid catalog, so the same commands work across the full archive.

## What It Does

- crawls issues and acts into local JSON files
- stores normalized metadata in SQLite
- preserves yearly CSV/XLSX indexes
- extracts legal relations into `act_links`
- resolves amendment targets where possible
- materializes act metadata into a Git repository
- exposes lineage, link export, and amendment-chain queries

This project is intentionally metadata-first. It is strong at publication mirroring and legal-document graph building. It is not yet a full consolidated-law engine.

## Archive Coverage

Source quality is not uniform across the archive.

- `2015+`
  Uses the NN API and ELI JSON-LD.
  This is the strongest source layer: better metadata, richer relations, cleaner embodiments.

- `1990-2014`
  Uses yearly CSV exports plus article HTML.
  This layer is still usable, but weaker: less structured metadata, fewer machine-readable relations, and more reliance on page parsing.

## Install

```bash
uv sync
```

## Repository Layout

This Git repository is intended to store the code, docs, and release scripts.

- large crawl artifacts under `data/` are local-only and excluded from Git
- generated release outputs under `build/` are excluded from Git
- the public dataset snapshot is published separately on Hugging Face:
  `nibzard/narodne-novine-metadata-graph`

## Typical Workflows

### 1. Crawl One Issue

```bash
uv run nn-ingest crawl-issue --year 2026 --number 32
```

### 2. Crawl One Year

```bash
uv run nn-ingest crawl-year --year 2026
```

### 3. Resume a Backfill

```bash
uv run nn-ingest crawl-year --year 2014 --workers 2
```

State is stored in `data/nn.sqlite3`, so reruns resume from saved issue and act rows.

### 4. Rebuild Graph State

After a large historical crawl or schema change:

```bash
uv run nn-ingest rebuild-links
uv run nn-ingest resolve-amendments --part SL --force
```

### 5. Backfill Legacy Issuers

After a legacy backfill, fill missing `passed_by_iri` values from yearly CSV issuer text:

```bash
uv run nn-ingest backfill-legacy-issuers
```

### 6. Query the Corpus

Lineage for one act:

```bash
uv run nn-ingest lineage --year 2026 --number 4 --act 22 --depth 1
```

Direct modifying acts for one base act:

```bash
uv run nn-ingest amendment-chain --year 2020 --number 1 --act 1
```

Export graph links:

```bash
uv run nn-ingest export-links --part SL --year 2026 --relation amends --local-only --limit 100
```

## Commands

### Ingest

- List years exposed by the hybrid catalog:

```bash
uv run nn-ingest years
```

- Crawl one issue:

```bash
uv run nn-ingest crawl-issue --year 2026 --number 32
```

- Crawl one year:

```bash
uv run nn-ingest crawl-year --year 2026
```

- Fetch yearly tabular exports:

```bash
uv run nn-ingest fetch-year-index --year 2026 --format csv
uv run nn-ingest fetch-year-index --year 2026 --format xlsx
```

### Maintenance

- Normalize stored metadata and rewrite raw JSON artifacts:

```bash
uv run nn-ingest normalize-metadata --part SL --year 2026
```

- Backfill missing legacy `passed_by_iri` values using a conservative issuer-text map:

```bash
uv run nn-ingest backfill-legacy-issuers
```

- Rebuild persisted graph links from stored metadata:

```bash
uv run nn-ingest rebuild-links
```

- Resolve amendment targets:

```bash
uv run nn-ingest resolve-amendments --part SL --year 2026 --number 32
```

- Inspect overall status:

```bash
uv run nn-ingest status
```

### Query / Export

- Local lineage graph around one act:

```bash
uv run nn-ingest lineage --year 2026 --number 4 --act 22 --depth 1
```

- Export graph links as JSON:

```bash
uv run nn-ingest export-links --part SL --year 2026 --relation amends --local-only --limit 100
```

- Show direct modifier acts for one base act:

```bash
uv run nn-ingest amendment-chain --year 2020 --number 1 --act 1
```

- Build a Hugging Face-friendly Parquet snapshot plus dataset card:

```bash
uv run nn-ingest publish-hf-snapshot --output-dir build/hf-dataset
```

- Rebuild and publish the HF dataset in one command:

```bash
scripts/release-hf-dataset.sh nibzard/narodne-novine-metadata-graph
```

### Git Materialization

```bash
uv run nn-ingest materialize-git --part SL --year 2026 --repo-dir materialized-git
```

## Resume, Throughput, and Scale

- Crawl state is tracked in `data/nn.sqlite3`.
- Re-running `crawl-issue` or `crawl-year` resumes from stored rows.
- `--force` refreshes already-stored rows.
- Act fetches within an issue can run in parallel via `--workers`.
- Requests are coordinated through a shared rate limiter, defaulting to `3` requests per second.
- A substantial historical crawl will consume hundreds of MB on disk.

## Output Layout

Issue crawls are written under:

```text
data/
  raw/
    sl/
      2026/
        issue-32/
          issue.json
          acts/
            377.json
            378.json
            ...
```

Yearly exports are written under:

```text
data/
  indexes/
    2026.csv
    2026.xlsx
```

SQLite state is written to:

```text
data/nn.sqlite3
```

Git materialization writes files like:

```text
materialized-git/
  acts/
    sl/
      2026/
        issue-32/
          377.md
```

## SQLite Model

The main tables are:

- `issues`
  Per-issue crawl state.

- `acts`
  Normalized act metadata, embodiments, and amendment resolution state.

- `act_links`
  First-class legal relations such as `amends`, `changes`, `repeals`, `based_on`, `changed_by`.

- `year_indexes`
  Stored CSV/XLSX export paths.

## Query Outputs

`lineage` returns a small JSON graph:

- `root`
- `nodes`
- `edges`

`amendment-chain` returns direct modifier events for one base act, grouped by modifying act and ordered chronologically.

## Notes

- NN documents a limit of `3` API requests per second.
- The structured NN API only covers parts `SL` and `MU`.
- The full searchable archive goes back to `1990`, but structured API/ELI metadata starts at `2015`.
- Some acts expose only PDF embodiments, so this project stores metadata and source URLs first and leaves text extraction as a later pipeline.
- Older acts may expose HTML-only embodiments; `canonical_url` covers that case even when `pdf_url` is empty.
- NN JSON-LD sometimes contains malformed `https:/...` relation IRIs; the crawler normalizes them before persistence.
- Amendment detection is still title-based.
- Amendment resolution first uses normalized explicit relations, then falls back to title matching.
- `rebuild-links` is useful after schema changes or large legacy backfills.
