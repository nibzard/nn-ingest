#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  scripts/release-hf-dataset.sh <repo-id> [options]

Options:
  --output-dir <dir>     Snapshot output directory. Default: build/hf-dataset
  --skip-sync            Skip `uv sync`
  --skip-build           Skip local HF snapshot rebuild
  --skip-upload          Skip upload to the Hub
  --skip-verify          Skip post-upload README/metadata verification
  --create-public        Create the dataset repo as public before upload
  -h, --help             Show this message

Examples:
  scripts/release-hf-dataset.sh nibzard/narodne-novine-metadata-graph
  scripts/release-hf-dataset.sh nibzard/narodne-novine-metadata-graph --create-public
  scripts/release-hf-dataset.sh nibzard/narodne-novine-metadata-graph --skip-sync
EOF
}

if [[ $# -lt 1 ]]; then
  usage
  exit 1
fi

REPO_ID="$1"
shift

OUTPUT_DIR="build/hf-dataset"
SKIP_SYNC=0
SKIP_BUILD=0
SKIP_UPLOAD=0
SKIP_VERIFY=0
CREATE_PUBLIC=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --output-dir)
      OUTPUT_DIR="$2"
      shift 2
      ;;
    --skip-sync)
      SKIP_SYNC=1
      shift
      ;;
    --skip-build)
      SKIP_BUILD=1
      shift
      ;;
    --skip-upload)
      SKIP_UPLOAD=1
      shift
      ;;
    --skip-verify)
      SKIP_VERIFY=1
      shift
      ;;
    --create-public)
      CREATE_PUBLIC=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

HF_BIN="${HOME}/.local/bin/hf"
if [[ ! -x "${HF_BIN}" ]]; then
  echo "hf CLI not found at ${HF_BIN}" >&2
  exit 1
fi

run_step() {
  local label="$1"
  shift
  echo "==> ${label}"
  "$@"
}

if [[ "${SKIP_SYNC}" -eq 0 ]]; then
  run_step "Sync Python deps" uv sync
fi

if [[ "${CREATE_PUBLIC}" -eq 1 ]]; then
  run_step "Create public dataset repo" env PATH="${HOME}/.local/bin:${PATH}" \
    "${HF_BIN}" repo create "${REPO_ID}" --type dataset --public
fi

if [[ "${SKIP_BUILD}" -eq 0 ]]; then
  run_step "Build HF snapshot" uv run nn-ingest publish-hf-snapshot --output-dir "${OUTPUT_DIR}"
fi

if [[ "${SKIP_UPLOAD}" -eq 0 ]]; then
  run_step "Upload HF snapshot" env PATH="${HOME}/.local/bin:${PATH}" \
    "${HF_BIN}" upload-large-folder "${REPO_ID}" "${OUTPUT_DIR}" --repo-type dataset
fi

if [[ "${SKIP_VERIFY}" -eq 0 ]]; then
  VERIFY_DIR="$(mktemp -d)"
  run_step "Verify uploaded README and metadata" env PATH="${HOME}/.local/bin:${PATH}" \
    "${HF_BIN}" download "${REPO_ID}" README.md metadata.json --repo-type dataset --local-dir "${VERIFY_DIR}"
  echo "Verified files:"
  find "${VERIFY_DIR}" -maxdepth 1 -type f | sort
fi
