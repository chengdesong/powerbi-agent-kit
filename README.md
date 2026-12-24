# powerbi-agent-kit

[![CI](https://github.com/chengdesong/powerbi-agent-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/chengdesong/powerbi-agent-kit/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/chengdesong/powerbi-agent-kit)](https://github.com/chengdesong/powerbi-agent-kit/releases)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[English](README.md) | [简体中文](README.zh-CN.md)

**Full-lifecycle Power BI CLI & AI Agent Skill** — running **natively on Windows** and **cross-platform on macOS/Linux** (with an optional Windows SSH bridge).
Reverse-engineer `.pbix` workbooks without opening Desktop, develop and index **PBIP (`TMDL` + `PBIR`)** projects with IBCS and Star Schema standards, enforce 14+ deterministic CI lint gates, and automate live DAX reconciliation plus multi-page Desktop screenshot verification.

---

## What It Does (5 Core Pillars)

| Capability | Entrypoint / Docs | OS Support | What It Solves |
| :--- | :--- | :--- | :--- |
| **1. `.pbix` Reverse-Engineering & Lineage Audit** | `pbi-kit inspect` | Windows / macOS / Linux | Unpack `.pbix` without Power BI Desktop: extract pages, visuals, field bindings, filters, plus optional `pbixray` DataModel tables, DAX measures, relationships, and Power Query M lineage (`warehouse` / `excel` / `sharepoint` / `other`). |
| **2. PBIP Development Workflow & Precision Indexing** | `pbi-kit map` + [`SKILL.md`](SKILL.md) + [`templates/report-spec-template.md`](templates/report-spec-template.md) | Windows / macOS / Linux | 4 structured engineering modes (`CREATE` / `ENHANCE` / `MIGRATE` / `REPAIR`) + line-accurate TMDL table/measure & PBIR page/visual JSON index so humans and AI agents edit safely without scanning whole projects. |
| **3. Executable Design & Modeling Standards** | [`docs/report-design-and-ibcs.md`](docs/report-design-and-ibcs.md), [`docs/modeling-and-dax-standards.md`](docs/modeling-and-dax-standards.md), [`examples/saas-clean-theme.json`](examples/saas-clean-theme.json) | All | Opinionated IBCS & 3-30-300 visual hierarchy, Star Schema & DAX best practices, TMDL/PBIR syntax cheatsheet, DAX-vs-SQL pitfalls, and a ready-to-use neutral SaaS Power BI theme. |
| **4. Deterministic Quality Gate (CI-Ready)** | `pbi-kit gate` | Windows / macOS / Linux | 14+ built-in `PBI-*` rules covering modeling (`M00–M05`), SQL write/DDL & credential security (`D01`, `S01`), PBIR integrity & visual density (`R01–R06`), plus pluggable org rules via `--rules-file` (`PBI-C01`+). |
| **5. Live Desktop Verification (G2–G4)** | `pbi-kit dax`, `pbi-kit capture` | **Windows-native** or macOS/Linux → Windows SSH | Execute DAX queries directly against Power BI Desktop's local SSAS Analysis Services port (`msmdsrv.exe`) to reconcile against SQL truth, and capture multi-page UI screenshots automatically. |

---

## Dual-Mode Architecture & G1–G4 Verification Pipeline

```text
  Mode A: Windows Native (Zero SSH)
  ┌────────────────────────────────────────────────────────────────────────────┐
  │ pbi-kit inspect / map / gate   ──►   pbi-kit dax / capture (PowerShell)    │
  │ (Local PBIP / .pbix)                 ──► Local Power BI Desktop & msmdsrv  │
  └────────────────────────────────────────────────────────────────────────────┘

  Mode B: macOS / Linux + Windows Host (SSH Bridge)
  ┌──────────────────────────────────┐       SSH        ┌──────────────────────┐
  │ Local CLI + AI Agent (macOS/Lin) │ ───────────────► │ Windows Host         │
  │ - pbi-kit inspect / map / gate   │ --ssh-host /     │ - Power BI Desktop   │
  │ - Edit TMDL / PBIR / Theme JSON  │ WIN_PBI_HOST     │ - msmdsrv.exe (SSAS) │
  └──────────────────────────────────┘                  └──────────────────────┘

  Four-Layer Quality & Delivery Pipeline (defined in SKILL.md)
  [G1 Static Gate] ──► [G2 Live DAX Truth Check] ──► [G3 Visual Screenshot Check] ──► [G4 Verdict]
   pbi-kit gate         pbi-kit dax vs SQL            pbi-kit capture (PNG)          FULL_PASS /
                                                                                     CONDITIONAL_PASS /
                                                                                     STATIC_ONLY / FAILED
```

---

## Installation

### Option 1: Let Your AI Agent Install It (Easiest)

Copy and paste this prompt into **Claude Code, Cursor, Codex, or Antigravity**:

```text
Please install and configure powerbi-agent-kit from https://github.com/chengdesong/powerbi-agent-kit:
1. Run `pip install "powerbi-agent-kit[pbix] @ git+https://github.com/chengdesong/powerbi-agent-kit.git"` and verify with `pbi-kit --version` (on Windows, if `Scripts` is not on PATH, verify with `python -m pbi_kit --version`).
2. Register `SKILL.md`, `docs/`, `templates/`, and `examples/saas-clean-theme.json` from that repo as a separate Power BI skill (do not overwrite any existing custom Power BI skill).
3. Check my OS (Windows vs macOS/Linux) and `WIN_PBI_HOST`: on Windows keep `WIN_PBI_HOST` unset so `pbi-kit dax` / `pbi-kit capture` run natively; on macOS/Linux tell me how to pass `--ssh-host`.
```

### Option 2: One-Line Manual Install

- **Full Edition (Recommended)** — unlocks full `.pbix` DataModel, DAX measure, and Power Query M extraction (plus all PBIP development, linting, and Desktop verification features):

```bash
pip install "powerbi-agent-kit[pbix] @ git+https://github.com/chengdesong/powerbi-agent-kit.git"
```

- **Lightweight Edition (Zero extra dependencies)** — use this if you only lint/map PBIP projects or only need `.pbix` page layouts (`--layout-only`) without installing `pbixray`:

```bash
pip install git+https://github.com/chengdesong/powerbi-agent-kit.git
```

### Option 3: Download Full Repository (includes design docs, templates, examples & `SKILL.md`)

```bash
git clone https://github.com/chengdesong/powerbi-agent-kit.git
cd powerbi-agent-kit
pip install ".[pbix]"   # Full Edition (use `pip install .` for Lightweight Edition)
```

**Verify installation**:

```bash
pbi-kit --version
# Windows fallback if Python's Scripts folder is not on User PATH:
python -m pbi_kit --version
```

**Requirements (in plain words)**:
- **Python 3.10 or newer** (Windows, macOS, or Linux).
- Inspecting `.pbix` files, indexing PBIP, and running quality gates **do not** require Power BI Desktop. Power BI Desktop on Windows is **only** needed for live DAX reconciliation (`pbi-kit dax`) and automated screenshots (`pbi-kit capture`) — run directly on Windows, or over SSH from macOS/Linux.
- On **Windows**, keep `WIN_PBI_HOST` unset so `dax`/`capture` run natively (setting `WIN_PBI_HOST` forces SSH mode even on Windows).

---

## End-to-End Quick Start

### 1. Reverse-Engineer a `.pbix` (`pbi-kit inspect`)

Unpack any `.pbix` file on Windows, macOS, or Linux without installing Power BI Desktop:

```bash
# Zero-dependency layout, filter, and visual binding extraction
pbi-kit inspect --pbix path/to/workbook.pbix --out-dir ./inspect_out --layout-only

# Full extraction (Layout + DataModel tables, DAX measures, relationships, M lineage)
pbi-kit inspect --pbix path/to/workbook.pbix --out-dir ./inspect_out
# Optional: highlight internal warehouse table names in M expressions
pbi-kit inspect --pbix path/to/workbook.pbix --out-dir ./inspect_out --table-pattern '\b(?:FACT|DIM|DM|DW)_[A-Z0-9_]+\b'
```

Generates in `--out-dir`:
- `report_structure.md` & `report_structure.json`: pages, visual types, field bindings, and page/visual filters.
- `pbix_data_model.md` & `pbix_data_model.json` (when `pbixray` is installed and `--layout-only` is not set): tables, relationships, DAX measures, and Power Query M source classification (`warehouse`, `excel`, `sharepoint`, `other`).

### 2. Map a PBIP Project Before Editing (`pbi-kit map`)

Build a fast, line-accurate index of TMDL tables/measures and PBIR pages/visuals before making edits:

```bash
# Compact project overview (omits full measure list)
pbi-kit map examples/sample-sales-pbip --summary

# Search tables, measures, or pages by keyword
pbi-kit map examples/sample-sales-pbip --filter "Revenue"
```

Example output (`pbi-kit map examples/sample-sales-pbip --summary`):

```json
{
  "project_dir": "examples/sample-sales-pbip",
  "table_count": 2,
  "relationship_count": 1,
  "measure_count": 3,
  "page_count": 1,
  "tables": [
    { "table": "DimDate", "file": "Sales.SemanticModel/definition/tables/DimDate.tmdl", "line": 1 },
    { "table": "FactSales", "file": "Sales.SemanticModel/definition/tables/FactSales.tmdl", "line": 1 }
  ],
  "pages": [
    {
      "page_id": "overview",
      "display_name": "Sales Overview",
      "visual_count": 1,
      "path": "Sales.Report/definition/pages/overview/page.json"
    }
  ],
  "summary_only": true
}
```

### 3. Run Deterministic Quality Gates (`pbi-kit gate`)

Lint TMDL semantic models, Power Query M security, and PBIR report structure locally or in CI:

```bash
# Strict CI check (fails with exit code 2 on errors or warnings)
pbi-kit gate examples/sample-sales-pbip --fail-on-warning

# Enforce custom org rules, custom theme, and visual/slicer density caps
pbi-kit gate path/to/MyProject \
  --rules-file examples/custom-rules.example.json \
  --require-custom-theme \
  --max-visuals-per-page 15 \
  --max-slicers-per-page 3 \
  --fail-on-warning
```

Example output (`PASS` exits `0`, `FAIL` exits `2`):

```json
{
  "status": "PASS",
  "project_root": "examples/sample-sales-pbip",
  "tables_checked": 2,
  "visuals_checked": 1,
  "error_count": 0,
  "warning_count": 0,
  "findings": []
}
```

### 4. Automated DAX Reconciliation & Screenshots (`pbi-kit dax` & `pbi-kit capture`)

**On Windows (native — no SSH required):**

```powershell
# Execute a DAX query against the open Power BI Desktop instance
pbi-kit dax 'EVALUATE ROW("Rev", [Total Revenue])' --expected-table FactSales

# Launch PBIP in Power BI Desktop and capture screenshots
pbi-kit capture .\examples\sample-sales-pbip --pages 1 --out .\verify.png
```

**On macOS / Linux (via SSH to a Windows host):**

```bash
# Option A: pass --ssh-host explicitly
pbi-kit dax 'EVALUATE ROW("Rev", [Total Revenue])' --expected-table FactSales --ssh-host win-pbi
pbi-kit capture /path/to/MyProject --pages 3 --out ./screenshots --ssh-host win-pbi

# Option B: set WIN_PBI_HOST once in your shell
export WIN_PBI_HOST=win-pbi
pbi-kit dax 'EVALUATE ROW("Rev", [Total Revenue])'
pbi-kit capture /path/to/MyProject --pages 2 --out ./screenshots
```

> **Tips**:
> - Before running `pbi-kit dax`, open the target PBIP in Power BI Desktop first so an active `msmdsrv.exe` port exists (`pbi-kit capture` launches Desktop automatically).
> - `--expected-table` disambiguates when multiple Power BI Desktop windows are open simultaneously.
> - `--pages 1` writes a single PNG to `--out`; `--pages N` (`N > 1`) writes `page_01.png` ... `page_0N.png` into the `--out` directory.

---

## Built-In Quality Gate Rules (`pbi-kit gate`)

| Rule ID | Category | Severity | What It Checks |
| :--- | :--- | :--- | :--- |
| `PBI-P01` | Structure | `error` | Validates `.pbip`, `definition.pbir`, `definition.pbism`, relative `/` paths, `resourcePackages`, and TMDL anchors. |
| `PBI-P02` | Integrity | `error` | Rejects OS junk (`.DS_Store`, `._*`), UTF-8 BOM, NUL bytes, 0-byte files, and malformed/double-serialized JSON. |
| `PBI-M00` | Modeling | `error` | Semantic model `definition/tables` directory exists and contains `.tmdl` files. |
| `PBI-M01` | Modeling | `error` / `warning` | Every TMDL `measure` declares `formatString` (`error`), and multi-line measures should not be empty (`warning`). |
| `PBI-M02` | Modeling | `warning` | Detects `crossFilteringBehavior: bothDirections` (bidirectional filter propagation risk). |
| `PBI-M03` | Modeling | `warning` | Detects raw `/` division in DAX measures instead of `DIVIDE()`. |
| `PBI-M04` | Modeling | `warning` | Flags numeric `Key` / `ID` / `Year` columns missing `summarizeBy: none`. |
| `PBI-M05` | Modeling | `warning` | Detects `FILTER(ALL(...))` full-table scan anti-pattern inside DAX expressions. |
| `PBI-D01` | Security | `error` | Blocks write/DDL SQL statements (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `MERGE`, `TRUNCATE`, `EXEC`) in M partitions. |
| `PBI-D02` | Modeling | `error` | Flags DAX reserved keywords used as `VAR` identifiers in measures or UDFs. |
| `PBI-F01` | Modeling | `error` / `warning` | Validates `functions.tmdl` DAX UDFs (`compatibilityLevel >= 1702` and `///` doc comments). |
| `PBI-H01`–`H03` | HTML Visual | `error` / `warning` | Checks `htmlContent*` `publicCustomVisuals` registration (`H01`), DOMPurify-safe measures (`H02`), and `queryState.content` binding (`H03`). |
| `PBI-S01` | Security | `error` / `warning` | Flags hardcoded passwords/secrets (`error`) or inline credential/connection properties (`warning`) in M partitions. |
| `PBI-R01` | Report | `error` | Verifies every PBIR visual field binding (`Column` / `Measure`) resolves to an existing table (and declared measure when applicable). |
| `PBI-R02` | Report | `error` | Verifies every `pageOrder` entry in `pages.json` has a corresponding `page.json`. |
| `PBI-R03` | Design | `warning` (opt-in) | Checks `report.json` for `themeCollection.customTheme` when `--require-custom-theme` is enabled. |
| `PBI-R04` | Design | `warning` | Enforces max visual count per page (`--max-visuals-per-page`, default `15`). |
| `PBI-R05` | Design | `warning` | Enforces max canvas slicer count per page (`--max-slicers-per-page`, default `3`). |
| `PBI-R06` | Design | `warning` | Flags demo/temp/backup page names or invisible Unicode characters in `pages.json` / `page.json`. |
| `PBI-C01`+ | Custom | configurable | Pluggable rules via `--rules-file`: deprecated table names (`PBI-C01`) and custom regex patterns (`PBI-C99` or custom `id`). |

---

## Design Standards, Knowledge Base & AI Agent Skill Ecosystem

`powerbi-agent-kit` pairs deterministic CLI tooling with an opinionated, ready-to-use engineering knowledge base and Agent Skill:

| Asset | Purpose |
| :--- | :--- |
| [`SKILL.md`](SKILL.md) | Complete AI Agent orchestration playbook: 4 workflow modes (`CREATE` / `ENHANCE` / `MIGRATE` / `REPAIR`), G1–G4 verification gates, and 4-level delivery grading (`FULL_PASS`, `CONDITIONAL_PASS`, `STATIC_ONLY`, `FAILED`). |
| [`templates/report-spec-template.md`](templates/report-spec-template.md) | Spec-first contract capturing business questions, grain, KPI formulas, SQL truth anchors, and page layout budgets before writing TMDL/PBIR. |
| [`docs/report-design-and-ibcs.md`](docs/report-design-and-ibcs.md) | IBCS visual semantics, 3-30-300 executive hierarchy, canvas density caps, chart selection, and color discipline. |
| [`docs/modeling-and-dax-standards.md`](docs/modeling-and-dax-standards.md) | Star Schema rules, single-direction relationships, base/derivative measure layering, `DIVIDE()`, and `summarizeBy: none`. |
| [`docs/tmdl-pbir-cheatsheet.md`](docs/tmdl-pbir-cheatsheet.md) | Safe TMDL indentation/quoting and PBIR JSON visual/page editing patterns. |
| [`docs/dax-to-sql-pitfalls.md`](docs/dax-to-sql-pitfalls.md) | Common DAX-vs-SQL reconciliation traps (`BLANK` vs `0`, timezone shifts, hidden filters, grain mismatches). |
| [`examples/saas-clean-theme.json`](examples/saas-clean-theme.json) | Neutral, IBCS-friendly SaaS Power BI theme ready for `report.json`. |
| [`examples/custom-rules.example.json`](examples/custom-rules.example.json) | Sample `--rules-file` for enforcing organization-specific deprecated tables and regex rules. |
| [`examples/sample-sales-pbip/`](examples/sample-sales-pbip/) | Minimal, clean PBIP project (`DimDate` + `FactSales` + `Sales Overview`) that passes `pbi-kit gate --fail-on-warning`. |

### Using with AI Coding Agents (Claude Code, Codex, Antigravity, Cursor)

Copy or symlink [`SKILL.md`](SKILL.md), [`docs/`](docs/), and [`templates/`](templates/) into your agent's skill directory and install `pbi-kit` in your environment. The agent will automatically:
1. Run `pbi-kit map` before touching any TMDL/PBIR files.
2. Author against [`templates/report-spec-template.md`](templates/report-spec-template.md) and [`docs/report-design-and-ibcs.md`](docs/report-design-and-ibcs.md).
3. Enforce `pbi-kit gate --fail-on-warning` after every edit (G1).
4. Execute `pbi-kit dax` (G2) and `pbi-kit capture` (G3) natively on Windows or via `--ssh-host` on macOS/Linux.

---

## Companion Visual Studio: BI Blocks

`powerbi-agent-kit` pairs with [**bi-blocks**](https://github.com/chengdesong/bi-blocks) ([Live Web Playground](https://chengdesong.github.io/bi-blocks/)) as a complementary two-repo Power BI open-source workflow:

- **`bi-blocks` (Studio & Compiler)** — visual 0→1 authoring from messy Excel/CSV spreadsheets, 6 commercial templates × 6 themes, and interactive 16:9 offline preview.
- **`powerbi-agent-kit` (Agent Skill & Verification Kit)** — binary `.pbix` reverse-engineering, line-accurate AI Agent editing (`map` + `SKILL.md`), enterprise CI gates (`gate`), and live Power BI Desktop DAX & screenshot verification (`dax` + `capture`).

```bash
# 1. Compile messy spreadsheets into a gated PBIP project with BI Blocks
node dist-cli/bi-blocks.mjs build sales.xlsx --out ./SalesBI --strict

# 2. Run enterprise Star Schema, DAX & security gates with powerbi-agent-kit
pbi-kit gate ./SalesBI --fail-on-warning

# 3. Verify live DAX truth & capture Desktop screenshots (Windows native or --ssh-host)
pbi-kit capture ./SalesBI --pages 2 --out ./verify_shots
```

---

## Who Is This For?

- **Windows Power BI Developers**: Version-control PBIP projects with CI lint gates, IBCS design guardrails, and automated Desktop DAX/screenshot checks.
- **macOS & Linux BI Engineers**: Reverse-engineer `.pbix` files locally and author/lint PBIP projects natively, delegating only Desktop DAX & screenshot verification over SSH.
- **AI Agent Builders & Power Users**: Give Claude Code, Codex, Antigravity, or Cursor deterministic indexing (`map`), strict guardrails (`gate`), and real Desktop feedback (`dax` + `capture`).
- **BI & Analytics Team Leads**: Enforce Star Schema, security (`D01`/`S01`), visual density, and organization-specific naming rules automatically in GitHub Actions.

---

## Running Tests

The unit test suite runs completely offline (38 tests across `inspect`, `map`, `gate`, `package`, and `desktop`) with no Windows host or Power BI Desktop required:

```bash
python3 -m unittest discover -s tests -v
```

---

## License

[MIT](LICENSE)
