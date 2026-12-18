---
name: powerbi-agent-kit
description: "Cross-platform Power BI engineering skill for AI agents (Windows-native + macOS/Linux). Supports CREATE, ENHANCE, MIGRATE, and REPAIR workflows, PBIP (TMDL+PBIR) authoring with `pbi-kit map` line indexing, `.pbix` inspection (`pbi-kit inspect`), 14+ deterministic quality gates (`pbi-kit gate`), and automated DAX reconciliation (`pbi-kit dax`) plus screenshot verification (`pbi-kit capture`) with 4-layer G1–G4 acceptance grading."
---

# powerbi-agent-kit — Agent Engineering Skill

Use this skill when building, auditing, migrating, or repairing Power BI `.pbix` or `.pbip` projects.

## Prerequisites & Environment Check

Before running any workflow step:
1. **Verify CLI**: run `pbi-kit --version`. On Windows, if `Scripts` is not on User PATH, fall back to `python -m pbi_kit --version`.
2. **Install if missing**:
   - Full edition (with `.pbix` DataModel/DAX/M extraction): `pip install "powerbi-agent-kit[pbix] @ git+https://github.com/ryangucheng2022-sudo/powerbi-agent-kit.git"`
   - Lightweight edition (PBIP + `.pbix` layout only): `pip install git+https://github.com/ryangucheng2022-sudo/powerbi-agent-kit.git`
   - Or inside a cloned directory: `pip install ".[pbix]"` / `pip install .`
3. **Windows-native vs SSH mode**:
   - On **Windows**, `pbi-kit dax` and `pbi-kit capture` run **natively** with zero SSH — **keep `WIN_PBI_HOST` unset** (setting it forces SSH mode even on Windows).
   - On **macOS / Linux**, pass `--ssh-host <win-host>` or set `WIN_PBI_HOST=<win-host>` for `dax` / `capture`.
4. **Desktop prerequisite**: `pbi-kit dax` requires Power BI Desktop to already be open with the target PBIP loaded (an active `msmdsrv.exe` port); `pbi-kit capture` launches Desktop automatically.
5. **Coexistence**: if your environment already has an organization-specific Power BI skill, register `powerbi-agent-kit` in a separate skill directory rather than overwriting it.

## Core Principles

1. **Inherit business semantics, not legacy technical debt**: when migrating a `.pbix` via `pbi-kit inspect`, extract business metrics and source lineage, but rebuild on a clean Star Schema + 3-30-300 layout rather than copying wide flat tables or 50-card grids.
2. **Read-only data access**: Power Query M partitions and reconciliation queries must use read-only `SELECT` / `WITH` CTEs (`PBI-D01`) with zero plaintext credentials (`PBI-S01`).
3. **Never misreport verification status**: distinguish strictly between the four delivery states:
   - `STATIC_ONLY`: passed `pbi-kit gate` (G1) only.
   - `CONDITIONAL_PASS`: G1 passed and Desktop runtime partially verified (e.g., DAX or screenshots pending/partial).
   - `FAILED`: any gate G1–G4 failed.
   - `FULL_PASS`: all 4 gates G1–G4 passed with concrete evidence (DAX totals + screenshots).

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
| **G2** | **Data Accuracy** | Windows Desktop refresh + `pbi-kit dax` (native on Windows, or `--ssh-host` / `WIN_PBI_HOST` on macOS/Linux) vs source SQL | Refresh failure or DAX-vs-SQL discrepancy beyond tolerance |
| **G3** | **Business Logic** | Verify periods, exclusions, grain, and subtotals against Metric Contract | Totals or filter context contradict business definitions |
| **G4** | **Visual & UX** | `pbi-kit capture` page-by-page screenshots + visual review | Error dialogs, truncated text, broken theme, or misleading axes |

## 6-Step Agent Workflow

1. **Scope & Mode**: identify `CREATE` / `ENHANCE` / `MIGRATE` / `REPAIR`. On `CREATE` or major `MIGRATE`, fill `templates/report-spec-template.md` (save as `_brief/report-spec.md`) and confirm with the user before coding.
2. **Inspect / Index First**:
   - On `.pbix`: run `pbi-kit inspect --pbix report.pbix --out-dir ./out --layout-only` (or without `--layout-only` if `pbixray` is installed) and review `docs/dax-to-sql-pitfalls.md`.
   - On `ENHANCE` / `REPAIR`: **always run `pbi-kit map <pbip_path> [--filter KW]` first** to get exact TMDL line numbers and page paths instead of reading unrelated files.
3. **Design**: follow `docs/modeling-and-dax-standards.md` and `docs/report-design-and-ibcs.md`; use `examples/saas-clean-theme.json` as a neutral baseline theme if no corporate theme is provided.
4. **Author PBIP**: follow `docs/tmdl-pbir-cheatsheet.md` (Tab indentation, `///` docs, `formatString`, `DIVIDE()`, `summarizeBy: none` on numeric keys/years).
5. **Run G1 Gate & Package**: `pbi-kit gate <pbip_path>` (optionally `--rules-file`, `--require-custom-theme`, `--fail-on-warning`). Must reach `status: "PASS"`. Use `pbi-kit package <pbip_path> --out <bundle.zip>` when delivering PBIP files across OS boundaries to guarantee zero BOM/NUL/junk corruption.
6. **Run G2–G4 in Power BI Desktop**:
   - **Windows (native)**: run `pbi-kit capture <pbip_path> --pages <N> --out ./out_dir` and `pbi-kit dax "EVALUATE ROW(\"Rev\", [Total Revenue])" --expected-table FactSales` directly.
   - **macOS / Linux (over SSH)**: set `export WIN_PBI_HOST=<your-windows-ssh-host>` (or pass `--ssh-host`) and run the same `pbi-kit capture` / `pbi-kit dax` commands.
