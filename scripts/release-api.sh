#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  scripts/release-api.sh <staging|production> [options] [-- <r2-sync-args...>]

Options:
  --skip-build
  --skip-d1-schema
  --skip-d1-seed
  --skip-r2
  --skip-deploy
  --skip-typecheck
  --skip-install

Examples:
  scripts/release-api.sh staging
  scripts/release-api.sh production -- --limit 1000
  scripts/release-api.sh staging --skip-build --skip-d1-schema --skip-d1-seed -- --dry-run
EOF
}

if [[ $# -lt 1 ]]; then
  usage
  exit 1
fi

ENVIRONMENT="$1"
shift

if [[ "$ENVIRONMENT" != "staging" && "$ENVIRONMENT" != "production" ]]; then
  echo "Environment must be 'staging' or 'production'" >&2
  exit 1
fi

if [[ $# -gt 0 && "$1" == "--" ]]; then
  shift
fi

SKIP_BUILD=0
SKIP_D1_SCHEMA=0
SKIP_D1_SEED=0
SKIP_R2=0
SKIP_DEPLOY=0
SKIP_TYPECHECK=0
SKIP_INSTALL=0
R2_ARGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --skip-build)
      SKIP_BUILD=1
      shift
      ;;
    --skip-d1-schema)
      SKIP_D1_SCHEMA=1
      shift
      ;;
    --skip-d1-seed)
      SKIP_D1_SEED=1
      shift
      ;;
    --skip-r2)
      SKIP_R2=1
      shift
      ;;
    --skip-deploy)
      SKIP_DEPLOY=1
      shift
      ;;
    --skip-typecheck)
      SKIP_TYPECHECK=1
      shift
      ;;
    --skip-install)
      SKIP_INSTALL=1
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    --)
      shift
      R2_ARGS=("$@")
      break
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

run_step() {
  local label="$1"
  shift
  echo "==> ${label}"
  "$@"
}

if [[ "$SKIP_INSTALL" -eq 0 ]]; then
  run_step "Sync Python deps" uv sync
  run_step "Install JS deps" corepack pnpm install
fi

if [[ "$SKIP_BUILD" -eq 0 ]]; then
  run_step "Publish API snapshot" \
    uv run nn-ingest publish-api-snapshot --output-dir build/api-snapshot
  run_step "Build API import SQL" \
    uv run nn-ingest build-api-import-sql \
      --snapshot-dir build/api-snapshot \
      --sql-dir build/api-snapshot/sql \
      --rows-per-insert 100 \
      --max-statement-bytes 90000
fi

if [[ "$SKIP_TYPECHECK" -eq 0 ]]; then
  run_step "Typecheck Worker" corepack pnpm run api:typecheck
fi

if [[ "$SKIP_D1_SCHEMA" -eq 0 ]]; then
  run_step "Apply D1 schema (${ENVIRONMENT})" corepack pnpm run "api:d1:schema:${ENVIRONMENT}"
fi

if [[ "$SKIP_D1_SEED" -eq 0 ]]; then
  run_step "Apply D1 seed (${ENVIRONMENT})" corepack pnpm run "api:d1:seed:${ENVIRONMENT}"
fi

if [[ "$SKIP_R2" -eq 0 ]]; then
  if [[ ${#R2_ARGS[@]} -gt 0 ]]; then
    run_step "Sync R2 objects (${ENVIRONMENT})" \
      corepack pnpm --filter @nn/api-worker run "r2:sync:${ENVIRONMENT}" -- "${R2_ARGS[@]}"
  else
    run_step "Sync R2 objects (${ENVIRONMENT})" \
      corepack pnpm --filter @nn/api-worker run "r2:sync:${ENVIRONMENT}"
  fi
fi

if [[ "$SKIP_DEPLOY" -eq 0 ]]; then
  run_step "Deploy Worker (${ENVIRONMENT})" corepack pnpm run "api:deploy:${ENVIRONMENT}"
fi
