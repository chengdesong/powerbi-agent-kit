# powerbi-agent-kit

English | [简体中文](README.zh-CN.md)

**Cross-platform Power BI engineering toolkit & AI agent skill**: inspect `.pbix` files on macOS/Linux without Power BI Desktop, lint PBIP (`TMDL` + `PBIR`) projects deterministically, and automate live DAX reconciliation and screenshot capture on Windows over SSH.

## Why this exists

AI coding agents run mostly on macOS/Linux, while Power BI Desktop only runs on Windows. Without deterministic tooling, agents hit three walls:

1. **Opaque `.pbix` binaries** — agents cannot read visual bindings, Power Query M sources, or DAX measures from `.pbix` archives.
2. **Silent PBIP breakage** — editing `TMDL` or `PBIR` JSON by hand easily leaves dangling visual bindings, missing `formatString`s, raw `/` division, or hardcoded credentials.
3. **Windows Session 0 trap** — running Power BI Desktop over SSH lands in non-interactive Session 0 (no GUI, black screenshots) unless launched in interactive Session 1, and querying the local Analysis Services engine (`msmdsrv.exe`) requires discovering its dynamic port.

`powerbi-agent-kit` solves all three in one lightweight package.

## Architecture

```text
  macOS / Linux / CI (pure Python)              Windows Host (via SSH)
 ┌─────────────────────────────────┐          ┌──────────────────────────────┐
 │ pbi-kit inspect --pbix ...      │          │ scripts/win/capture_pbip.ps1 │
 │   └─► report_structure.md       │   SSH    │   └─► Session 1 TaskSched    │
 │   └─► data_source_audit.json    │ ───────► │       + Page Screenshots     │
 │                                 │          │                              │
 │ pbi-kit gate <pbip_dir>         │   SSH    │ scripts/win/eval_dax.ps1     │
 │   └─► TMDL + PBIR + Custom JSON │ ───────► │   └─► msmdsrv.exe AdomdClient│
 └─────────────────────────────────┘          └──────────────────────────────┘
```

## Install

```bash
# Core CLI (pure stdlib: PBIP gate + .pbix layout inspection)
pip install git+https://github.com/ryangucheng2022-sudo/powerbi-agent-kit.git

# With full .pbix DataModel extraction (Power Query M, DAX, relationships via pbixray)
pip install "powerbi-agent-kit[pbix] @ git+https://github.com/ryangucheng2022-sudo/powerbi-agent-kit.git"
```

## Quick start

### 1. Lint a PBIP project (`pbi-kit gate`)

```bash
pbi-kit gate examples/sample-sales-pbip
# Optional: pluggable warehouse rules, custom theme check, strict warnings
pbi-kit gate examples/sample-sales-pbip \
  --rules-file examples/custom-rules.example.json \
  --require-custom-theme \
  --fail-on-warning
```

Outputs a machine-readable JSON report (`status: "PASS" | "FAIL"`, exit code `0` on pass, `2` on fail).

### 2. Inspect a `.pbix` file without Windows (`pbi-kit inspect`)

```bash
# Pure stdlib layout/visual/filter extraction
pbi-kit inspect --pbix report.pbix --out-dir ./audit_out --layout-only

# Full DataModel extraction (requires [pbix] extra)
pbi-kit inspect --pbix report.pbix --out-dir ./audit_out
```

### 3. Index a PBIP project before editing (`pbi-kit map`)

```bash
# Locate exact TMDL table/measure line numbers and PBIR page visual counts
pbi-kit map examples/sample-sales-pbip --filter Revenue
```

Generates `report_structure.md`, `data_source_audit.json` (classifying `SQL_SERVER`, `MANUAL_SHAREPOINT_OR_FILE`, `HYBRID_SQL_AND_MANUAL`, `INLINE_OR_CALCULATED`), and `model_summary.md`.

### 4. Verify in Power BI Desktop (`pbi-kit capture` & `pbi-kit dax`)

Works **natively on Windows** (zero SSH or Bash required) and **remotely from macOS/Linux over SSH**:

```bash
# Windows (native — runs locally in PowerShell)
pbi-kit capture .\examples\sample-sales-pbip --pages 1 --out .\screenshots\overview.png
pbi-kit dax "EVALUATE ROW(\"Revenue\", [Total Revenue])" --expected-table FactSales

# macOS / Linux -> Windows over SSH (pass --ssh-host or set WIN_PBI_HOST)
export WIN_PBI_HOST=your-windows-ssh-host
pbi-kit capture ./examples/sample-sales-pbip --pages 1 --out ./screenshots/overview.png
pbi-kit dax 'EVALUATE ROW("Revenue", [Total Revenue])' --expected-table FactSales
```

## Built-in PBIP Quality Gate Rules

| Rule | Severity | Target | Check |
|---|---|---|---|
| `PBI-M00` | error | TMDL | `definition/tables` directory exists |
| `PBI-M01` | error / warning | TMDL | Every measure has `formatString:` (error) and `///` doc comment (warning) |
| `PBI-M02` | warning | TMDL | Bidirectional relationship (`bothDirections`) in `relationships.tmdl` |
| `PBI-M03` | warning | TMDL | Raw `/` division in DAX measure without `DIVIDE()` |
| `PBI-M04` | warning | TMDL | Numeric Key/ID/Code/Year column missing `summarizeBy: none` |
| `PBI-M05` | warning | TMDL | `FILTER(ALL(...))` full-table scan anti-pattern in DAX |
| `PBI-D01` | error | M partition | Prohibited SQL write/DDL keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`) |
| `PBI-S01` | error / warning | M partition | Plaintext credentials (`Password=`, `Pwd=`, `Bearer ...`) or hardcoded local user paths |
| `PBI-R01` | error | PBIR | Visual field binding (`Column`/`Measure`) exists in TMDL |
| `PBI-R02` | error | PBIR | Every `pageOrder` entry in `pages.json` has `<pageId>/page.json` |
| `PBI-R03` | warning | PBIR | `report.json` registers `customTheme` (enabled via `--require-custom-theme`) |
| `PBI-R04` | warning | PBIR | Page visual count exceeds `--max-visuals-per-page` (default `15`) |
| `PBI-R05` | warning | PBIR | Page canvas slicer count exceeds `--max-slicers-per-page` (default `3`) |
| `PBI-R06` | warning | PBIR | Demo/backup/temp page name residue or invisible alignment characters (`\u200e`) |
| `PBI-C01`+ | configurable | M partition | Pluggable deprecated-table and regex rules via `--rules-file` |

## AI Agent Integration

Drop [SKILL.md](SKILL.md) into your agent's skill directory (Antigravity, Claude Code, Codex). It encodes the 4 development modes (`CREATE`/`ENHANCE`/`MIGRATE`/`REPAIR`), 4-layer G1–G4 acceptance gates, and references:
- [templates/report-spec-template.md](templates/report-spec-template.md) — Pre-coding specification & acceptance contract
- [docs/tmdl-pbir-cheatsheet.md](docs/tmdl-pbir-cheatsheet.md)
- [docs/dax-to-sql-pitfalls.md](docs/dax-to-sql-pitfalls.md)
- [docs/report-design-and-ibcs.md](docs/report-design-and-ibcs.md) — 3-30-300 layout, IBCS variance, SaaS canvas, and anti-pattern rules
- [docs/modeling-and-dax-standards.md](docs/modeling-and-dax-standards.md) — Star Schema, metadata hygiene, and DAX performance rules
- [examples/saas-clean-theme.json](examples/saas-clean-theme.json) — Neutral SaaS theme template (`#F8FAFC` canvas + rounded white cards)

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
