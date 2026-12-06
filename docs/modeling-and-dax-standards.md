# Semantic Modeling & DAX Best Practices

> Synthesized from Microsoft Power BI / Fabric engineering guidance and Kurt Buhler's Tabular modeling standards.

Build new PBIP semantic models on a **Star Schema**, rather than inheriting wide flat tables from legacy `.pbix` files.

---

## 1. Semantic Model Discipline

1. **Star Schema First**:
   - Fact tables (`fact_*`) contain foreign keys and additive numeric measures only.
   - Descriptive attributes belong in dimension tables (`dim_date`, `dim_product`, `dim_customer`).
   - Always use a dedicated `DimDate` table linked via single-direction `1:*` relationships for time intelligence.
2. **Relationship Cardinality & Direction**:
   - Default to **unidirectional (`oneToMany`)** filtering from dimensions to facts.
   - Avoid unexplained bidirectional relationships (`bothDirections`, flagged by `PBI-M02`) and `manyToMany` joins.
3. **Column Metadata Hygiene**:
   - Hide physical foreign key columns (`isHidden: true`) so report authors do not drag raw keys onto visuals.
   - **Set `summarizeBy: none` on numeric keys, IDs, codes, and Year columns** (enforced by `PBI-M04`) so Power BI never sums `Year` or `CustomerID`.
   - Give every measure a `formatString` and `///` description comment (`PBI-M01`).
4. **Power Query M Query Folding**:
   - Push filters, column pruning, and dimension deduplication (`GROUP BY` / `SELECT DISTINCT`) down to the source SQL query rather than pulling full tables into memory.
   - Keep M partitions strictly read-only (`PBI-D01`) with zero plaintext credentials or local paths (`PBI-S01`).

---

## 2. DAX Authoring & Performance Rules

1. **Unambiguous Object References**:
   - Always qualify **columns** with their table name: `'DimDate'[Year]`.
   - Never qualify **measures** with a table name: `[Total Revenue]` (measures are model-scoped).
2. **Safe Division**:
   - Always use `DIVIDE([Numerator], [Denominator], 0)` instead of raw `/` (`PBI-M03`).
3. **Reuse Variables (`VAR ... RETURN`)**:
   - Cache repeated sub-expressions in `VAR`s so the Storage Engine evaluates them once.
4. **Avoid Full-Table Scan Iterators**:
   - Never write `FILTER(ALL(FactTable), ...)` inside measures (`PBI-M05`). Use `CALCULATE([BaseMeasure], REMOVEFILTERS('Dim'[Col]))` or `KEEPFILTERS(...)` instead.
