---
name: powerbi-agent-kit
description: Cross-platform Power BI engineering skill for AI agents. Inspect .pbix files without Windows, author PBIP (TMDL + PBIR) models and reports, enforce deterministic quality gates (`pbi-kit gate`), and automate live DAX queries and screenshot capture on Windows Power BI Desktop over SSH.
---

# powerbi-agent-kit — Agent Workflow

Use this skill when building, auditing, migrating, or verifying Power BI `.pbix` or `.pbip` projects.

## 4-Stage Agent Workflow

1. **Inspect existing `.pbix` (macOS / Linux / Windows)**:
   - Run `pbi-kit inspect --pbix report.pbix --out-dir ./out --layout-only` (zero dependencies) for `report_structure.md` (pages, visuals, field bindings, filters).
   - Run without `--layout-only` (requires `pip install 'powerbi-agent-kit[pbix]'`) to extract Power Query M, relationships, DAX measures/columns, and `data_source_audit.json`.
   - Consult `docs/dax-to-sql-pitfalls.md` before translating DAX/M logic to SQL.

2. **Author PBIP (`TMDL` + `PBIR`)**:
   - Follow `docs/tmdl-pbir-cheatsheet.md`, `docs/modeling-and-dax-standards.md` (Star Schema, `summarizeBy: none`, `DIVIDE()`, no `FILTER(ALL(...))`), and `docs/report-design-and-ibcs.md` (3-30-300 layout, `<=15` visuals/page, `<=3` canvas slicers/page). You can use `examples/saas-clean-theme.json` as a clean baseline theme.

3. **Run Deterministic Quality Gate (Mandatory before handoff)**:
   - Run `pbi-kit gate <pbip_path>` (optionally with `--rules-file custom-rules.json`, `--require-custom-theme`, `--fail-on-warning`).
   - Do not consider a PBIP edit complete unless `status == "PASS"` (`error_count == 0`).

4. **Verify on Windows Power BI Desktop (Optional, over SSH)**:
   - Set `export WIN_PBI_HOST=<your-windows-ssh-host>`.
   - Capture page-by-page screenshots via interactive Session 1: `scripts/win/remote_verify_pbip.sh <pbip_dir> <file.pbip> ./out_dir <page_count>`.
   - Run live DAX reconciliation queries against `msmdsrv.exe`: `scripts/win/remote_eval_dax.sh "EVALUATE ROW(\"Rev\", [Total Revenue])" FactSales`.
