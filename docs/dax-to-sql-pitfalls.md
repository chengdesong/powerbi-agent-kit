# DAX / Power Query to SQL Translation Pitfalls

Common semantic mismatches encountered when migrating Power BI `.pbix` logic to SQL or external pipelines.

## 1. `NULL <> value` Semantics (High Risk)
- **Power Query & DAX**: `col <> 1` and `col != 1` **keep `NULL` rows** by default.
- **SQL (T-SQL / PostgreSQL / ANSI)**: `col <> 1` and `col NOT IN (1, 2)` **filter out all `NULL` rows**.
- **Fix**: rewrite as `(col IS NULL OR col NOT IN (1, 2))` or `COALESCE(col, -999) NOT IN (1, 2)`.

## 2. Empty String vs `NULL`
- Merging item or customer names across systems often hits `""` instead of `NULL`.
- **Fix**: normalize with `COALESCE(NULLIF(LTRIM(RTRIM(alt_name)), ''), primary_name)`.

## 3. Inactive Relationships (`USERELATIONSHIP`)
- Power BI models often attach one fact table to `DimDate` via multiple inactive relationships (e.g., Order Date, Ship Date, Invoice Date) switched dynamically via `USERELATIONSHIP(...)`.
- **Fix**: in SQL, bind explicitly to the exact date column required by each metric rather than assuming a single default join key.

## 4. Sentinel / Placeholder Dates (`1900-01-01`)
- Legacy ERP/CRM exports often populate missing dates with `1900-01-01` or `9999-12-31`.
- **Fix**: clean sentinel dates before computing lead times or aging (`CASE WHEN YEAR(dt) > 1900 AND YEAR(dt) < 2100 THEN dt ELSE NULL END`).

## 5. 1:N Dimension Joins Causing Metric Inflation
- Joining a fact table to a dimension that is not unique on the join key (e.g., multi-region or multi-authorization customer rows) silently multiplies fact totals.
- **Fix**: deduplicate the dimension in a CTE (`GROUP BY key` or `ROW_NUMBER() OVER (PARTITION BY key ORDER BY updated_at DESC)`) before joining.
