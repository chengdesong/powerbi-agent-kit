#!/usr/bin/env python3
"""Unified CLI for powerbi-agent-kit (`pbi-kit`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from pbi_kit import __version__
from pbi_kit.desktop import capture_pbip, eval_dax
from pbi_kit.pbip_gate import run_gate
from pbi_kit.pbip_map import map_pbip
from pbi_kit.pbip_package import package_delivery_zip, verify_delivery_zip
from pbi_kit.pbix_inspect import DEFAULT_TABLE_PATTERN, inspect_pbix


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pbi-kit",
        description="Cross-platform Power BI toolkit: inspect .pbix without Windows and lint PBIP (TMDL+PBIR) deterministically.",
    )
    parser.add_argument("--version", action="version", version=f"powerbi-agent-kit {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    p_gate = sub.add_parser("gate", help="Run deterministic TMDL + PBIR quality gates on a PBIP project.")
    p_gate.add_argument("pbip_path", type=Path, help="Path to .pbip file or project root directory")
    p_gate.add_argument("--rules-file", type=Path, default=None, help="Optional JSON file with custom warehouse rules")
    p_gate.add_argument(
        "--require-custom-theme",
        action="store_true",
        help="Emit a PBI-R03 warning if report.json has no customTheme registered",
    )
    p_gate.add_argument(
        "--fail-on-warning",
        action="store_true",
        help="Exit with code 2 when warnings are found (not just errors)",
    )
    p_gate.add_argument(
        "--max-visuals-per-page",
        type=int,
        default=15,
        help="Maximum visuals per page before emitting PBI-R04 warning (default: 15)",
    )
    p_gate.add_argument(
        "--max-slicers-per-page",
        type=int,
        default=3,
        help="Maximum canvas slicers per page before emitting PBI-R05 warning (default: 3)",
    )

    p_inspect = sub.add_parser("inspect", help="Inspect a .pbix file (layout + optional DataModel extraction).")
    p_inspect.add_argument("--pbix", type=Path, required=True, help="Path to .pbix file")
    p_inspect.add_argument("--out-dir", type=Path, required=True, help="Output directory for extracted artifacts")
    p_inspect.add_argument(
        "--layout-only",
        action="store_true",
        help="Extract Report/Layout, filters, and visual bindings using stdlib only (skip pbixray DataModel)",
    )
    p_inspect.add_argument(
        "--table-pattern",
        default=DEFAULT_TABLE_PATTERN,
        help="Regex for identifying warehouse table names in Power Query M expressions",
    )

    p_map = sub.add_parser("map", help="Index TMDL tables/measures (with line numbers) and PBIR pages.")
    p_map.add_argument("pbip_path", type=Path, help="Path to .pbip file or project root directory")
    p_map.add_argument("--filter", default=None, help="Case-insensitive keyword filter for tables/measures/pages")
    p_map.add_argument("--summary", action="store_true", help="Omit measures list and return counts + tables + pages")

    p_dax = sub.add_parser("dax", help="Execute a DAX query against Power BI Desktop (native on Windows or via --ssh-host).")
    p_dax.add_argument("query", help="DAX query (e.g. 'EVALUATE ROW(\"Rev\", [Total Revenue])')")
    p_dax.add_argument("--expected-table", default="", help="Optional table name to disambiguate multiple Desktop windows")
    p_dax.add_argument("--ssh-host", default=None, help="Windows SSH host alias (optional on Windows; falls back to WIN_PBI_HOST)")
    p_dax.add_argument("--workdir", default="C:/pbi-agent-work", help="Remote Windows workdir when using SSH")
    p_dax.add_argument("--timeout", type=int, default=60, help="Execution timeout in seconds")

    p_cap = sub.add_parser("capture", help="Launch PBIP in Power BI Desktop and capture screenshots (native on Windows or via --ssh-host).")
    p_cap.add_argument("pbip_path", type=Path, help="Path to .pbip file or project root directory")
    p_cap.add_argument("--pages", type=int, default=1, help="Number of pages to capture (default: 1)")
    p_cap.add_argument("--out", type=Path, default=Path("./pbip_verify_latest.png"), help="Output PNG file (1 page) or directory (multi-page)")
    p_cap.add_argument("--ssh-host", default=None, help="Windows SSH host alias (optional on Windows; falls back to WIN_PBI_HOST)")
    p_cap.add_argument("--workdir", default="C:/pbi-agent-work", help="Remote Windows workdir when using SSH")
    p_cap.add_argument("--timeout", type=int, default=90, help="Execution timeout in seconds")

    p_pkg = sub.add_parser("package", help="Package a PBIP project into a clean ZIP and run round-trip SHA-256 verification (or verify an existing ZIP).")
    p_pkg.add_argument("target", type=Path, help="PBIP project root directory (or .zip path with --verify-zip)")
    p_pkg.add_argument("--out", type=Path, default=None, help="Output .zip file path when packaging")
    p_pkg.add_argument("--verify-zip", action="store_true", help="Verify an existing delivery .zip instead of packaging")
    p_pkg.add_argument("--source-dir", type=Path, default=None, help="Optional source PBIP project dir for SHA-256 comparison during --verify-zip")
    p_pkg.add_argument("--include-cache", action="store_true", help="Include SemanticModel/.pbi/cache.abf")
    p_pkg.add_argument("--report-out", type=Path, default=None, help="Optional path to write full JSON verification report with file manifest")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "gate":
        summary, code = run_gate(
            pbip_path=args.pbip_path,
            rules_file=args.rules_file,
            require_custom_theme=args.require_custom_theme,
            fail_on_warning=args.fail_on_warning,
            max_visuals_per_page=args.max_visuals_per_page,
            max_slicers_per_page=args.max_slicers_per_page,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return code

    if args.command == "inspect":
        result = inspect_pbix(
            pbix_path=args.pbix,
            out_dir=args.out_dir,
            layout_only=args.layout_only,
            table_pattern=args.table_pattern,
        )
        print(json.dumps(result["audit"], ensure_ascii=False, indent=2))
        return 0

    if args.command == "map":
        try:
            idx = map_pbip(args.pbip_path, filter_text=args.filter, summary_only=args.summary)
        except FileNotFoundError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
            return 2
        print(json.dumps(idx, ensure_ascii=False, indent=2))
        return 0

    if args.command == "dax":
        try:
            res = eval_dax(
                query=args.query,
                expected_table=args.expected_table,
                ssh_host=args.ssh_host,
                workdir=args.workdir,
                timeout=args.timeout,
            )
        except (RuntimeError, FileNotFoundError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
            return 2
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "capture":
        try:
            res = capture_pbip(
                pbip_path=args.pbip_path,
                out_path=args.out,
                pages=args.pages,
                ssh_host=args.ssh_host,
                workdir=args.workdir,
                timeout=args.timeout,
            )
        except (RuntimeError, FileNotFoundError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
            return 2
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "package":
        if args.verify_zip:
            code, report = verify_delivery_zip(
                args.target,
                source_dir=args.source_dir,
                include_cache=args.include_cache,
            )
        else:
            if not args.out:
                print(json.dumps({"status": "FAIL", "error": "--out is required when packaging a PBIP project"}, ensure_ascii=False, indent=2))
                return 2
            code, report = package_delivery_zip(
                args.target,
                args.out,
                include_cache=args.include_cache,
            )
        if args.report_out:
            rp = args.report_out.expanduser().resolve()
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        console = dict(report)
        if args.report_out and "manifest" in console:
            console["manifest_summary"] = f"{len(console['manifest'])} files (manifest written to {args.report_out})"
            del console["manifest"]
        print(json.dumps(console, ensure_ascii=False, indent=2))
        return code

    return 2


if __name__ == "__main__":
    sys.exit(main())
