# Changelog

## v0.5.0 (2026-12-18)

- **Expanded PBIP static gates (`pbi-kit gate`)**:
  - `PBI-P01` / `PBI-P02`: full PBIP project contract validation (`.pbip`, `definition.pbir`, `definition.pbism`, relative `/` paths, `resourcePackages`, `database.tmdl`/`model.tmdl` anchors) and file integrity checks (rejects UTF-8 BOM, NUL bytes, 0-byte files, OS junk `.DS_Store`/`. _*`, and malformed/double-serialized JSON).
  - `PBI-D02` & `PBI-F01`: checks DAX reserved keyword `VAR` collisions across measures/UDFs and validates `functions.tmdl` (`compatibilityLevel >= 1702` and `///` docs).
  - `PBI-H01` / `PBI-H02` / `PBI-H03`: validates HTML Content visuals (`publicCustomVisuals` registration, `queryState.content` role binding, and DOMPurify-blocked tags / external URLs in HTML measures).
- **Clean ZIP packager & round-trip verifier (`pbi-kit package`)**: builds clean POSIX PBIP delivery ZIPs (excluding OS junk and `.pbi` transient cache/settings) and verifies CRC, gate status, and SHA-256 hash parity via isolated extraction.
- **Tests**: expanded offline suite to 38 unit tests across `inspect`, `map`, `gate`, `package`, and `desktop`.

## v0.4.0 (2026-12-06)

- **Windows-native Power BI Desktop support (`pbi-kit dax` & `pbi-kit capture`)**: Windows users can now run live DAX queries (`msmdsrv.exe`) and capture page-by-page Desktop screenshots natively via Python + PowerShell with zero SSH or Bash setup.
- **Unified macOS/Linux SSH mode**: passing `--ssh-host` or setting `WIN_PBI_HOST` automatically switches `pbi-kit dax` and `pbi-kit capture` to SSH + Session 1 Task Scheduler mode.
- **Bugfix**: fixed `-PageCount` parameter precedence in `capture_pbip.ps1` so explicit `--pages N` is never overwritten by a stale `target_pages.txt`.
- **Packaging & Tests**: bundled `pbi_kit/scripts/*.ps1` in `pyproject.toml` package-data; expanded offline test suite to 31 tests across Ubuntu, macOS, and Windows.


## v0.3.0 (2026-12-06)

- **PBIP line-number indexer (`pbi-kit map`)**: indexes TMDL tables, measures (with exact 1-based line numbers), relationships, and PBIR pages (`--filter`, `--summary`) so AI agents can make surgical edits without reading entire projects.
- **Full Agent Skill & Spec Template**: upgraded `SKILL.md` with all 4 development modes (`CREATE` / `ENHANCE` / `MIGRATE` / `REPAIR`), 4-layer G1–G4 acceptance gates, and strict 4-level delivery status grading, plus `templates/report-spec-template.md`.
- **Tests**: expanded to 25 offline unit tests.


## v0.2.0 (2026-12-06)

- **Executable Design & Modeling Gate Rules (`pbi-kit gate`)**:
  - `PBI-M04`: flags numeric Key / ID / Code / Year columns missing `summarizeBy: none`.
  - `PBI-M05`: flags `FILTER(ALL(...))` full-table scan DAX anti-pattern.
  - `PBI-R04`: enforces per-page visual count limit (`--max-visuals-per-page`, default `15`).
  - `PBI-R05`: enforces per-page canvas slicer limit (`--max-slicers-per-page`, default `3`).
  - `PBI-R06`: flags uncleaned `demo`/`backup`/`temp` page names and invisible Unicode alignment characters (`\u200e`).
- **Design & Modeling Guides + Neutral Theme**: added `docs/report-design-and-ibcs.md`, `docs/modeling-and-dax-standards.md`, and `examples/saas-clean-theme.json`.
- **Tests**: expanded to 21 offline unit tests.


## v0.1.0 (2026-12-06)

- **Cross-platform `.pbix` inspector (`pbi-kit inspect`)**: extracts `Report/Layout` pages, visuals, field bindings, and filters with pure Python stdlib (`--layout-only`), plus optional `pbixray` DataModel extraction (Power Query M classification, relationships, DAX tables/columns/measures) and `data_source_audit.json`.
- **Deterministic PBIP quality gate (`pbi-kit gate`)**: validates TMDL semantic models and PBIR reports (`PBI-M00`..`PBI-R03`) and supports pluggable JSON custom warehouse rules (`--rules-file`, `PBI-C01` + regex pattern rules).
- **Windows Desktop SSH automation (`scripts/win/`)**: PowerShell + SSH helpers to evaluate live DAX queries against `msmdsrv.exe` (`eval_dax.ps1` / `remote_eval_dax.sh`) and capture page-by-page Power BI Desktop screenshots via interactive Session 1 (`capture_pbip.ps1` / `remote_verify_pbip.sh`).
- **Worked example & tests**: includes `examples/sample-sales-pbip`, `examples/custom-rules.example.json`, `SKILL.md`, docs, and offline `unittest` suite across Ubuntu, macOS, and Windows.
