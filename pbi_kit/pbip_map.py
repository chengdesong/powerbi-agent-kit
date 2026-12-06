#!/usr/bin/env python3
"""Lightweight PBIP line-number & page indexer (`pbi-kit map`).

Allows AI agents to locate exact TMDL table/measure lines and PBIR page/visual
counts before reading or editing target files — avoiding blind full-repo scans.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional


def map_pbip(
    pbip_path: Path,
    filter_text: Optional[str] = None,
    summary_only: bool = False,
) -> dict:
    """Index TMDL tables, measures, relationships, and PBIR pages under a PBIP project."""
    target = pbip_path.expanduser().resolve()
    if not target.exists():
        raise FileNotFoundError(f"PBIP path not found: {target}")
    base_dir = target.parent if target.is_file() else target

    tmdl_tables = []
    measures = []
    rel_count = 0

    for tmdl in sorted(base_dir.rglob("*.tmdl")):
        lines = tmdl.read_text(encoding="utf-8", errors="ignore").splitlines()
        rel_p = tmdl.relative_to(base_dir).as_posix()
        if tmdl.name == "relationships.tmdl":
            rel_count += sum(1 for ln in lines if ln.strip().startswith("relationship "))
            continue
        for idx, ln in enumerate(lines, 1):
            st = ln.strip()
            if st.startswith("table "):
                tmdl_tables.append({
                    "table": st[6:].strip().strip("'"),
                    "file": rel_p,
                    "line": idx,
                })
            elif st.startswith("measure "):
                m_head = st[8:].split("=", 1)[0].strip().strip("'")
                measures.append({
                    "measure": m_head,
                    "file": rel_p,
                    "line": idx,
                })

    pages = []
    for pjson in sorted(base_dir.rglob("page.json")):
        try:
            pdata = json.loads(pjson.read_text(encoding="utf-8"))
            vis_cnt = len(list(pjson.parent.glob("visuals/*/visual.json")))
            pages.append({
                "page_id": pjson.parent.name,
                "display_name": pdata.get("displayName", ""),
                "visual_count": vis_cnt,
                "path": pjson.relative_to(base_dir).as_posix(),
            })
        except Exception:
            pass

    flt = (filter_text or "").strip().lower()
    if flt:
        tmdl_tables_out = [t for t in tmdl_tables if flt in t["table"].lower() or flt in t["file"].lower()]
        measures_out = [] if summary_only else [
            m for m in measures if flt in m["measure"].lower() or flt in m["file"].lower()
        ]
        pages_out = [p for p in pages if flt in p["display_name"].lower() or flt in p["page_id"].lower()]
    else:
        tmdl_tables_out = tmdl_tables[:40]
        measures_out = [] if summary_only else measures[:60]
        pages_out = pages

    out: dict = {
        "project_dir": str(base_dir),
        "table_count": len(tmdl_tables),
        "relationship_count": rel_count,
        "measure_count": len(measures),
        "page_count": len(pages),
        "tables": tmdl_tables_out,
        "measures": measures_out,
        "pages": pages_out,
    }
    if flt:
        out["filter"] = filter_text
    if summary_only:
        out["summary_only"] = True
    return out
