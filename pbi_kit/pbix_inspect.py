#!/usr/bin/env python3
"""Cross-platform .pbix structure & data-source auditor (works on macOS, Linux, Windows).

Layout/visual/filter inspection uses pure Python stdlib (`zipfile` + `json`).
Embedded DataModel extraction (Power Query M, relationships, DAX tables/columns/measures)
uses the optional `pbixray` package, or can be skipped with `layout_only=True`.
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import Optional

DEFAULT_TABLE_PATTERN = r"\b(?:fact|dim|dwd|dws|dm|ods|stg|vw|tbl)_[A-Za-z0-9_]+\b"


def read_zip_text(zf: zipfile.ZipFile, name: str) -> str:
    """Decode a text entry inside a .pbix zip archive."""
    raw = zf.read(name)
    for enc in ("utf-8-sig", "utf-16-le", "utf-8", "utf-16"):
        try:
            return raw.decode(enc).replace("\x00", "")
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace").replace("\x00", "")


def classify_pq_source(expr: str, table_pattern: str = DEFAULT_TABLE_PATTERN) -> dict:
    """Classify a Power Query M expression by source type and referenced tables/paths."""
    low = expr.lower()
    is_manual = any(
        k in low
        for k in (
            "sharepoint.files",
            "sharepoint.contents",
            "sharepoint.tables",
            "excel.workbook",
            "csv.document",
            "folder.files",
            "file.contents",
            "web.contents",
        )
    )
    has_sql = (
        "sql.database" in low
        or "oledb" in low
        or "odbc" in low
        or "postgresql.database" in low
        or "mysql.database" in low
        or "snowflake.databases" in low
        or "googlebigquery.database" in low
    )
    is_enter_data = (
        "table.fromrows" in low
        or "binary.decompress" in low
        or low.strip().startswith("let\n") and "#table(" in low
    )
    dw_tables = sorted(set(re.findall(table_pattern, expr, re.IGNORECASE))) if table_pattern else []
    urls = sorted(set(re.findall(r"https?://[^\s\"')]+", expr)))
    unc_or_win = sorted(
        set(
            re.findall(
                r"(?:\\\\[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}[^\s\"']*|(?<![A-Za-z])[A-Za-z]:\\[^\s\"']+)",
                expr,
            )
        )
    )

    if has_sql and not is_manual:
        src_kind = "SQL_SERVER"
    elif is_manual and has_sql:
        src_kind = "HYBRID_SQL_AND_MANUAL"
    elif is_manual:
        src_kind = "MANUAL_SHAREPOINT_OR_FILE"
    elif is_enter_data:
        src_kind = "INLINE_OR_CALCULATED"
    else:
        src_kind = "OTHER_OR_PARAM"

    return {
        "source_kind": src_kind,
        "has_sql_dw": has_sql,
        "has_manual_file_or_sp": is_manual,
        "dw_tables": dw_tables,
        "urls": urls[:5],
        "file_paths": unc_or_win[:5],
    }


def _extract_filter_summary(raw_filters: Optional[str]) -> list[str]:
    if not raw_filters:
        return []
    try:
        items = json.loads(raw_filters)
    except Exception:
        return []
    out: list[str] = []
    for f in items:
        expr = f.get("expression", {}) or {}
        col = expr.get("Column", {}) or {}
        msr = expr.get("Measure", {}) or {}
        prop = col.get("Property") or msr.get("Property") or f.get("name") or "?"
        ent = (col.get("Expression", {}) or {}).get("SourceRef", {}).get("Entity") or (
            msr.get("Expression", {}) or {}
        ).get("SourceRef", {}).get("Entity")
        out.append(f"{ent}.{prop}" if ent else str(prop))
    return out


def parse_report_layout(pbix_path: Path, out_dir: Path) -> dict:
    """Extract pages, visuals, field bindings, and filters from Report/Layout into report_structure.md."""
    lines = [f"# `{pbix_path.name}` Report Layout & Visual Bindings\n"]
    summary: dict = {"pbix": str(pbix_path), "is_live_connection": False, "pages": []}

    with zipfile.ZipFile(pbix_path, "r") as zf:
        names = set(zf.namelist())
        conn_txt = read_zip_text(zf, "Connections").strip() if "Connections" in names else ""
        meta_txt = read_zip_text(zf, "Metadata").strip() if "Metadata" in names else ""
        lines.append(f"- `Connections`: `{conn_txt[:300]}`")
        lines.append(f"- `Metadata`: `{meta_txt[:300]}`")
        if "DataModel" not in names and "DataModelSchema" not in names:
            summary["is_live_connection"] = True
            lines.append("- **Model mode**: No embedded `DataModel` found (likely Live Connection / Thin Report).\n")

        if "DiagramLayout" in names:
            try:
                dl = json.loads(read_zip_text(zf, "DiagramLayout"))
                nodes = [n.get("nodeIndex") for d in dl.get("diagrams", []) for n in d.get("nodes", [])]
                if nodes:
                    lines.append(f"\n## Model Tables (DiagramLayout, {len(nodes)} items)\n")
                    lines.append(", ".join(f"`{n}`" for n in nodes) + "\n")
            except Exception:
                pass

        if "Report/Layout" not in names:
            (out_dir / "report_structure.md").write_text("\n".join(lines), encoding="utf-8")
            return summary

        layout = json.loads(read_zip_text(zf, "Report/Layout"))
        sections = sorted(layout.get("sections", []), key=lambda s: s.get("ordinal", 0))
        r_filters = _extract_filter_summary(layout.get("filters"))
        if r_filters:
            lines.append(f"- **Report-level filters**: `{r_filters}`\n")
        lines.append(f"## Pages & Visuals ({len(sections)} pages)\n")

        for idx, sec in enumerate(sections, 1):
            pname = sec.get("displayName", sec.get("name"))
            lines.append(f"### {idx}. {pname} ({sec.get('width')}x{sec.get('height')})\n")
            pf = _extract_filter_summary(sec.get("filters"))
            if pf:
                lines.append(f"- **Page filters**: `{pf}`")
            page_info: dict = {"index": idx, "name": pname, "page_filters": pf, "visuals": []}

            for vc in sec.get("visualContainers", []):
                cfg = json.loads(vc["config"]) if vc.get("config") else {}
                sv = cfg.get("singleVisual", {})
                vtype = sv.get("visualType", "group" if "singleVisualGroup" in cfg else "unknown")
                title = ""
                vc_objs = sv.get("vcObjects", {})
                if vc_objs.get("title"):
                    title = str(
                        vc_objs["title"][0]
                        .get("properties", {})
                        .get("text", {})
                        .get("expr", {})
                        .get("Literal", {})
                        .get("Value", "")
                    ).strip("'")
                if vtype == "textbox":
                    paras = sv.get("objects", {}).get("general", [{}])[0].get("properties", {}).get("paragraphs", [])
                    texts = [
                        r.get("value", "").strip()
                        for p in paras
                        for r in p.get("textRuns", [])
                        if r.get("value", "").strip()
                    ]
                    title = " / ".join(texts)[:180]
                projs = sv.get("projections", {})
                bindings = []
                for role, plist in projs.items():
                    refs = [p.get("queryRef", "") for p in plist if p.get("queryRef")]
                    if refs:
                        bindings.append(f"{role}=[{', '.join(refs)}]")
                vf = _extract_filter_summary(vc.get("filters"))
                lines.append(f"- `{cfg.get('name', '')}` | **{vtype}**" + (f" | Title/Text: `{title}`" if title else ""))
                if bindings:
                    lines.append(f"  - Field bindings: `{' ; '.join(bindings)}`")
                if vf:
                    lines.append(f"  - Visual filters: `{vf}`")
                page_info["visuals"].append({"type": vtype, "title": title, "bindings": bindings, "filters": vf})
            lines.append("")
            summary["pages"].append(page_info)

    (out_dir / "report_structure.md").write_text("\n".join(lines), encoding="utf-8")
    return summary


def parse_data_model(
    pbix_path: Path,
    out_dir: Path,
    is_live: bool,
    table_pattern: str = DEFAULT_TABLE_PATTERN,
) -> dict:
    """Extract DataModel via pbixray and write model_summary.md + data_source_audit.json."""
    if is_live:
        msg = "# DataModel Extraction Skipped (Live Connection mode; no embedded DataModel)\n"
        (out_dir / "model_summary.md").write_text(msg, encoding="utf-8")
        audit = {"pbix": str(pbix_path), "is_live_connection": True, "tables": []}
        (out_dir / "data_source_audit.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return audit

    try:
        from pbixray import PBIXRay
    except ImportError as exc:
        raise RuntimeError(
            "Optional dependency 'pbixray' is required for DataModel extraction. "
            "Install with: pip install 'powerbi-agent-kit[pbix]' (or re-run with --layout-only)."
        ) from exc

    model = PBIXRay(str(pbix_path))
    dumps: dict = {}
    for attr in ("schema", "relationships", "dax_tables", "dax_columns", "dax_measures", "power_query", "m_parameters"):
        df = getattr(model, attr)
        if df is not None:
            records = json.loads(df.to_json(orient="records", force_ascii=False, date_format="iso"))
            dumps[attr] = records
            (out_dir / f"{attr}.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            dumps[attr] = []

    mlines = [f"# `{pbix_path.name}` DataModel Extraction\n"]
    pq = dumps["power_query"]
    audit_tables = []
    mlines.append(f"## 1. Power Query Sources ({len(pq)})\n")
    for item in pq:
        tname = item.get("TableName", "")
        expr = item.get("Expression", "")
        cls = classify_pq_source(expr, table_pattern=table_pattern)
        audit_tables.append({"table_name": tname, **cls})
        mlines.append(f"### `{tname}` [{cls['source_kind']}]\n```powerquery\n{expr}\n```\n")

    rels = [
        r
        for r in dumps["relationships"]
        if not str(r.get("ToTableName", "")).startswith("LocalDateTable_")
        and not str(r.get("FromTableName", "")).startswith("LocalDateTable_")
    ]
    mlines.append(f"## 2. Relationships ({len(rels)} business relationships)\n")
    for r in rels:
        active = "active" if r.get("IsActive") else "inactive"
        mlines.append(
            f"- `{r.get('FromTableName')}.{r.get('FromColumnName')}` -> `{r.get('ToTableName')}.{r.get('ToColumnName')}` "
            f"({r.get('Cardinality')}, {r.get('CrossFilteringBehavior')}, {active})"
        )
    mlines.append("")

    dtables = [
        t for t in dumps["dax_tables"] if not str(t.get("TableName", "")).startswith(("LocalDateTable_", "DateTableTemplate_"))
    ]
    mlines.append(f"## 3. DAX Calculated Tables ({len(dtables)})\n")
    for t in dtables:
        audit_tables.append({
            "table_name": t.get("TableName"),
            "source_kind": "DAX_CALCULATED",
            "dw_tables": [],
            "urls": [],
            "file_paths": [],
        })
        mlines.append(f"### `{t.get('TableName')}`\n```dax\n{t.get('Expression')}\n```\n")

    dcols = [
        c for c in dumps["dax_columns"] if not str(c.get("TableName", "")).startswith(("LocalDateTable_", "DateTableTemplate_"))
    ]
    mlines.append(f"## 4. DAX Calculated Columns ({len(dcols)})\n")
    for c in dcols:
        mlines.append(f"- `{c.get('TableName')}.{c.get('ColumnName')}` = `{c.get('Expression')}`")
    mlines.append("")

    dmsrs = dumps["dax_measures"]
    mlines.append(f"## 5. DAX Measures ({len(dmsrs)})\n")
    for m in dmsrs:
        mlines.append(f"- **`{m.get('TableName')}.{m.get('Name')}`**:\n```dax\n{m.get('Expression')}\n```")

    (out_dir / "model_summary.md").write_text("\n".join(mlines), encoding="utf-8")

    kind_counts: dict[str, int] = {}
    all_dw_tables = sorted({tbl for a in audit_tables for tbl in a.get("dw_tables", [])})
    for a in audit_tables:
        kind_counts[a["source_kind"]] = kind_counts.get(a["source_kind"], 0) + 1
    audit = {
        "pbix": str(pbix_path),
        "is_live_connection": False,
        "summary_counts": {
            "pq_tables": len(pq),
            "dax_tables": len(dtables),
            "dax_columns": len(dcols),
            "dax_measures": len(dmsrs),
            "business_relationships": len(rels),
            "source_kind_breakdown": kind_counts,
        },
        "referenced_dw_tables": all_dw_tables,
        "tables": audit_tables,
    }
    (out_dir / "data_source_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    return audit


def inspect_pbix(
    pbix_path: Path,
    out_dir: Path,
    layout_only: bool = False,
    table_pattern: str = DEFAULT_TABLE_PATTERN,
) -> dict:
    """Inspect a .pbix file and write report_structure.md and data_source_audit.json."""
    pbix = pbix_path.expanduser().resolve()
    if not pbix.exists():
        raise FileNotFoundError(f"File not found: {pbix}")
    out = out_dir.expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    rep = parse_report_layout(pbix, out)
    if layout_only:
        audit = {
            "pbix": str(pbix),
            "layout_only": True,
            "is_live_connection": rep["is_live_connection"],
            "pages": len(rep["pages"]),
        }
        (out / "data_source_audit.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return {"report": rep, "audit": audit}

    audit = parse_data_model(pbix, out, rep["is_live_connection"], table_pattern=table_pattern)
    return {"report": rep, "audit": audit}
