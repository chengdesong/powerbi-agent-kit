#!/usr/bin/env python3
"""Cross-platform Power BI Desktop runner (`pbi-kit dax` & `pbi-kit capture`).

Supports two modes transparently:
  - Windows-native (default on win32 when no --ssh-host / WIN_PBI_HOST is set):
    runs the bundled PowerShell helpers directly with zero SSH or Bash required.
  - Remote SSH (macOS / Linux -> Windows host via --ssh-host or WIN_PBI_HOST):
    syncs helpers/PBIP over scp/ssh and executes capture via Session 1 Task Scheduler.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

SCRIPTS_DIR = Path(__file__).resolve().parent / "scripts"
EVAL_DAX_PS1 = SCRIPTS_DIR / "eval_dax.ps1"
CAPTURE_PBIP_PS1 = SCRIPTS_DIR / "capture_pbip.ps1"


def resolve_pbip_file(pbip_path: Path) -> Path:
    """Resolve a .pbip file from either a file path or a project directory."""
    target = pbip_path.expanduser().resolve()
    if target.is_file():
        return target
    if target.is_dir():
        matches = sorted(target.glob("*.pbip"))
        if matches:
            return matches[0]
    raise FileNotFoundError(f"No .pbip file found at: {target}")


def _find_powershell() -> str:
    return (
        shutil.which("powershell.exe")
        or shutil.which("powershell")
        or shutil.which("pwsh")
        or "powershell.exe"
    )


def _run_checked(cmd: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if res.returncode != 0:
        detail = (res.stderr or res.stdout or f"exit code {res.returncode}").strip()
        raise RuntimeError(detail)
    return res


def eval_dax(
    query: str,
    expected_table: str = "",
    ssh_host: Optional[str] = None,
    workdir: str = "C:/pbi-agent-work",
    timeout: int = 60,
    platform: Optional[str] = None,
) -> dict:
    """Execute a DAX query against Power BI Desktop (native on Windows or over SSH)."""
    plat = platform or sys.platform
    effective_host = ssh_host or os.environ.get("WIN_PBI_HOST") or None
    b64_dax = base64.b64encode(query.encode("utf-8")).decode("ascii")

    if plat == "win32" and not effective_host:
        ps_exe = _find_powershell()
        cmd = [
            ps_exe,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(EVAL_DAX_PS1),
            "-DaxBase64",
            b64_dax,
        ]
        if expected_table:
            cmd.extend(["-ExpectedTable", expected_table])
        res = _run_checked(cmd, timeout=timeout)
        return json.loads(res.stdout)

    if effective_host:
        wd_posix = workdir.replace("\\", "/").rstrip("/")
        wd_bs = wd_posix.replace("/", "\\")
        _run_checked(
            ["ssh", effective_host, f"New-Item -ItemType Directory -Force -Path '{wd_bs}' | Out-Null"],
            timeout=timeout,
        )
        _run_checked(
            ["scp", "-q", str(EVAL_DAX_PS1), f"{effective_host}:{wd_posix}/eval_dax.ps1"],
            timeout=timeout,
        )
        remote_cmd = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File {wd_bs}\\eval_dax.ps1 "
            f"-DaxBase64 '{b64_dax}'"
        )
        if expected_table:
            remote_cmd += f" -ExpectedTable '{expected_table}'"
        res = _run_checked(["ssh", effective_host, remote_cmd], timeout=timeout)
        return json.loads(res.stdout)

    raise RuntimeError(
        "Native Power BI Desktop DAX execution requires Windows. "
        "On macOS/Linux, pass --ssh-host <host> or set WIN_PBI_HOST."
    )


def capture_pbip(
    pbip_path: Path,
    out_path: Path,
    pages: int = 1,
    ssh_host: Optional[str] = None,
    workdir: str = "C:/pbi-agent-work",
    timeout: int = 90,
    platform: Optional[str] = None,
) -> dict:
    """Open a PBIP in Power BI Desktop and capture page-by-page PNG screenshots."""
    pbip_file = resolve_pbip_file(pbip_path)
    proj_dir = pbip_file.parent
    plat = platform or sys.platform
    effective_host = ssh_host or os.environ.get("WIN_PBI_HOST") or None
    out_resolved = out_path.expanduser().resolve()
    pages = max(1, int(pages))

    if plat == "win32" and not effective_host:
        ps_exe = _find_powershell()
        with tempfile.TemporaryDirectory() as tmp_dir:
            cmd = [
                ps_exe,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(CAPTURE_PBIP_PS1),
                "-PbipPath",
                str(pbip_file),
                "-PageCount",
                str(pages),
                "-WorkDir",
                str(tmp_dir),
            ]
            _run_checked(cmd, timeout=timeout)
            outputs: list[str] = []
            tmp_path = Path(tmp_dir)
            if pages == 1 and out_resolved.suffix.lower() == ".png":
                out_resolved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tmp_path / "verify_latest.png", out_resolved)
                outputs.append(str(out_resolved))
            else:
                out_resolved.mkdir(parents=True, exist_ok=True)
                for pg in range(1, pages + 1):
                    dst = out_resolved / f"verify_page_{pg}.png"
                    shutil.copy2(tmp_path / f"verify_page_{pg}.png", dst)
                    outputs.append(str(dst))
        return {
            "ok": True,
            "mode": "windows-native",
            "pbip": str(pbip_file),
            "pages": pages,
            "outputs": outputs,
        }

    if effective_host:
        wd_posix = workdir.replace("\\", "/").rstrip("/")
        wd_bs = wd_posix.replace("/", "\\")
        proj_name = proj_dir.name
        task_name = "PBI_Agent_Verify"

        _run_checked(
            ["ssh", effective_host, f"New-Item -ItemType Directory -Force -Path '{wd_bs}\\projects' | Out-Null"],
            timeout=timeout,
        )
        _run_checked(
            ["scp", "-r", str(proj_dir), f"{effective_host}:{wd_posix}/projects/"],
            timeout=timeout,
        )
        _run_checked(
            ["scp", "-q", str(CAPTURE_PBIP_PS1), f"{effective_host}:{wd_posix}/capture_pbip.ps1"],
            timeout=timeout,
        )
        win_pbip = f"{wd_bs}\\projects\\{proj_name}\\{pbip_file.name}"
        prep_ps = (
            f"Set-Content -Path '{wd_bs}\\target_pbip.txt' -Value '{win_pbip}' -Encoding UTF8; "
            f"Set-Content -Path '{wd_bs}\\target_pages.txt' -Value '{pages}' -Encoding UTF8; "
            f"Remove-Item '{wd_bs}\\verify_latest.png','{wd_bs}\\verify_page_*.png','{wd_bs}\\verify.log' "
            "-ErrorAction SilentlyContinue; "
            f"schtasks /Create /TN '{task_name}' /TR 'powershell.exe -NoProfile -ExecutionPolicy Bypass "
            f"-WindowStyle Hidden -File {wd_bs}\\capture_pbip.ps1 -WorkDir {wd_bs}' /SC ONCE /ST 00:00 /IT /F | Out-Null"
        )
        _run_checked(["ssh", effective_host, prep_ps], timeout=timeout)

        wait_ps = (
            f"schtasks /Run /TN '{task_name}' | Out-Null; "
            f"for ($i=0; $i -lt 65; $i++) {{ Start-Sleep -Seconds 1; "
            f"if (Test-Path '{wd_bs}\\verify.log') {{ $log = Get-Content '{wd_bs}\\verify.log' -Raw; "
            "if ($log -match 'SAVED ALL|ERROR') { break } } }; "
            f"Get-Content '{wd_bs}\\verify.log'"
        )
        _run_checked(["ssh", effective_host, wait_ps], timeout=max(timeout, 90))

        outputs = []
        if pages == 1 and out_resolved.suffix.lower() == ".png":
            out_resolved.parent.mkdir(parents=True, exist_ok=True)
            _run_checked(["scp", f"{effective_host}:{wd_posix}/verify_latest.png", str(out_resolved)], timeout=timeout)
            outputs.append(str(out_resolved))
        else:
            out_resolved.mkdir(parents=True, exist_ok=True)
            for pg in range(1, pages + 1):
                dst = out_resolved / f"verify_page_{pg}.png"
                _run_checked(
                    ["scp", f"{effective_host}:{wd_posix}/verify_page_{pg}.png", str(dst)],
                    timeout=timeout,
                )
                outputs.append(str(dst))

        return {
            "ok": True,
            "mode": "ssh-remote",
            "host": effective_host,
            "pbip": str(pbip_file),
            "pages": pages,
            "outputs": outputs,
        }

    raise RuntimeError(
        "Native Power BI Desktop capture requires Windows. "
        "On macOS/Linux, pass --ssh-host <host> or set WIN_PBI_HOST."
    )
