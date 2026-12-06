# Power BI Report Specification (`_brief/report-spec.md`)

> Complete and confirm this spec before writing TMDL or PBIR code on `CREATE` or major `MIGRATE` projects.

## 1. Report Purpose
- **Report Name**:
- **Development Mode**: `CREATE` / `ENHANCE` / `MIGRATE` / `REPAIR`
- **Audience & Cadence**:
- **Core Business Questions**:
  1. 

## 2. Data Contract
- **Primary Data Source**: (warehouse / semantic model / API)
- **Fact Tables & Grain**:
- **Default Exclusion / Filter Rules**: (e.g., exclude test accounts, cancelled orders)
- **Data Freshness & Quality Status**:

## 3. Metric Contract
| Metric Name | Business Definition / DAX Logic | Unit & Format | Owner |
| :--- | :--- | :--- | :--- |
| | | | |

## 4. Page & Interaction Plan
| Order | Page Name | Core Visuals & Layout (3-30-300) | Slicers / Drillthrough |
| :--- | :--- | :--- | :--- |
| P01 | | | |

## 5. 4-Layer Acceptance Criteria (G1–G4)
- **G1 Structure**: `pbi-kit gate` passes with `error_count: 0` (and `powerbi-report-author validate` if installed).
- **G2 Data**: Power BI Desktop refreshes cleanly; `eval_dax` totals reconcile against source SQL within tolerance.
- **G3 Business**: Periods, organizational scope, exclusions, and subtotals match the Metric Contract.
- **G4 Visual**: Page-by-page screenshots show zero error dialogs, zero text truncation, clean theme, and accurate axes.
