#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: WIN_PBI_HOST=<ssh_host> $0 '<DAX_QUERY>' [ExpectedTable]" >&2
  exit 1
fi

if [ -z "${WIN_PBI_HOST:-}" ]; then
  echo "Error: WIN_PBI_HOST environment variable is required (e.g. export WIN_PBI_HOST=win-desktop)." >&2
  exit 1
fi

DAX_QUERY="$1"
EXPECTED_TABLE="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
WIN_HOST="$WIN_PBI_HOST"
WIN_WORKDIR="${WIN_PBI_WORKDIR:-C:/pbi-agent-work}"
WIN_WORKDIR_BS="${WIN_WORKDIR//\//\\}"

ssh "$WIN_HOST" "New-Item -ItemType Directory -Force -Path '$WIN_WORKDIR_BS' | Out-Null"
scp -q "$SCRIPT_DIR/eval_dax.ps1" "$WIN_HOST:${WIN_WORKDIR}/eval_dax.ps1"
B64_DAX=$(printf '%s' "$DAX_QUERY" | base64 | tr -d '\n')
if [ -n "$EXPECTED_TABLE" ]; then
  ssh "$WIN_HOST" "powershell -NoProfile -ExecutionPolicy Bypass -File ${WIN_WORKDIR_BS}\\eval_dax.ps1 -DaxBase64 '$B64_DAX' -ExpectedTable '$EXPECTED_TABLE'"
else
  ssh "$WIN_HOST" "powershell -NoProfile -ExecutionPolicy Bypass -File ${WIN_WORKDIR_BS}\\eval_dax.ps1 -DaxBase64 '$B64_DAX'"
fi
