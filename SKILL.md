---
name: powerbi-agent-kit
description: Cross-platform Power BI engineering skill for AI agents. Supports CREATE, ENHANCE, MIGRATE, and REPAIR workflows across macOS/Linux (PBIP/TMDL/PBIR authoring, `pbi-kit map` line indexing, `pbi-kit inspect`, `pbi-kit gate`) and Windows Power BI Desktop over SSH (live DAX reconciliation + page-by-page screenshot verification), with strict 4-layer G1–G4 acceptance grading.
---

# powerbi-agent-kit — Agent Engineering Skill

Use this skill when building, auditing, migrating, or repairing Power BI `.pbix` or `.pbip` projects.

## Core Principles

1. **Inherit business semantics, not legacy technical debt**: when migrating a `.pbix` via `pbi-kit inspect`, extract business metrics and source lineage, but rebuild on a clean Star Schema + 3-30-300 layout rather than copying wide flat tables or 50-card grids.
2. **Read-only data access**: Power Query M partitions and reconciliation queries must use read-only `SELECT` / `WITH` CTEs (`PBI-D01`) with zero plaintext credentials (`PBI-S01`).
3. **Never misreport verification status**: distinguish strictly between the four delivery states:
   - `Structure Passed`: passed `pbi-kit gate` (G1) only.
   - `Runtime Pending`: synced to Windows, not yet refreshed/reconciled/screenshotted.
   - `Failed`: any gate G1–G4 failed.
   - `Verified`: all 4 gates G1–G4 passed with concrete evidence (DAX totals + screenshots).

## Four Development Modes

| Mode | Use Case | Key Inputs | Core Flow |
| :--- | :--- | :--- | :--- |
| `CREATE` | Build a new PBIP project from scratch | Business requirements, data contract | Confirm `templates/report-spec-template.md` → author TMDL/PBIR → G1–G4 |
| `ENHANCE` | Iterate on an existing PBIP project | Existing PBIP + change request | `pbi-kit map` → targeted edits → G1–G4 regression |
| `MIGRATE` | Convert legacy `.pbix` to native `.pbip` | `.pbix` + `pbi-kit inspect` output | Extract lineage/DAX → Star Schema & clean theme → G1–G4 reconciliation |
| `REPAIR` | Fix broken bindings, numbers, or perf | Broken PBIP + symptom | `pbi-kit map` + `pbi-kit gate` → fix root cause → G1–G4 |

## 4-Layer Quality Gates (G1–G4)

| Gate | Layer | Tool / Check | Blocking Criterion |
| :--- | :--- | :--- | :--- |
| **G1** | **Structure & Design** | `pbi-kit gate <pbip_path>` (and `powerbi-report-author validate` if installed) | Any schema/binding error (`error_count > 0`) |
| **G2** | **Data Accuracy** | Windows Desktop refresh + `scripts/win/remote_eval_dax.sh` vs source SQL | Refresh failure or DAX-vs-SQL discrepancy beyond tolerance |
| **G3** | **Business Logic** | Verify periods, exclusions, grain, and subtotals against Metric Contract | Totals or filter context contradict business definitions |
| **G4** | **Visual & UX** | `scripts/win/remote_verify_pbip.sh` page-by-page screenshots + visual review | Error dialogs, truncated text, broken theme, or misleading axes |

## 6-Step Agent Workflow

1. **Scope & Mode**: identify `CREATE` / `ENHANCE` / `MIGRATE` / `REPAIR`. On `CREATE` or major `MIGRATE`, fill `templates/report-spec-template.md` (save as `_brief/report-spec.md`) and confirm with the user before coding.
2. **Inspect / Index First**:
   - On `.pbix`: run `pbi-kit inspect --pbix report.pbix --out-dir ./out --layout-only` (or without `--layout-only` if `pbixray` is installed) and review `docs/dax-to-sql-pitfalls.md`.
   - On `ENHANCE` / `REPAIR`: **always run `pbi-kit map <pbip_path> [--filter KW]` first** to get exact TMDL line numbers and page paths instead of reading unrelated files.
3. **Design**: follow `docs/modeling-and-dax-standards.md` and `docs/report-design-and-ibcs.md`; use `examples/saas-clean-theme.json` as a neutral baseline theme if no corporate theme is provided.
4. **Author PBIP**: follow `docs/tmdl-pbir-cheatsheet.md` (Tab indentation, `///` docs, `formatString`, `DIVIDE()`, `summarizeBy: none` on numeric keys/years).
5. **Run G1 Gate**: `pbi-kit gate <pbip_path>` (optionally `--rules-file`, `--require-custom-theme`, `--fail-on-warning`). Must reach `status: "PASS"`.
6. **Run G2–G4 in Power BI Desktop**:
   - **Windows (native)**: run `pbi-kit capture <pbip_path> --pages <N> --out ./out_dir` and `pbi-kit dax "EVALUATE ROW(\"Rev\", [Total Revenue])" --expected-table FactSales` directly.
   - **macOS / Linux (over SSH)**: set `export WIN_PBI_HOST=<your-windows-ssh-host>` (or pass `--ssh-host`) and run the same `pbi-kit capture` / `pbi-kit dax` commands.
