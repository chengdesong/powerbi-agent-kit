#!/usr/bin/env bash
set -euo pipefail

# Sync a local PBIP folder from macOS/Linux to Windows over SSH, launch in Power BI Desktop
# (Session 1 via scheduled task), capture page-by-page screenshots, and pull them back.

if [ "$#" -lt 2 ]; then
  echo "Usage: WIN_PBI_HOST=<ssh_host> $0 <local_pbip_dir> <pbip_filename.pbip> [out_dir_or_png] [page_count]" >&2
  exit 1
fi

if [ -z "${WIN_PBI_HOST:-}" ]; then
  echo "Error: WIN_PBI_HOST environment variable is required (e.g. export WIN_PBI_HOST=win-desktop)." >&2
  exit 1
fi

LOCAL_DIR="$1"
PBIP_FILE="$2"
OUT_TARGET="${3:-./pbip_verify_latest.png}"
PAGE_COUNT="${4:-1}"
PROJ_NAME="$(basename "$LOCAL_DIR")"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
WIN_HOST="$WIN_PBI_HOST"
WIN_WORKDIR="${WIN_PBI_WORKDIR:-C:/pbi-agent-work}"
WIN_WORKDIR_BS="${WIN_WORKDIR//\//\\}"
TASK_NAME="PBI_Agent_Verify"

echo "[1/4] Syncing PBIP project ($PROJ_NAME) to $WIN_HOST..."
ssh "$WIN_HOST" "New-Item -ItemType Directory -Force -Path '${WIN_WORKDIR_BS}\\projects' | Out-Null"
scp -r "$LOCAL_DIR" "$WIN_HOST:${WIN_WORKDIR}/projects/"
scp "$SCRIPT_DIR/capture_pbip.ps1" "$WIN_HOST:${WIN_WORKDIR}/capture_pbip.ps1"

echo "[2/4] Setting target PBIP ($PAGE_COUNT page(s)) & registering $TASK_NAME..."
WIN_PBIP="${WIN_WORKDIR_BS}\\projects\\${PROJ_NAME}\\${PBIP_FILE}"
ssh "$WIN_HOST" "Set-Content -Path '${WIN_WORKDIR_BS}\\target_pbip.txt' -Value '$WIN_PBIP' -Encoding UTF8; Set-Content -Path '${WIN_WORKDIR_BS}\\target_pages.txt' -Value '$PAGE_COUNT' -Encoding UTF8; Remove-Item '${WIN_WORKDIR_BS}\\verify_latest.png','${WIN_WORKDIR_BS}\\verify_page_*.png','${WIN_WORKDIR_BS}\\verify.log' -ErrorAction SilentlyContinue; schtasks /Create /TN '${TASK_NAME}' /TR 'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ${WIN_WORKDIR_BS}\\capture_pbip.ps1 -WorkDir ${WIN_WORKDIR_BS}' /SC ONCE /ST 00:00 /IT /F | Out-Null"

echo "[3/4] Launching Power BI Desktop in interactive Windows session & waiting..."
ssh "$WIN_HOST" "schtasks /Run /TN '${TASK_NAME}' | Out-Null; for (\$i=0; \$i -lt 65; \$i++) { Start-Sleep -Seconds 1; if (Test-Path '${WIN_WORKDIR_BS}\\verify.log') { \$log = Get-Content '${WIN_WORKDIR_BS}\\verify.log' -Raw; if (\$log -match 'SAVED ALL|ERROR') { break } } }; Get-Content '${WIN_WORKDIR_BS}\\verify.log'"

echo "[4/4] Pulling screenshot(s) back..."
if [ "$PAGE_COUNT" -eq 1 ]; then
  scp "$WIN_HOST:${WIN_WORKDIR}/verify_latest.png" "$OUT_TARGET"
  echo "DONE: $OUT_TARGET"
else
  mkdir -p "$OUT_TARGET"
  for pg in $(seq 1 "$PAGE_COUNT"); do
    scp "$WIN_HOST:${WIN_WORKDIR}/verify_page_${pg}.png" "$OUT_TARGET/verify_page_${pg}.png"
  done
  echo "DONE: $OUT_TARGET/verify_page_1..${PAGE_COUNT}.png"
fi
