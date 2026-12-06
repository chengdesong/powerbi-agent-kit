# Report Design & IBCS Standards

> Principles synthesized from IBCS (International Business Communication Standards), Microsoft Power BI / Fabric guidance, and Kurt Buhler's modeling & visualization practices.

Design reports for **cognitive clarity**, not by blindly copying legacy `.pbix` clutter.

---

## 1. Layout & Information Architecture (3-30-300 Rule)

1. **Detail Gradient (Top-Left → Bottom-Right)**:
   - **Top (3 seconds)**: 4–6 KPI cards showing headline results and YoY/plan variances.
   - **Middle (30 seconds)**: Trend line/column charts, IBCS variance bars, or combo charts.
   - **Bottom / Right (300 seconds)**: Granular breakdown table or matrix.
2. **Page Capacity & Slicer Restraint** (enforced by `pbi-kit gate`):
   - **Max 15 visuals per page** (`PBI-R04`) — prevents rendering lag and visual overload.
   - **Max 3 canvas slicers per page** (`PBI-R05`) — move low-frequency filters to the Filter Pane or a collapsible bookmark drawer.
   - One page answers one core business question; if a page answers two, split it.
3. **Grid Discipline & Margins**:
   - Confirm `page.json` dimensions (`1280×720` default) before placing visuals.
   - Use `24–32px` outer margins and `>=16px` gaps between adjacent visuals; compute coordinates arithmetically rather than eyeballing.
4. **Git-Friendly Naming**:
   - Use semantic folder names (`pg01Overview`, `v01KpiRevenue`) instead of random hex IDs.

---

## 2. IBCS Business Charts & Variance Communication

1. **Always Pair Actuals with a Benchmark**:
   - Present Actual (`AC`) alongside Budget/Plan (`BU`) or Prior Year (`PY`), showing both **Absolute Variance (`Δ = AC - Plan`)** and **Relative Variance (`Δ% = DIVIDE(Δ, Plan)`)**.
2. **Consistent Semantic Colors**:
   - Use consistent `good` / `bad` / `neutral` colors (see [examples/saas-clean-theme.json](../examples/saas-clean-theme.json)); avoid rainbow palettes.
3. **Axis Discipline**:
   - Bar/column value axes must start at `0` to avoid visual distortion.
   - Percentage axes: lock `0%–100%` only for composition shares; never clamp achievement rates (>100%) or margins (potentially negative).

---

## 3. Clean SaaS Canvas & Anti-Pattern Red Lines

1. **Cool-Gray Canvas + Rounded White Cards**:
   - `#F8FAFC` canvas with `#FFFFFF` cards, `#E2E8F0` `1px` borders, and `6px` radius (included in `saas-clean-theme.json`).
   - Maximize Data-Ink Ratio: disable redundant legends, gridlines, and visual headers on static cards.
2. **Header Navigation (`1280×55`)**:
   - Prefer a clean `1280×55` top bar with a horizontal `pageNavigator` and key global slicers.
3. **Engineering Red Lines** (enforced by `pbi-kit gate`):
   - Never stack 50+ single-metric card visuals on one page — use **New Card reference labels**, **Small Multiples**, or a **Matrix with SVG sparklines**.
   - Never use invisible Unicode characters (`\u200e`) to pad page names (`PBI-R06`).
   - Never leave `demo*`, `backup*`, `temp*`, or `test*` pages in a release (`PBI-R06`).
