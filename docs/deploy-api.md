# Deploying The API

## Environments

The Worker now has three config scopes in [apps/api-worker/wrangler.toml](/home/agent/nn/apps/api-worker/wrangler.toml):

- base config for local development
- `staging`
- `production`

Before remote deploys, fill in:

- `database_id`
- bucket names if different from defaults

## One-Time Setup

Login to Cloudflare:

```bash
corepack pnpm exec wrangler login
```

Create remote resources:

```bash
corepack pnpm exec wrangler d1 create nn-api-staging
corepack pnpm exec wrangler d1 create nn-api-production
corepack pnpm exec wrangler r2 bucket create nn-raw-staging
corepack pnpm exec wrangler r2 bucket create nn-raw-production
```

Then update [apps/api-worker/wrangler.toml](/home/agent/nn/apps/api-worker/wrangler.toml) with the returned database IDs.

If you use different resource names, override them via env vars when running the package scripts:

- `NN_D1_DATABASE_STAGING`
- `NN_D1_DATABASE_PRODUCTION`
- `NN_R2_BUCKET_STAGING`
- `NN_R2_BUCKET_PRODUCTION`

## Build The Serving Snapshot

From repo root:

```bash
uv sync
corepack pnpm install
uv run nn-ingest publish-api-snapshot --output-dir build/api-snapshot
uv run nn-ingest build-api-import-sql --snapshot-dir build/api-snapshot --sql-dir build/api-snapshot/sql --rows-per-insert 100 --max-statement-bytes 90000
```

## Local Validation

```bash
corepack pnpm run api:d1:schema:local
corepack pnpm run api:d1:seed:local
corepack pnpm run api:typecheck
corepack pnpm run api:dev
```

The Worker also serves built-in docs:

- `/openapi.json`
- `/docs`
- `/swagger`

## Staging Deploy

Fast path:

```bash
corepack pnpm run api:release:staging
```

That runs:

1. `uv sync`
2. `corepack pnpm install`
3. snapshot export
4. seed SQL build
5. Worker typecheck
6. remote D1 schema
7. remote D1 seed
8. R2 sync
9. Worker deploy

Apply remote schema:

```bash
corepack pnpm run api:d1:schema:staging
```

Apply remote data seed:

```bash
corepack pnpm run api:d1:seed:staging
```

Upload raw files and indexes to R2:

```bash
corepack pnpm run api:r2:sync:staging
```

Deploy the Worker:

```bash
corepack pnpm run api:deploy:staging
```

## Production Deploy

Fast path:

```bash
corepack pnpm run api:release:production
```

Apply remote schema:

```bash
corepack pnpm run api:d1:schema:production
```

Apply remote data seed:

```bash
corepack pnpm run api:d1:seed:production
```

Upload raw files and indexes to R2:

```bash
corepack pnpm run api:r2:sync:production
```

Deploy the Worker:

```bash
corepack pnpm run api:deploy:production
```

## R2 Sync Notes

The built-in R2 sync helper uses remote Wrangler object uploads with a concurrent worker pool and an incremental local manifest.

Useful flags:

```bash
corepack pnpm --filter @nn/api-worker r2:sync:staging -- --dry-run
corepack pnpm --filter @nn/api-worker r2:sync:staging -- --include indexes
corepack pnpm --filter @nn/api-worker r2:sync:staging -- --concurrency 32
corepack pnpm --filter @nn/api-worker r2:sync:staging -- --offset 0 --limit 1000
corepack pnpm --filter @nn/api-worker r2:sync:staging -- --offset 1000 --limit 1000
```

That lets you batch uploads if the corpus is too large for one long-running session.

The release runner forwards args after `--` directly to the R2 sync step:

```bash
corepack pnpm run api:release:staging -- --dry-run --limit 100
corepack pnpm run api:release:staging -- --offset 1000 --limit 1000
```

It also supports step skipping:

```bash
bash ./scripts/release-api.sh staging --skip-build --skip-d1-schema --skip-d1-seed -- --dry-run
bash ./scripts/release-api.sh production --skip-r2
```

## Recommended Order

For every release:

1. refresh ingest data if needed
2. rebuild snapshot
3. rebuild import SQL
4. apply D1 schema
5. apply D1 seed
6. sync R2
7. deploy Worker

## Current Limitation

Subject labels are not enriched yet. The API currently exposes subject IRIs, schemes, and generated slugs, which is enough for linkage and filtering but not ideal for public-facing presentation.
