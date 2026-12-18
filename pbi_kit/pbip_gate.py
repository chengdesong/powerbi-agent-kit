#!/usr/bin/env python3
"""Deterministic quality gate checker for Power BI PBIP projects (TMDL + PBIR).

Built-in rules:
  - PBI-P01 (error): PBIP project structure, entry JSON contracts (.pbip, definition.pbir,
    definition.pbism), relative forward-slash paths, resourcePackages, and TMDL anchors.
  - PBI-P02 (error): File integrity & UTF-8 (no BOM) encoding across all PBIP files;
    rejects OS junk files (.DS_Store, ._*), illegal Windows suffixes, 0-byte, NUL bytes,
    and malformed or double-serialized JSON.
  - PBI-M00 (error): Missing TMDL definition/tables directory.
  - PBI-M01 (error/warning): Every TMDL measure requires `formatString` (error)
    and a `///` description comment (warning).
  - PBI-M02 (warning): Bidirectional relationship (`bothDirections`) detected.
  - PBI-M03 (warning): Raw `/` division in DAX measure/UDF without `DIVIDE()`.
  - PBI-M04 (warning): Numeric Key/ID/Year column missing `summarizeBy: none`.
  - PBI-M05 (warning): DAX `FILTER(ALL(...))` full-table scan anti-pattern.
  - PBI-D01 (error): M partition contains SQL write/DDL statements.
  - PBI-D02 (error): DAX measure or UDF uses a DAX reserved keyword as a `VAR` name.
  - PBI-F01 (error/warning): `functions.tmdl` DAX UDFs require `compatibilityLevel >= 1702`
    (error) and `///` description comments (warning).
  - PBI-H01 (error/warning): Any `htmlContent*` visual must be declared in `report.json`
    `publicCustomVisuals` (error); non-certified variants emit a warning.
  - PBI-H02 (error): HTML Content DAX measures (`HTML_*` or bound to `content`) must not
    contain DOMPurify-blocked tags or external URLs.
  - PBI-H03 (error): `htmlContent*` visuals must bind measures to `queryState.content`.
  - PBI-S01 (error/warning): M partition contains plaintext credentials (error)
    or hardcoded local user paths (warning).
  - PBI-R01 (error): PBIR visual field binding references unknown table or missing
    Column/Measure in TMDL.
  - PBI-R02 (error): pages.json `pageOrder` / `activePageName` references a missing page.json.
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

HTML_CONTENT_SECURE_GUID = "htmlContent443BE3AD55E043BF878BED274D3A6865"
HTML_CONTENT_ALLOWED_ROLES = frozenset({"content", "sampling", "tooltips", "stylesheet"})
HTML_FORBID_TAG_RE = re.compile(r"<\s*(?:script|iframe|object|embed|link|meta|base)\b", re.IGNORECASE)
HTML_EXTERNAL_URL_RE = re.compile(r"https?://(?!www\.w3\.org/2000/svg\b)[^\s'\"<>]+", re.IGNORECASE)

TMDL_MEASURE_PROP_RE = re.compile(
    r"^(?:formatString\s*:|formatStringDefinition\b|displayFolder\s*:|lineageTag\s*:|annotation\s+|isHidden\b|dataCategory\s*:|changedProperty\s*=|detailRowsDefinition\b|kpi\b)"
)
DAX_VAR_DECL_RE = re.compile(r"\bVAR\s+([A-Za-z_][A-Za-z0-9_]*)\s*=", re.IGNORECASE)
DAX_RESERVED_VAR_NAMES = frozenset(
    {
        "HINT", "MEASURE", "TABLE", "COLUMN", "ORDER", "VAR", "RETURN", "TRUE", "FALSE",
        "IN", "NOT", "AND", "OR", "ASC", "DESC", "DEFINE", "EVALUATE", "START", "AT", "BY",
        "CREATE", "FUNCTION", "INTEGER", "DOUBLE", "STRING", "BOOLEAN", "CURRENCY",
        "DATETIME", "VARIANT",
    }
)

OS_JUNK_NAMES = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})
JSON_OBJECT_SUFFIXES = frozenset({".pbip", ".pbir", ".pbism", ".json"})
TEXT_INTEGRITY_SUFFIXES = frozenset({".pbip", ".pbir", ".pbism", ".json", ".tmdl"})


def _unquote_tmdl_name(raw: str) -> str:
    s = raw.strip()
    if s.startswith("'") and s.endswith("'") and len(s) >= 2:
        return s[1:-1].replace("''", "'")
    return s


def _strip_dax_code_line(line: str, in_string: bool, in_block_comment: bool = False) -> Tuple[str, bool, bool]:
    """Strip DAX strings and comments (// and /* ... */) to isolate executable DAX tokens."""
    out: List[str] = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if in_block_comment:
            if ch == "*" and i + 1 < n and line[i + 1] == "/":
                in_block_comment = False
                out.append(" ")
                i += 2
                continue
            i += 1
            continue
        if in_string:
            if ch == '"':
                if i + 1 < n and line[i + 1] == '"':
                    i += 2
                    continue
                in_string = False
                out.append(" ")
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(" ")
            i += 1
            continue
        if ch == "/" and i + 1 < n and line[i + 1] == "/":
            break
        if ch == "/" and i + 1 < n and line[i + 1] == "*":
            in_block_comment = True
            out.append(" ")
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out), in_string, in_block_comment


