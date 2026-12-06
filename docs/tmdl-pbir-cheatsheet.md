# TMDL & PBIR Authoring Cheatsheet

Concise reference for authoring Power BI Project (PBIP) semantic models and reports from any OS (macOS, Linux, Windows).

## 1. TMDL Semantic Model Structure

```text
<ProjectName>.SemanticModel/
├── definition.pbism
└── definition/
    ├── database.tmdl            # Must start with `database <name_or_guid>`
    ├── model.tmdl               # Declares culture and `ref table <Name>`
    ├── relationships.tmdl       # Table relationships
    └── tables/
        └── <TableName>.tmdl     # Measures, columns, Power Query M partitions
```

### Hard Syntax Rules
1. **Use Tabs for indentation** — never mix spaces and tabs in TMDL structural blocks.
2. **Single-quote names containing spaces or special characters (`.`, `=`, `:`, `'`)**: e.g., `measure 'Gross Margin %'`, `column 'Order Date'`.
3. **Documentation comments**: place `/// Description text` on the line directly above a measure or column; avoid `//` comments outside DAX/M code blocks.
4. **Omit `lineageTag` on new objects**: Power BI Desktop assigns GUIDs automatically on first save.
5. **Required `formatString`**: every `measure` must declare `formatString:` (e.g. `#,0.0`, `0.0%`).
6. **Safe DAX division**: prefer `DIVIDE(numerator, denominator, 0)` over raw `/` to prevent divide-by-zero errors.
7. **Read-only M partitions**: only `SELECT` or `WITH` CTE queries; never embed plaintext passwords or hardcoded local user paths (`/Users/...` or `C:\Users\...`).

## 2. PBIR Report Structure

```text
<ProjectName>.Report/
├── definition.pbir
└── definition/
    ├── report.json
    └── pages/
        ├── pages.json           # Defines `pageOrder` and `activePageName`
        └── <pageId>/
            ├── page.json
            └── visuals/
                └── <visualId>/
                    └── visual.json
```

### Binding Integrity
- Every `Column` or `Measure` reference inside `visual.json` (`visual.query`) must match an exact table and field name defined in `*.SemanticModel/definition/tables/*.tmdl`.
- Every page ID in `pages.json` (`pageOrder`) must have a corresponding `<pageId>/page.json`.
- Run `pbi-kit gate <pbip_path>` after every edit to verify all TMDL and PBIR invariants deterministically.
