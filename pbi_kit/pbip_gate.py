#!/usr/bin/env python3
"""Deterministic quality gate checker for Power BI PBIP projects (TMDL + PBIR).

Built-in rules:
  - PBI-M00 (error): Missing TMDL definition/tables directory.
  - PBI-M01 (error/warning): Every TMDL measure requires `formatString` (error)
    and a `///` description comment (warning).
  - PBI-M02 (warning): Bidirectional relationship (`bothDirections`) detected.
  - PBI-M03 (warning): Raw `/` division in DAX measure without `DIVIDE()`.
  - PBI-M04 (warning): Numeric Key/ID/Year column missing `summarizeBy: none`.
  - PBI-M05 (warning): DAX `FILTER(ALL(...))` full-table scan anti-pattern.
  - PBI-D01 (error): M partition contains SQL write/DDL statements.
  - PBI-S01 (error/warning): M partition contains plaintext credentials (error)
    or hardcoded local user paths (warning).
  - PBI-R01 (error): PBIR visual field binding references unknown table or missing
    Column/Measure in TMDL.
  - PBI-R02 (error): pages.json `pageOrder` references a missing page.json.
  - PBI-R03 (warning, opt-in): report.json missing `themeCollection.customTheme`.
  - PBI-R04 (warning): Page exceeds max visual count (default 15).
  - PBI-R05 (warning): Page exceeds max canvas slicer count (default 3).
  - PBI-R06 (warning): Page name contains demo/backup/temp residue or invisible chars.

Optional custom warehouse rules (`--rules-file` JSON):
  - PBI-C01 (error): M partition references a deprecated table.
  - Custom `pattern_rules`: `when_contains` + `must_match` / `must_not_match`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

SQL_WRITE_RE = re.compile(
    r"\b(INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|DROP\s+TABLE|ALTER\s+TABLE|TRUNCATE\s+TABLE)\b",
    re.IGNORECASE,
)
SECRET_RE = re.compile(
    r"(Password\s*=|Pwd\s*=|Bearer\s+[A-Za-z0-9\-._~+/]+=*)",
    re.IGNORECASE,
)
LOCAL_PATH_RE = re.compile(r"([A-Za-z]:\\Users\\|/Users/[A-Za-z0-9._-]+/)")
RAW_DIVIDE_RE = re.compile(r"(?<![</*])/(?![/*])")
URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
NUMERIC_TYPES = {"int64", "double", "decimal", "currency"}
KEY_COL_RE = re.compile(r"(?:^year$|key$|id$|_code$|code$)", re.IGNORECASE)
FILTER_ALL_RE = re.compile(r"\bFILTER\s*\(\s*ALL\s*\(", re.IGNORECASE)
INVISIBLE_CHARS = ("\u200e", "\u200f", "\u200b", "\ufeff")
DEMO_PAGE_RE = re.compile(r"(?:^|[\s_-])(demo|backup|bak|temp|tmp|test|copy)(?:$|[\s_\d-])", re.IGNORECASE)


def _unquote_tmdl_name(raw: str) -> str:
    s = raw.strip()
    if s.startswith("'") and s.endswith("'") and len(s) >= 2:
        return s[1:-1].replace("''", "'")
    return s


def load_custom_rules(rules_file: Path) -> Dict[str, Any]:
    """Load optional JSON custom warehouse rules."""
    data = json.loads(rules_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Custom rules file must be a JSON object: {rules_file}")
    return data


def apply_custom_rules(
    m_text: str, tmdl_file: Path, custom_rules: Optional[Dict[str, Any]]
) -> List[dict]:
    """Evaluate pluggable deprecated-table and pattern rules against M partition text."""
    if not custom_rules or not m_text:
        return []
    findings: List[dict] = []

    for tbl in custom_rules.get("deprecated_tables", []) or []:
        if isinstance(tbl, str) and tbl and re.search(rf"\b{re.escape(tbl)}\b", m_text, re.IGNORECASE):
            findings.append({
                "rule": "PBI-C01",
                "severity": "error",
                "file": str(tmdl_file),
                "message": f"M partition references deprecated table '{tbl}'.",
            })

    for rule in custom_rules.get("pattern_rules", []) or []:
        if not isinstance(rule, dict):
            continue
        when_contains = rule.get("when_contains", "")
        if when_contains and not re.search(re.escape(when_contains), m_text, re.IGNORECASE):
            continue
        rule_id = str(rule.get("id") or "PBI-C99")
        severity = str(rule.get("severity") or "error").lower()
        if severity not in ("error", "warning"):
            severity = "error"
        message = str(rule.get("message") or f"Custom rule {rule_id} violated.")
        must_match = rule.get("must_match")
        must_not_match = rule.get("must_not_match")

        if must_match and not re.search(must_match, m_text, re.IGNORECASE):
            findings.append({
                "rule": rule_id,
                "severity": severity,
                "file": str(tmdl_file),
                "message": message,
            })
        if must_not_match and re.search(must_not_match, m_text, re.IGNORECASE):
            findings.append({
                "rule": rule_id,
                "severity": severity,
                "file": str(tmdl_file),
                "message": message,
            })

    return findings


def parse_tmdl_tables(
    model_dir: Path, custom_rules: Optional[Dict[str, Any]] = None
) -> Tuple[Dict[str, Dict[str, Set[str]]], List[dict]]:
    """Parse TMDL table files and collect fields plus PBI-M*/D*/S*/C* findings."""
    tables: Dict[str, Dict[str, Set[str]]] = {}
    findings: List[dict] = []
    tables_dir = model_dir / "definition" / "tables"
    if not tables_dir.exists():
        findings.append({
            "rule": "PBI-M00",
            "severity": "error",
            "file": str(model_dir),
            "message": f"Missing TMDL tables directory: {tables_dir}",
        })
        return tables, findings

    for tmdl_file in sorted(tables_dir.glob("*.tmdl")):
        lines = tmdl_file.read_text(encoding="utf-8").splitlines()
        table_name = tmdl_file.stem
        measures: Set[str] = set()
        columns: Set[str] = set()

        in_measure = False
        cur_measure = ""
        has_format = False
        has_doc = False
        in_column = False
        cur_col = ""
        col_data_type = ""
        col_has_summarize_none = False
        in_m_partition = False
        m_lines: List[str] = []

        def flush_measure() -> None:
            nonlocal in_measure, cur_measure, has_format, has_doc
            if not in_measure:
                return
            if not has_format:
                findings.append({
                    "rule": "PBI-M01",
                    "severity": "error",
                    "file": str(tmdl_file),
                    "message": f"Measure '{table_name}.{cur_measure}' is missing required `formatString`.",
                })
            if not has_doc:
                findings.append({
                    "rule": "PBI-M01",
                    "severity": "warning",
                    "file": str(tmdl_file),
                    "message": f"Measure '{table_name}.{cur_measure}' is missing `///` description.",
                })
            in_measure = False
            cur_measure = ""
            has_format = False
            has_doc = False

        def flush_column() -> None:
            nonlocal in_column, cur_col, col_data_type, col_has_summarize_none
            if not in_column:
                return
            if (
                col_data_type in NUMERIC_TYPES
                and KEY_COL_RE.search(cur_col)
                and not col_has_summarize_none
            ):
                findings.append({
                    "rule": "PBI-M04",
                    "severity": "warning",
                    "file": str(tmdl_file),
                    "message": (
                        f"Numeric key/year column '{table_name}.{cur_col}' ({col_data_type}) "
                        "is missing `summarizeBy: none`."
                    ),
                })
            in_column = False
            cur_col = ""
            col_data_type = ""
            col_has_summarize_none = False

        for idx, line in enumerate(lines):
            stripped = line.strip()
            if line.startswith("table "):
                table_name = _unquote_tmdl_name(line[len("table "):])
                continue

            if re.match(r"^\tmeasure\s+", line):
                flush_measure()
                flush_column()
                in_m_partition = False
                m_part = line.split("=", 1)[0].strip()[len("measure "):].strip()
                cur_measure = _unquote_tmdl_name(m_part)
                measures.add(cur_measure)
                in_measure = True
                has_format = False
                has_doc = idx > 0 and lines[idx - 1].strip().startswith("///")
                if "=" in line:
                    rhs = URL_RE.sub("", line.split("=", 1)[1].strip())
                    if RAW_DIVIDE_RE.search(rhs) and "DIVIDE(" not in rhs.upper():
                        findings.append({
                            "rule": "PBI-M03",
                            "severity": "warning",
                            "file": str(tmdl_file),
                            "message": (
                                f"Measure '{table_name}.{cur_measure}' uses raw `/` division; "
                                "prefer DIVIDE() to guard against zero denominator."
                            ),
                        })
                    if FILTER_ALL_RE.search(rhs):
                        findings.append({
                            "rule": "PBI-M05",
                            "severity": "warning",
                            "file": str(tmdl_file),
                            "message": (
                                f"Measure '{table_name}.{cur_measure}' uses `FILTER(ALL(...))` full-table scan; "
                                "prefer `CALCULATE(..., REMOVEFILTERS(...))` or `KEEPFILTERS(...)`."
                            ),
                        })
                continue

            if re.match(r"^\tcolumn\s+", line):
                flush_measure()
                flush_column()
                in_m_partition = False
                c_part = line.strip()[len("column "):].strip()
                cur_col = _unquote_tmdl_name(c_part)
                columns.add(cur_col)
                in_column = True
                col_data_type = ""
                col_has_summarize_none = False
                continue

            if re.match(r"^\tpartition\s+", line):
                flush_measure()
                flush_column()
                in_m_partition = True
                continue

            if in_column:
                if stripped.startswith("dataType:"):
                    col_data_type = stripped.split(":", 1)[1].strip().lower()
                elif stripped.startswith("summarizeBy:") and stripped.split(":", 1)[1].strip().lower() == "none":
                    col_has_summarize_none = True

            if in_measure and stripped.startswith("formatString:"):
                has_format = True

            if in_measure and not stripped.startswith("formatString:") and not stripped.startswith("///"):
                line_no_urls = URL_RE.sub("", stripped)
                if RAW_DIVIDE_RE.search(line_no_urls) and "DIVIDE(" not in line_no_urls.upper():
                    findings.append({
                        "rule": "PBI-M03",
                        "severity": "warning",
                        "file": str(tmdl_file),
                        "message": (
                            f"Measure '{table_name}.{cur_measure}' uses raw `/` division; "
                            "prefer DIVIDE() to guard against zero denominator."
                        ),
                    })
                if FILTER_ALL_RE.search(line_no_urls):
                    findings.append({
                        "rule": "PBI-M05",
                        "severity": "warning",
                        "file": str(tmdl_file),
                        "message": (
                            f"Measure '{table_name}.{cur_measure}' uses `FILTER(ALL(...))` full-table scan; "
                            "prefer `CALCULATE(..., REMOVEFILTERS(...))` or `KEEPFILTERS(...)`."
                        ),
                    })

            if in_m_partition:
                m_lines.append(line)

        flush_measure()
        flush_column()
        tables[table_name] = {"measures": measures, "columns": columns}

        m_text = "\n".join(m_lines)
        if SQL_WRITE_RE.search(m_text):
            findings.append({
                "rule": "PBI-D01",
                "severity": "error",
                "file": str(tmdl_file),
                "message": "M partition contains prohibited SQL write/DDL statement.",
            })
        if SECRET_RE.search(m_text):
            findings.append({
                "rule": "PBI-S01",
                "severity": "error",
                "file": str(tmdl_file),
                "message": "M partition contains potential plaintext credential.",
            })
        if LOCAL_PATH_RE.search(m_text):
            findings.append({
                "rule": "PBI-S01",
                "severity": "warning",
                "file": str(tmdl_file),
                "message": "M partition references a hardcoded local user path.",
            })

        findings.extend(apply_custom_rules(m_text, tmdl_file, custom_rules))

    rel_file = model_dir / "definition" / "relationships.tmdl"
    if rel_file.exists():
        rel_text = rel_file.read_text(encoding="utf-8")
        if "bothDirections" in rel_text:
            findings.append({
                "rule": "PBI-M02",
                "severity": "warning",
                "file": str(rel_file),
                "message": "Bidirectional relationship (`bothDirections`) detected; ensure it is explicitly justified.",
            })

    return tables, findings


def _extract_field_refs(obj: object, out: List[Tuple[str, str, str]]) -> None:
    if isinstance(obj, dict):
        for kind in ("Column", "Measure"):
            if kind in obj and isinstance(obj[kind], dict):
                node = obj[kind]
                entity = node.get("Expression", {}).get("SourceRef", {}).get("Entity")
                prop = node.get("Property")
                if isinstance(entity, str) and isinstance(prop, str):
                    out.append((kind, entity, prop))
        for v in obj.values():
            _extract_field_refs(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _extract_field_refs(item, out)


def validate_pbir_bindings(
    report_dir: Path,
    tables: Dict[str, Dict[str, Set[str]]],
    require_custom_theme: bool = False,
    max_visuals_per_page: int = 15,
    max_slicers_per_page: int = 3,
) -> Tuple[int, List[dict]]:
    """Validate PBIR visual field bindings, pageOrder integrity, and design standards."""
    findings: List[dict] = []
    pages_dir = report_dir / "definition" / "pages"
    visual_files = sorted(pages_dir.rglob("visual.json")) if pages_dir.exists() else []

    if pages_dir.exists():
        for page_dir in sorted(p for p in pages_dir.iterdir() if p.is_dir()):
            page_json = page_dir / "page.json"
            page_label = page_dir.name
            if page_json.exists():
                pdata = json.loads(page_json.read_text(encoding="utf-8"))
                display_name = str(pdata.get("displayName") or "")
                raw_name = str(pdata.get("name") or "")
                page_label = display_name or raw_name or page_dir.name
                for label_field in (display_name, raw_name):
                    if any(ch in label_field for ch in INVISIBLE_CHARS):
                        findings.append({
                            "rule": "PBI-R06",
                            "severity": "warning",
                            "file": str(page_json),
                            "message": f"Page '{page_label}' contains invisible alignment characters (e.g. U+200E).",
                        })
                        break
                if DEMO_PAGE_RE.search(display_name) or DEMO_PAGE_RE.search(raw_name):
                    findings.append({
                        "rule": "PBI-R06",
                        "severity": "warning",
                        "file": str(page_json),
                        "message": f"Page '{page_label}' looks like an uncleaned demo/backup/temp page.",
                    })

            page_visuals = sorted(page_dir.rglob("visual.json"))
            if len(page_visuals) > max_visuals_per_page:
                findings.append({
                    "rule": "PBI-R04",
                    "severity": "warning",
                    "file": str(page_json if page_json.exists() else page_dir),
                    "message": (
                        f"Page '{page_label}' has {len(page_visuals)} visuals "
                        f"(exceeds recommended max {max_visuals_per_page})."
                    ),
                })

            slicer_count = 0
            for vf in page_visuals:
                vdata = json.loads(vf.read_text(encoding="utf-8"))
                if vdata.get("visual", {}).get("visualType") in {"slicer", "advancedSlicerVisual"}:
                    slicer_count += 1
            if slicer_count > max_slicers_per_page:
                findings.append({
                    "rule": "PBI-R05",
                    "severity": "warning",
                    "file": str(page_json if page_json.exists() else page_dir),
                    "message": (
                        f"Page '{page_label}' has {slicer_count} canvas slicers "
                        f"(exceeds recommended max {max_slicers_per_page}; move low-frequency filters to Filter Pane)."
                    ),
                })

    for vf in visual_files:
        data = json.loads(vf.read_text(encoding="utf-8"))
        refs: List[Tuple[str, str, str]] = []
        _extract_field_refs(data.get("visual", {}).get("query", {}), refs)
        for kind, entity, prop in refs:
            if entity not in tables:
                findings.append({
                    "rule": "PBI-R01",
                    "severity": "error",
                    "file": str(vf),
                    "message": f"Visual references unknown table '{entity}' ({kind} '{prop}').",
                })
                continue
            valid_set = tables[entity]["measures"] if kind == "Measure" else tables[entity]["columns"]
            if prop not in valid_set:
                findings.append({
                    "rule": "PBI-R01",
                    "severity": "error",
                    "file": str(vf),
                    "message": f"Visual references missing {kind} '{entity}.{prop}' not found in TMDL.",
                })

    if require_custom_theme:
        report_json = report_dir / "definition" / "report.json"
        if report_json.exists():
            rdata = json.loads(report_json.read_text(encoding="utf-8"))
            custom_theme = rdata.get("themeCollection", {}).get("customTheme", {}).get("name")
            if not custom_theme:
                findings.append({
                    "rule": "PBI-R03",
                    "severity": "warning",
                    "file": str(report_json),
                    "message": "No customTheme registered in report.json.",
                })

    pages_json = pages_dir / "pages.json"
    if pages_json.exists():
        pdata = json.loads(pages_json.read_text(encoding="utf-8"))
        for pid in pdata.get("pageOrder", []):
            if not (pages_dir / pid / "page.json").exists():
                findings.append({
                    "rule": "PBI-R02",
                    "severity": "error",
                    "file": str(pages_json),
                    "message": f"pageOrder references missing page '{pid}/page.json'.",
                })

    return len(visual_files), findings


def run_gate(
    pbip_path: Path,
    rules_file: Optional[Path] = None,
    require_custom_theme: bool = False,
    fail_on_warning: bool = False,
    max_visuals_per_page: int = 15,
    max_slicers_per_page: int = 3,
) -> Tuple[dict, int]:
    """Run all PBIP quality gates and return (summary_dict, exit_code)."""
    target = pbip_path.expanduser().resolve()
    root = target.parent if target.is_file() else target

    report_dirs = sorted(root.glob("*.Report"))
    model_dirs = sorted(root.glob("*.SemanticModel"))
    if not report_dirs or not model_dirs:
        return (
            {
                "status": "FAIL",
                "error": f"Expected *.Report and *.SemanticModel under {root}",
            },
            2,
        )

    custom_rules = load_custom_rules(rules_file.expanduser().resolve()) if rules_file else None
    tables, model_findings = parse_tmdl_tables(model_dirs[0], custom_rules=custom_rules)
    visual_count, report_findings = validate_pbir_bindings(
        report_dirs[0],
        tables,
        require_custom_theme=require_custom_theme,
        max_visuals_per_page=max_visuals_per_page,
        max_slicers_per_page=max_slicers_per_page,
    )
    all_findings = model_findings + report_findings
    errors = [f for f in all_findings if f["severity"] == "error"]
    warnings = [f for f in all_findings if f["severity"] == "warning"]

    failed = bool(errors) or (fail_on_warning and bool(warnings))
    summary = {
        "status": "FAIL" if failed else "PASS",
        "project_root": str(root),
        "tables_checked": len(tables),
        "visuals_checked": visual_count,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "findings": all_findings,
    }
    return summary, (2 if failed else 0)