def _check_dax_reserved_vars(code_only: str, owner_label: str, file_path: str, findings: List[dict]) -> None:
    """Flag DAX reserved keywords used as VAR identifiers (PBI-D02)."""
    for m in DAX_VAR_DECL_RE.finditer(code_only):
        vname = m.group(1)
        if vname.upper() in DAX_RESERVED_VAR_NAMES:
            findings.append({
                "rule": "PBI-D02",
                "severity": "error",
                "file": file_path,
                "message": (
                    f"{owner_label} uses DAX reserved keyword '{vname}' as VAR name; "
                    f"rename with a safe prefix (e.g., 'v{vname}')."
                ),
            })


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
            findings.append({"rule": rule_id, "severity": severity, "file": str(tmdl_file), "message": message})
        if must_not_match and re.search(must_not_match, m_text, re.IGNORECASE):
            findings.append({"rule": rule_id, "severity": severity, "file": str(tmdl_file), "message": message})

    return findings


def _parse_tmdl_tables_with_bodies(
    model_dir: Path, custom_rules: Optional[Dict[str, Any]] = None
) -> Tuple[Dict[str, Dict[str, Set[str]]], Dict[Tuple[str, str], Tuple[str, str]], List[dict]]:
    """Parse TMDL table files, returning (tables, measure_bodies, findings)."""
    tables: Dict[str, Dict[str, Set[str]]] = {}
    measure_bodies: Dict[Tuple[str, str], Tuple[str, str]] = {}
    findings: List[dict] = []
    tables_dir = model_dir / "definition" / "tables"
    if not tables_dir.exists():
        findings.append({
            "rule": "PBI-M00",
            "severity": "error",
            "file": str(model_dir),
            "message": f"Missing TMDL tables directory: {tables_dir}",
        })
        return tables, measure_bodies, findings

    for tmdl_file in sorted(tables_dir.glob("*.tmdl")):
        lines = tmdl_file.read_text(encoding="utf-8", errors="replace").splitlines()
        table_name = tmdl_file.stem
        measures: Set[str] = set()
        columns: Set[str] = set()

        in_measure = False
        cur_measure = ""
        has_format = False
        has_doc = False
        measure_expr_lines: List[str] = []
        in_dax_str = False
        in_dax_blk = False
        in_column = False
        cur_col = ""
        col_data_type = ""
        col_has_summarize_none = False
        in_m_partition = False
        m_lines: List[str] = []

        def flush_measure() -> None:
            nonlocal in_measure, cur_measure, has_format, has_doc, measure_expr_lines, in_dax_str, in_dax_blk
            if not in_measure:
                return
            measure_bodies[(table_name, cur_measure)] = (str(tmdl_file), "\n".join(measure_expr_lines))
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
            measure_expr_lines = []
            in_dax_str = False
            in_dax_blk = False

        def flush_column() -> None:
            nonlocal in_column, cur_col, col_data_type, col_has_summarize_none
            if not in_column:
                return
            if col_data_type in NUMERIC_TYPES and KEY_COL_RE.search(cur_col) and not col_has_summarize_none:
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
                    rhs_raw = line.split("=", 1)[1].strip()
                    if rhs_raw and rhs_raw != "```":
                        measure_expr_lines.append(rhs_raw)
                        code_only, in_dax_str, in_dax_blk = _strip_dax_code_line(rhs_raw, in_dax_str, in_dax_blk)
                        _check_dax_reserved_vars(code_only, f"Measure '{table_name}.{cur_measure}'", str(tmdl_file), findings)
                        rhs = URL_RE.sub("", code_only)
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

            if in_measure and stripped and stripped != "```" and not TMDL_MEASURE_PROP_RE.match(stripped) and not stripped.startswith("///"):
                measure_expr_lines.append(line)
                code_only, in_dax_str, in_dax_blk = _strip_dax_code_line(stripped, in_dax_str, in_dax_blk)
                _check_dax_reserved_vars(code_only, f"Measure '{table_name}.{cur_measure}'", str(tmdl_file), findings)
                line_no_urls = URL_RE.sub("", code_only)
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
        rel_text = rel_file.read_text(encoding="utf-8", errors="replace")
        if "bothDirections" in rel_text:
            findings.append({
                "rule": "PBI-M02",
                "severity": "warning",
                "file": str(rel_file),
                "message": "Bidirectional relationship (`bothDirections`) detected; ensure it is explicitly justified.",
            })

    return tables, measure_bodies, findings


