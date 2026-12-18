#!/usr/bin/env python3
"""PBIP delivery ZIP packager and round-trip integrity verifier."""

from __future__ import annotations

import hashlib
import tempfile
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pbi_kit.pbip_gate import run_gate

EXCLUDED_NAMES = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})
EXCLUDED_PBI_TRANSIENT = frozenset({"localSettings.json", "editorSettings.json"})


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _should_exclude(rel_posix: str, include_cache: bool) -> bool:
    parts = rel_posix.split("/")
    name = parts[-1]
    if name in EXCLUDED_NAMES or name.startswith("._"):
        return True
    if ".pbi" in parts:
        if name in EXCLUDED_PBI_TRANSIENT:
            return True
        if name == "cache.abf" and not include_cache:
            return True
    return False


def _collect_deliverable_files(project_root: Path, include_cache: bool) -> Dict[str, Tuple[Path, str, int]]:
    """Return {arcname: (abs_path, sha256, size)} for all deliverable PBIP files."""
    proj_name = project_root.name
    manifest: Dict[str, Tuple[Path, str, int]] = {}
    for fp in sorted(project_root.rglob("*")):
        if not fp.is_file():
            continue
        rel = fp.relative_to(project_root).as_posix()
        if _should_exclude(rel, include_cache=include_cache):
            continue
        raw = fp.read_bytes()
        arcname = f"{proj_name}/{rel}"
        manifest[arcname] = (fp, _sha256_bytes(raw), len(raw))
    return manifest


def _locate_extracted_project_root(extract_dir: Path) -> Optional[Path]:
    pbips = sorted(extract_dir.rglob("*.pbip"))
    if pbips:
        return pbips[0].parent
    reports = sorted(extract_dir.rglob("*.Report"))
    if reports:
        return reports[0].parent
    return None


def verify_delivery_zip(
    zip_path: Path,
    *,
    source_dir: Optional[Path] = None,
    include_cache: bool = False,
) -> Tuple[int, dict]:
    """Extract a PBIP ZIP into a temp dir, re-run quality gates, and compare SHA-256 hashes."""
    zip_path = zip_path.expanduser().resolve()
    findings: List[dict] = []
    if not zip_path.is_file():
        return 2, {
            "status": "FAIL",
            "zip_path": str(zip_path),
            "error": f"ZIP file not found: {zip_path}",
        }

    zip_sha256 = _sha256_bytes(zip_path.read_bytes())
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_member = zf.testzip()
        if bad_member is not None:
            findings.append({
                "rule": "PBI-Z01",
                "severity": "error",
                "file": bad_member,
                "message": f"ZIP CRC check failed for entry '{bad_member}'.",
            })
        for info in zf.infolist():
            if info.is_dir():
                continue
            if "\\" in info.filename:
                findings.append({
                    "rule": "PBI-Z01",
                    "severity": "error",
                    "file": info.filename,
                    "message": f"ZIP entry '{info.filename}' uses Windows backslashes instead of POSIX '/'.",
                })
            leaf = info.filename.rsplit("/", 1)[-1]
            if leaf in EXCLUDED_NAMES or leaf.startswith("._") or leaf.endswith((".", " ")):
                findings.append({
                    "rule": "PBI-Z01",
                    "severity": "error",
                    "file": info.filename,
                    "message": f"ZIP contains forbidden metadata or Windows-illegal entry '{info.filename}'.",
                })

    with tempfile.TemporaryDirectory(prefix="pbi_kit_verify_") as td:
        extract_dir = Path(td)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        extracted_root = _locate_extracted_project_root(extract_dir)
        if extracted_root is None:
            return 2, {
                "status": "FAIL",
                "zip_path": str(zip_path),
                "zip_sha256": zip_sha256,
                "error": "Could not locate *.pbip or *.Report after extracting ZIP.",
            }

        gate_summary, gate_code = run_gate(extracted_root)

        extracted_manifest: Dict[str, dict] = {}
        for fp in sorted(extract_dir.rglob("*")):
            if not fp.is_file():
                continue
            arc = fp.relative_to(extract_dir).as_posix()
            raw = fp.read_bytes()
            extracted_manifest[arc] = {"sha256": _sha256_bytes(raw), "size": len(raw)}

        hash_diff: List[dict] = []
        if source_dir is not None:
            src_manifest = _collect_deliverable_files(source_dir.expanduser().resolve(), include_cache=include_cache)
            src_keys = set(src_manifest.keys())
            ext_keys = set(extracted_manifest.keys())
            for missing in sorted(src_keys - ext_keys):
                hash_diff.append({"arcname": missing, "issue": "missing_in_zip"})
            for extra in sorted(ext_keys - src_keys):
                hash_diff.append({"arcname": extra, "issue": "extra_in_zip"})
            for common in sorted(src_keys & ext_keys):
                src_sha = src_manifest[common][1]
                ext_sha = extracted_manifest[common]["sha256"]
                if src_sha != ext_sha:
                    hash_diff.append({
                        "arcname": common,
                        "issue": "sha256_mismatch",
                        "source_sha256": src_sha,
                        "extracted_sha256": ext_sha,
                    })
            for diff in hash_diff:
                findings.append({
                    "rule": "PBI-Z02",
                    "severity": "error",
                    "file": diff["arcname"],
                    "message": f"Source vs ZIP consistency mismatch ({diff['issue']}): {diff['arcname']}",
                })

    all_findings = findings + gate_summary.get("findings", [])
    errors = [f for f in all_findings if f["severity"] == "error"]
    passed = (gate_code == 0) and (not errors)

    report = {
        "status": "PASS" if passed else "FAIL",
        "zip_path": str(zip_path),
        "zip_sha256": zip_sha256,
        "file_count": len(extracted_manifest),
        "hash_diff_count": len(hash_diff),
        "error_count": len(errors),
        "warning_count": len([f for f in all_findings if f["severity"] == "warning"]),
        "findings": all_findings,
        "manifest": extracted_manifest,
    }
    return (0 if passed else 2), report


def package_delivery_zip(
    project_dir: Path,
    out_zip: Path,
    *,
    include_cache: bool = False,
) -> Tuple[int, dict]:
    """Validate a PBIP project, write a clean POSIX ZIP, and run round-trip verification."""
    project_dir = project_dir.expanduser().resolve()
    out_zip = out_zip.expanduser().resolve()

    pre_summary, pre_code = run_gate(project_dir)
    if pre_code != 0:
        return 2, {
            "status": "FAIL",
            "stage": "PRE_PACK_GATE",
            "project_dir": str(project_dir),
            "pre_pack_gate": pre_summary,
        }

    manifest = _collect_deliverable_files(project_dir, include_cache=include_cache)
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for arcname, (abs_path, _sha, _sz) in sorted(manifest.items()):
            zf.write(abs_path, arcname=arcname)

    return verify_delivery_zip(
        out_zip,
        source_dir=project_dir,
        include_cache=include_cache,
    )