def parse_tmdl_tables(
    model_dir: Path, custom_rules: Optional[Dict[str, Any]] = None
) -> Tuple[Dict[str, Dict[str, Set[str]]], List[dict]]:
    """Parse TMDL table files and collect fields plus PBI-M*/D*/S*/C* findings."""
    tables, _bodies, findings = _parse_tmdl_tables_with_bodies(model_dir, custom_rules=custom_rules)
    return tables, findings


def validate_functions_tmdl(model_dir: Path) -> List[dict]:
    """Validate `definition/functions.tmdl` compatibilityLevel and UDF hygiene (PBI-F01)."""
    findings: List[dict] = []
    func_file = model_dir / "definition" / "functions.tmdl"
    if not func_file.exists():
        return findings

    db_file = model_dir / "definition" / "database.tmdl"
    compat_level = None
    if db_file.exists():
        db_text = db_file.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"compatibilityLevel\s*:\s*(\d+)", db_text)
        if m:
            compat_level = int(m.group(1))
    if compat_level is None or compat_level < 1702:
        findings.append({
            "rule": "PBI-F01",
            "severity": "error",
            "file": str(db_file if db_file.exists() else func_file),
            "message": f"DAX UDFs in functions.tmdl require compatibilityLevel >= 1702 (found: {compat_level}).",
        })

    lines = func_file.read_text(encoding="utf-8", errors="replace").splitlines()
    cur_func = ""
    in_fn_str = False
    in_fn_blk = False
    for idx, line in enumerate(lines):
        stripped = line.strip()
        m_fn = re.match(r"^\s*function\s+([^=]+?)\s*=", line)
        if m_fn:
            cur_func = _unquote_tmdl_name(m_fn.group(1))
            in_fn_str = False
            in_fn_blk = False
            if idx == 0 or not lines[idx - 1].strip().startswith("///"):
                findings.append({
                    "rule": "PBI-F01",
                    "severity": "warning",
                    "file": str(func_file),
                    "message": f"Function '{cur_func}' is missing `///` description.",
                })
            continue
        if cur_func and stripped and not stripped.startswith("///") and not stripped.startswith("//"):
            code_only, in_fn_str, in_fn_blk = _strip_dax_code_line(stripped, in_fn_str, in_fn_blk)
            _check_dax_reserved_vars(code_only, f"Function '{cur_func}'", str(func_file), findings)
            if RAW_DIVIDE_RE.search(code_only) and "DIVIDE(" not in code_only.upper():
                findings.append({
                    "rule": "PBI-M03",
                    "severity": "warning",
                    "file": str(func_file),
                    "message": f"Function '{cur_func}' uses raw `/` division; prefer DIVIDE() to guard against zero denominator.",
                })

    return findings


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


def validate_html_content_measures(
    measure_bodies: Dict[Tuple[str, str], Tuple[str, str]],
    html_bound_measures: Set[Tuple[str, str]],
) -> List[dict]:
    """Validate HTML Content DAX measures against DOMPurify-blocked tags and external URLs (PBI-H02)."""
    findings: List[dict] = []
    for (tbl, mname), (tmdl_path, body) in sorted(measure_bodies.items()):
        is_html_measure = mname.upper().startswith("HTML_") or (tbl, mname) in html_bound_measures
        if not is_html_measure:
            continue
        m_tag = HTML_FORBID_TAG_RE.search(body)
        if m_tag:
            findings.append({
                "rule": "PBI-H02",
                "severity": "error",
                "file": tmdl_path,
                "message": f"HTML Content measure '{tbl}.{mname}' contains prohibited tag '{m_tag.group(0)}' blocked by DOMPurify.",
            })
        m_url = HTML_EXTERNAL_URL_RE.search(body)
        if m_url:
            findings.append({
                "rule": "PBI-H02",
                "severity": "error",
                "file": tmdl_path,
                "message": f"HTML Content measure '{tbl}.{mname}' references external URL '{m_url.group(0)}' prohibited under zero-privilege sandbox.",
            })
    return findings


def _is_pbip_json_file(fp: Path) -> bool:
    return fp.name == ".platform" or fp.suffix.lower() in JSON_OBJECT_SUFFIXES


def _is_pbip_text_file(fp: Path) -> bool:
    return fp.name == ".platform" or fp.suffix.lower() in TEXT_INTEGRITY_SUFFIXES


def validate_file_integrity_and_encoding(
    root: Path, model_dir: Path, report_dir: Path
) -> Tuple[Dict[Path, dict], List[dict]]:
    """Validate UTF-8 (no BOM), zero NUL bytes, JSON syntax/root-object, and clean filenames (PBI-P02)."""
    findings: List[dict] = []
    parsed_json: Dict[Path, dict] = {}
    candidate_files: List[Path] = []
    seen: Set[Path] = set()

    for fp in sorted(root.iterdir()):
        if fp.is_file() and fp not in seen:
            seen.add(fp)
            candidate_files.append(fp)
    for base in (model_dir, report_dir):
        if base.exists():
            for fp in sorted(base.rglob("*")):
                if fp.is_file() and fp not in seen:
                    seen.add(fp)
                    candidate_files.append(fp)

    for fp in candidate_files:
        name = fp.name
        if name in OS_JUNK_NAMES or name.startswith("._"):
            findings.append({
                "rule": "PBI-P02",
                "severity": "error",
                "file": str(fp),
                "message": f"OS metadata/junk file '{name}' must not be present in PBIP project or delivery package.",
            })
            continue
        if name.endswith(".") or name.endswith(" "):
            findings.append({
                "rule": "PBI-P02",
                "severity": "error",
                "file": str(fp),
                "message": f"Filename '{name}' ends with a dot or space, which is illegal on Windows NTFS/Win32.",
            })
            continue

        if not _is_pbip_text_file(fp):
            continue

        raw = fp.read_bytes()
        if len(raw) == 0:
            findings.append({
                "rule": "PBI-P02",
                "severity": "error",
                "file": str(fp),
                "message": f"PBIP file '{name}' is empty (0 bytes).",
            })
            continue

        nul_count = raw.count(b"\x00")
        if nul_count > 0:
            findings.append({
                "rule": "PBI-P02",
                "severity": "error",
                "file": str(fp),
                "message": f"File '{name}' contains {nul_count}/{len(raw)} NUL (0x00) bytes.",
            })
            continue

        if raw.startswith(b"\xef\xbb\xbf"):
            findings.append({
                "rule": "PBI-P02",
                "severity": "error",
                "file": str(fp),
                "message": f"File '{name}' has UTF-8 BOM (EF BB BF); PBIP requires UTF-8 without BOM.",
            })
            raw_decode = raw[3:]
        else:
            raw_decode = raw

        try:
            text = raw_decode.decode("utf-8")
        except UnicodeDecodeError as exc:
            findings.append({
                "rule": "PBI-P02",
                "severity": "error",
                "file": str(fp),
                "message": f"File '{name}' is not valid UTF-8: {exc}",
            })
            continue

        if _is_pbip_json_file(fp):
            try:
                obj = json.loads(text)
            except json.JSONDecodeError as exc:
                findings.append({
                    "rule": "PBI-P02",
                    "severity": "error",
                    "file": str(fp),
                    "message": f"Invalid JSON in '{name}' at line {exc.lineno}, column {exc.colno}: {exc.msg}",
                })
                continue
            if not isinstance(obj, dict):
                extra = " (looks like double-serialized JSON string)" if isinstance(obj, str) else ""
                findings.append({
                    "rule": "PBI-P02",
                    "severity": "error",
                    "file": str(fp),
                    "message": f"JSON root in '{name}' must be an object (dict), got {type(obj).__name__}{extra}.",
                })
                continue
            parsed_json[fp] = obj

    return parsed_json, findings


def validate_pbip_structure_and_refs(
    root: Path,
    model_dir: Path,
    report_dir: Path,
    parsed_json: Dict[Path, dict],
) -> List[dict]:
    """Validate .pbip, definition.pbir, definition.pbism, relative paths, resourcePackages, and TMDL anchors (PBI-P01)."""
    findings: List[dict] = []

    pbip_files = sorted(root.glob("*.pbip"))
    if not pbip_files:
        findings.append({
            "rule": "PBI-P01",
            "severity": "error",
            "file": str(root),
            "message": f"Missing entry .pbip file under project root '{root}'.",
        })
    else:
        for pf in pbip_files:
            pdata = parsed_json.get(pf)
            if pdata is None:
                continue
            if not isinstance(pdata.get("version"), str) or not pdata["version"].strip():
                findings.append({
                    "rule": "PBI-P01",
                    "severity": "error",
                    "file": str(pf),
                    "message": f"Entry file '{pf.name}' is missing string 'version'.",
                })
            artifacts = pdata.get("artifacts")
            if not isinstance(artifacts, list) or not artifacts:
                findings.append({
                    "rule": "PBI-P01",
                    "severity": "error",
                    "file": str(pf),
                    "message": f"Entry file '{pf.name}' must define a non-empty 'artifacts' array.",
                })
                continue
            found_report_ref = False
            for item in artifacts:
                if isinstance(item, dict) and isinstance(item.get("report"), dict):
                    rpath = item["report"].get("path")
                    if isinstance(rpath, str) and rpath.strip():
                        found_report_ref = True
                        if "\\" in rpath:
                            findings.append({
                                "rule": "PBI-P01",
                                "severity": "error",
                                "file": str(pf),
                                "message": f"Report artifact path '{rpath}' in '{pf.name}' must use forward slashes '/'.",
                            })
                        resolved = (root / rpath.replace("\\", "/")).resolve()
                        if not resolved.is_dir():
                            findings.append({
                                "rule": "PBI-P01",
                                "severity": "error",
                                "file": str(pf),
                                "message": f"Report artifact path '{rpath}' in '{pf.name}' does not exist.",
                            })
            if not found_report_ref:
                findings.append({
                    "rule": "PBI-P01",
                    "severity": "error",
                    "file": str(pf),
                    "message": f"Entry file '{pf.name}' has no valid artifacts[*].report.path reference.",
                })

    pbir_path = report_dir / "definition.pbir"
    if not pbir_path.exists():
        findings.append({
            "rule": "PBI-P01",
            "severity": "error",
            "file": str(pbir_path),
            "message": f"Missing required report definition entry file '{pbir_path.name}'.",
        })
    elif pbir_path in parsed_json:
        pbir = parsed_json[pbir_path]
        ver = pbir.get("version")
        schema_val = pbir.get("$schema")
        is_enhanced_pbir = (report_dir / "definition" / "report.json").exists()
        if not isinstance(ver, str) or not ver.strip():
            findings.append({
                "rule": "PBI-P01",
                "severity": "error",
                "file": str(pbir_path),
                "message": "definition.pbir is missing required string 'version'.",
            })
        elif is_enhanced_pbir and ver != "4.0":
            findings.append({
                "rule": "PBI-P01",
                "severity": "error",
                "file": str(pbir_path),
                "message": f"Enhanced PBIR report (with definition/report.json) requires definition.pbir version '4.0', got '{ver}'.",
            })
        if schema_val is not None and (not isinstance(schema_val, str) or "definitionProperties" not in schema_val):
            findings.append({
                "rule": "PBI-P01",
                "severity": "error",
                "file": str(pbir_path),
                "message": f"definition.pbir '$schema' is invalid for PBIR: '{schema_val}'.",
            })
        ds_ref = pbir.get("datasetReference")
        if not isinstance(ds_ref, dict):
            findings.append({
                "rule": "PBI-P01",
                "severity": "error",
                "file": str(pbir_path),
                "message": "definition.pbir must contain object 'datasetReference'.",
            })
        else:
            by_path = ds_ref.get("byPath")
            by_conn = ds_ref.get("byConnection")
            if isinstance(by_path, dict):
                rel_sm = by_path.get("path")
                if not isinstance(rel_sm, str) or not rel_sm.strip():
                    findings.append({
                        "rule": "PBI-P01",
                        "severity": "error",
                        "file": str(pbir_path),
                        "message": "definition.pbir datasetReference.byPath.path must be a non-empty string.",
                    })
                else:
                    if "\\" in rel_sm:
                        findings.append({
                            "rule": "PBI-P01",
                            "severity": "error",
                            "file": str(pbir_path),
                            "message": f"datasetReference.byPath.path '{rel_sm}' must use forward slashes '/'.",
                        })
                    if Path(rel_sm).is_absolute() or re.match(r"^[A-Za-z]:", rel_sm):
                        findings.append({
                            "rule": "PBI-P01",
                            "severity": "error",
                            "file": str(pbir_path),
                            "message": f"datasetReference.byPath.path '{rel_sm}' must be a relative path, not absolute.",
                        })
                    else:
                        resolved_sm = (report_dir / rel_sm.replace("\\", "/")).resolve()
                        if not resolved_sm.is_dir():
                            findings.append({
                                "rule": "PBI-P01",
                                "severity": "error",
                                "file": str(pbir_path),
                                "message": f"datasetReference.byPath.path '{rel_sm}' does not resolve to an existing SemanticModel directory.",
                            })
                        elif resolved_sm != model_dir.resolve():
                            findings.append({
                                "rule": "PBI-P01",
                                "severity": "error",
                                "file": str(pbir_path),
                                "message": (
                                    f"datasetReference.byPath.path '{rel_sm}' resolves to '{resolved_sm.name}', "
                                    f"expected '{model_dir.name}'."
                                ),
                            })
            elif not isinstance(by_conn, dict):
                findings.append({
                    "rule": "PBI-P01",
                    "severity": "error",
                    "file": str(pbir_path),
                    "message": "definition.pbir datasetReference must specify either 'byPath' or 'byConnection'.",
                })

    pbism_path = model_dir / "definition.pbism"
    if not pbism_path.exists():
        findings.append({
            "rule": "PBI-P01",
            "severity": "error",
            "file": str(pbism_path),
            "message": f"Missing required semantic model entry file '{pbism_path.name}'.",
        })
    elif pbism_path in parsed_json:
        pbism = parsed_json[pbism_path]
        ver = pbism.get("version")
        if not isinstance(ver, str) or not ver.strip():
            findings.append({
                "rule": "PBI-P01",
                "severity": "error",
                "file": str(pbism_path),
                "message": "definition.pbism is missing required string 'version'.",
            })

    report_json = report_dir / "definition" / "report.json"
    if report_json in parsed_json:
        rdata = parsed_json[report_json]
        res_pkgs = rdata.get("resourcePackages", [])
        if isinstance(res_pkgs, list):
            for pkg in res_pkgs:
                if not isinstance(pkg, dict):
                    continue
                pkg_type = str(pkg.get("type") or "")
                items = pkg.get("items", [])
                if not isinstance(items, list):
                    continue
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    ipath = item.get("path")
                    if not isinstance(ipath, str) or not ipath.strip():
                        continue
                    if pkg_type in ("RegisteredResources", "SharedResources"):
                        expected = report_dir / "StaticResources" / pkg_type / ipath
                        if not expected.is_file():
                            findings.append({
                                "rule": "PBI-P01",
                                "severity": "error",
                                "file": str(report_json),
                                "message": f"{pkg_type} item '{ipath}' not found at '{expected.relative_to(report_dir)}'.",
                            })

    db_file = model_dir / "definition" / "database.tmdl"
    if not db_file.exists():
        findings.append({
            "rule": "PBI-P01",
            "severity": "error",
            "file": str(db_file),
            "message": "Missing required TMDL file 'definition/database.tmdl'.",
        })
    else:
        try:
            db_lines = [ln.strip() for ln in db_file.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("///")]
            if not db_lines or not db_lines[0].startswith("database"):
                findings.append({
                    "rule": "PBI-P01",
                    "severity": "error",
                    "file": str(db_file),
                    "message": "definition/database.tmdl must declare 'database <name>'.",
                })
        except UnicodeDecodeError:
            pass

    model_file = model_dir / "definition" / "model.tmdl"
    if not model_file.exists():
        findings.append({
            "rule": "PBI-P01",
            "severity": "error",
            "file": str(model_file),
            "message": "Missing required TMDL file 'definition/model.tmdl'.",
        })
    else:
        try:
            m_lines = model_file.read_text(encoding="utf-8").splitlines()
            non_empty = [ln.strip() for ln in m_lines if ln.strip() and not ln.strip().startswith("///")]
            if not non_empty or not non_empty[0].startswith("model "):
                findings.append({
                    "rule": "PBI-P01",
                    "severity": "error",
                    "file": str(model_file),
                    "message": "definition/model.tmdl must start with 'model <Name>'.",
                })
            tables_dir = model_dir / "definition" / "tables"
            for ln in m_lines:
                m_ref = re.match(r"^\s*ref\s+table\s+(.+?)\s*$", ln)
                if m_ref:
                    tname = _unquote_tmdl_name(m_ref.group(1))
                    if not (tables_dir / f"{tname}.tmdl").is_file():
                        findings.append({
                            "rule": "PBI-P01",
                            "severity": "error",
                            "file": str(model_file),
                            "message": f"model.tmdl references table '{tname}' but 'definition/tables/{tname}.tmdl' is missing.",
                        })
        except UnicodeDecodeError:
            pass

    return findings


def _validate_pbir_bindings_with_html(
    report_dir: Path,
    tables: Dict[str, Dict[str, Set[str]]],
    require_custom_theme: bool = False,
    max_visuals_per_page: int = 15,
    max_slicers_per_page: int = 3,
) -> Tuple[int, Set[Tuple[str, str]], List[dict]]:
    """Validate PBIR bindings, htmlContent* visuals, pageOrder integrity, and design standards."""
    findings: List[dict] = []
    html_bound_measures: Set[Tuple[str, str]] = set()
    html_visual_types_used: List[Tuple[Path, str]] = []
    pages_dir = report_dir / "definition" / "pages"
    visual_files = sorted(pages_dir.rglob("visual.json")) if pages_dir.exists() else []

    if pages_dir.exists():
        for page_dir in sorted(p for p in pages_dir.iterdir() if p.is_dir()):
            page_json = page_dir / "page.json"
            page_label = page_dir.name
            if page_json.exists():
                try:
                    pdata = json.loads(page_json.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    pdata = None
                if isinstance(pdata, dict):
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
                    "message": f"Page '{page_label}' has {len(page_visuals)} visuals (exceeds recommended max {max_visuals_per_page}).",
                })

            slicer_count = 0
            for vf in page_visuals:
                try:
                    vdata = json.loads(vf.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if isinstance(vdata, dict) and vdata.get("visual", {}).get("visualType") in {"slicer", "advancedSlicerVisual"}:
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
        try:
            data = json.loads(vf.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        visual_node = data.get("visual", {})
        vtype = str(visual_node.get("visualType") or "")
        refs: List[Tuple[str, str, str]] = []
        _extract_field_refs(visual_node.get("query", {}), refs)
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
        if vtype.lower().startswith("htmlcontent"):
            html_visual_types_used.append((vf, vtype))
            qstate = visual_node.get("query", {}).get("queryState", {})
            if not isinstance(qstate, dict):
                qstate = {}
            content_refs: List[Tuple[str, str, str]] = []
            _extract_field_refs(qstate.get("content", {}), content_refs)
            if not content_refs:
                findings.append({
                    "rule": "PBI-H03",
                    "severity": "error",
                    "file": str(vf),
                    "message": (
                        f"HTML Content visual '{vtype}' in '{vf.name}' must bind its HTML measure to "
                        f"queryState role 'content' (found roles: {sorted(qstate.keys())})."
                    ),
                })
            invalid_roles = sorted(r for r in qstate.keys() if r not in HTML_CONTENT_ALLOWED_ROLES)
            if invalid_roles:
                findings.append({
                    "rule": "PBI-H03",
                    "severity": "error",
                    "file": str(vf),
                    "message": (
                        f"HTML Content visual '{vtype}' in '{vf.name}' uses unsupported queryState role(s) "
                        f"{invalid_roles}; allowed roles are {sorted(HTML_CONTENT_ALLOWED_ROLES)}."
                    ),
                })
            for kind, entity, prop in content_refs:
                if kind == "Measure":
                    html_bound_measures.add((entity, prop))

    report_json = report_dir / "definition" / "report.json"
    registered_public_visuals: Set[str] = set()
    if report_json.exists():
        try:
            rdata = json.loads(report_json.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            rdata = None
        if isinstance(rdata, dict):
            if require_custom_theme:
                custom_theme = rdata.get("themeCollection", {}).get("customTheme", {}).get("name")
                if not custom_theme:
                    findings.append({
                        "rule": "PBI-R03",
                        "severity": "warning",
                        "file": str(report_json),
                        "message": "No customTheme registered in report.json.",
                    })
            pub_vis = rdata.get("publicCustomVisuals", [])
            if isinstance(pub_vis, list):
                registered_public_visuals = {str(x) for x in pub_vis}

    for vf, vtype in html_visual_types_used:
        if vtype not in registered_public_visuals:
            findings.append({
                "rule": "PBI-H01",
                "severity": "error",
                "file": str(report_json if report_json.exists() else vf),
                "message": f"HTML Content visual '{vtype}' used in '{vf.name}' is not declared in report.json publicCustomVisuals.",
            })
        if vtype != HTML_CONTENT_SECURE_GUID:
            findings.append({
                "rule": "PBI-H01",
                "severity": "warning",
                "file": str(vf),
                "message": f"Non-certified HTML Content visual '{vtype}' detected; prefer certified HTML Content Secure ({HTML_CONTENT_SECURE_GUID}).",
            })

    pages_json = pages_dir / "pages.json"
    if pages_json.exists():
        try:
            pdata = json.loads(pages_json.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            pdata = None
        if isinstance(pdata, dict):
            page_order = pdata.get("pageOrder", [])
            if isinstance(page_order, list):
                for pid in page_order:
                    if not (pages_dir / str(pid) / "page.json").exists():
                        findings.append({
                            "rule": "PBI-R02",
                            "severity": "error",
                            "file": str(pages_json),
                            "message": f"pageOrder references missing page '{pid}/page.json'.",
                        })
            active_page = pdata.get("activePageName")
            if isinstance(active_page, str) and active_page:
                if isinstance(page_order, list) and active_page not in page_order:
                    findings.append({
                        "rule": "PBI-R02",
                        "severity": "error",
                        "file": str(pages_json),
                        "message": f"activePageName '{active_page}' is not listed in pageOrder.",
                    })
                if not (pages_dir / active_page / "page.json").exists():
                    findings.append({
                        "rule": "PBI-R02",
                        "severity": "error",
                        "file": str(pages_json),
                        "message": f"activePageName references missing page '{active_page}/page.json'.",
                    })

    return len(visual_files), html_bound_measures, findings


def validate_pbir_bindings(
    report_dir: Path,
    tables: Dict[str, Dict[str, Set[str]]],
    require_custom_theme: bool = False,
    max_visuals_per_page: int = 15,
    max_slicers_per_page: int = 3,
) -> Tuple[int, List[dict]]:
    """Validate PBIR visual field bindings, pageOrder integrity, and design standards."""
    vcount, _html, findings = _validate_pbir_bindings_with_html(
        report_dir,
        tables,
        require_custom_theme=require_custom_theme,
        max_visuals_per_page=max_visuals_per_page,
        max_slicers_per_page=max_slicers_per_page,
    )
    return vcount, findings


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
            {"status": "FAIL", "error": f"Expected *.Report and *.SemanticModel under {root}"},
            2,
        )

    report_dir = report_dirs[0]
    model_dir = model_dirs[0]
    custom_rules = load_custom_rules(rules_file.expanduser().resolve()) if rules_file else None

    parsed_json, integrity_findings = validate_file_integrity_and_encoding(root, model_dir, report_dir)
    structure_findings = validate_pbip_structure_and_refs(root, model_dir, report_dir, parsed_json)
    tables, measure_bodies, model_findings = _parse_tmdl_tables_with_bodies(model_dir, custom_rules=custom_rules)
    func_findings = validate_functions_tmdl(model_dir)
    visual_count, html_bound_measures, report_findings = _validate_pbir_bindings_with_html(
        report_dir,
        tables,
        require_custom_theme=require_custom_theme,
        max_visuals_per_page=max_visuals_per_page,
        max_slicers_per_page=max_slicers_per_page,
    )
    html_findings = validate_html_content_measures(measure_bodies, html_bound_measures)

    all_findings = integrity_findings + structure_findings + model_findings + func_findings + report_findings + html_findings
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
