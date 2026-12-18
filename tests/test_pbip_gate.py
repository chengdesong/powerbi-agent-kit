"""Offline unit tests for pbi_kit.pbip_gate and CLI `gate` command."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from pbi_kit.cli import main as cli_main
from pbi_kit.pbip_gate import run_gate

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PBIP = REPO_ROOT / "examples" / "sample-sales-pbip"
SAMPLE_RULES = REPO_ROOT / "examples" / "custom-rules.example.json"


class TestPbipGate(unittest.TestCase):
    def _copy_sample(self, tmp_dir: str) -> Path:
        dest = Path(tmp_dir) / "sample-sales-pbip"
        shutil.copytree(SAMPLE_PBIP, dest)
        return dest

    def test_sample_sales_pbip_passes_cleanly(self):
        summary, code = run_gate(SAMPLE_PBIP)
        self.assertEqual(code, 0)
        self.assertEqual(summary["status"], "PASS")
        self.assertEqual(summary["error_count"], 0)
        self.assertEqual(summary["warning_count"], 0)
        self.assertEqual(summary["tables_checked"], 2)
        self.assertEqual(summary["visuals_checked"], 1)

    def test_missing_project_dirs_returns_code_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary, code = run_gate(Path(tmp))
        self.assertEqual(code, 2)
        self.assertEqual(summary["status"], "FAIL")

    def test_pbi_m00_missing_tables_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            shutil.rmtree(proj / "Sales.SemanticModel" / "definition" / "tables")
            summary, code = run_gate(proj)
        self.assertEqual(code, 2)
        rules = [f["rule"] for f in summary["findings"]]
        self.assertIn("PBI-M00", rules)

    def test_pbi_m01_missing_format_string_and_doc_comment(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            tmdl = proj / "Sales.SemanticModel" / "definition" / "tables" / "FactSales.tmdl"
            tmdl.write_text(
                "table FactSales\n\n\tmeasure 'Net Sales' = SUM(FactSales[Revenue])\n\n\tcolumn Revenue\n\t\tdataType: double\n",
                encoding="utf-8",
            )
            summary, code = run_gate(proj)
        self.assertEqual(code, 2)
        m01 = [f for f in summary["findings"] if f["rule"] == "PBI-M01"]
        severities = {f["severity"] for f in m01}
        self.assertEqual(severities, {"error", "warning"})

    def test_pbi_m02_bidirectional_relationship_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            rel = proj / "Sales.SemanticModel" / "definition" / "relationships.tmdl"
            rel.write_text(
                rel.read_text(encoding="utf-8") + "\tcrossFilteringBehavior: bothDirections\n",
                encoding="utf-8",
            )
            summary, code = run_gate(proj)
            self.assertEqual(code, 0)
            self.assertIn("PBI-M02", [f["rule"] for f in summary["findings"]])

            _, strict_code = run_gate(proj, fail_on_warning=True)
            self.assertEqual(strict_code, 2)

    def test_pbi_m03_raw_division_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            tmdl = proj / "Sales.SemanticModel" / "definition" / "tables" / "FactSales.tmdl"
            tmdl.write_text(
                tmdl.read_text(encoding="utf-8")
                + "\n\t/// Raw ratio\n\tmeasure 'Ratio' = [Total Cost] / [Total Revenue]\n\t\tformatString: 0.0%\n",
                encoding="utf-8",
            )
            summary, code = run_gate(proj)
        self.assertEqual(code, 0)
        self.assertIn("PBI-M03", [f["rule"] for f in summary["findings"]])

    def test_pbi_d01_and_s01_m_partition_violations(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            tmdl = proj / "Sales.SemanticModel" / "definition" / "tables" / "DimDate.tmdl"
            tmdl.write_text(
                'table DimDate\n\n\tcolumn Date\n\n\tpartition DimDate = m\n\t\tsource =\n\t\t\tlet\n\t\t\t\tPwd = "Password=secret123",\n\t\t\t\tFile = "C:\\\\Users\\\\alice\\\\data.xlsx",\n\t\t\t\tQ = "DELETE FROM dim_date"\n\t\t\tin Q\n',
                encoding="utf-8",
            )
            summary, code = run_gate(proj)
        self.assertEqual(code, 2)
        rules = {f["rule"] for f in summary["findings"]}
        self.assertIn("PBI-D01", rules)
        self.assertIn("PBI-S01", rules)

    def test_pbi_r01_unknown_table_and_missing_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            vis = (
                proj
                / "Sales.Report"
                / "definition"
                / "pages"
                / "overview"
                / "visuals"
                / "card_revenue"
                / "visual.json"
            )
            data = json.loads(vis.read_text(encoding="utf-8"))
            data["visual"]["query"]["queryState"]["Values"]["projections"][0]["field"]["Measure"]["Property"] = "NonExistent"
            data["visual"]["query"]["queryState"]["Values"]["projections"][1]["field"]["Column"]["Expression"]["SourceRef"]["Entity"] = "GhostTable"
            vis.write_text(json.dumps(data), encoding="utf-8")
            summary, code = run_gate(proj)
        self.assertEqual(code, 2)
        r01 = [f for f in summary["findings"] if f["rule"] == "PBI-R01"]
        self.assertEqual(len(r01), 2)

    def test_pbi_r02_missing_page_in_page_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            pages_json = proj / "Sales.Report" / "definition" / "pages" / "pages.json"
            pdata = json.loads(pages_json.read_text(encoding="utf-8"))
            pdata["pageOrder"].append("missing_page")
            pages_json.write_text(json.dumps(pdata), encoding="utf-8")
            summary, code = run_gate(proj)
        self.assertEqual(code, 2)
        self.assertIn("PBI-R02", [f["rule"] for f in summary["findings"]])

    def test_pbi_r03_require_custom_theme_opt_in(self):
        summary_default, code_default = run_gate(SAMPLE_PBIP, require_custom_theme=False)
        self.assertEqual(code_default, 0)
        self.assertEqual(summary_default["warning_count"], 0)

        summary_req, code_req = run_gate(SAMPLE_PBIP, require_custom_theme=True)
        self.assertEqual(code_req, 0)
        self.assertEqual(summary_req["warning_count"], 1)
        self.assertEqual(summary_req["findings"][0]["rule"], "PBI-R03")

    def test_custom_rules_file_catches_deprecated_and_pattern_violations(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            tmdl = proj / "Sales.SemanticModel" / "definition" / "tables" / "FactSales.tmdl"
            tmdl.write_text(
                'table FactSales\n\n\t/// Total\n\tmeasure \'Total Revenue\' = SUM(FactSales[Revenue])\n\t\tformatString: #,0.0\n\n\tcolumn Revenue\n\n\tpartition FactSales = m\n\t\tsource = "SELECT * FROM fact_sales JOIN dim_customer ON 1=1 JOIN stg_legacy_budget_temp ON 1=1"\n',
                encoding="utf-8",
            )
            summary, code = run_gate(proj, rules_file=SAMPLE_RULES)
        self.assertEqual(code, 2)
        rules = {f["rule"] for f in summary["findings"]}
        self.assertEqual(rules, {"PBI-C01", "PBI-C02", "PBI-C03"})

    def test_cli_gate_exit_code_and_pbip_file_arg(self):
        code = cli_main(["gate", str(SAMPLE_PBIP / "Sales.pbip")])
        self.assertEqual(code, 0)

    def test_pbi_m04_numeric_key_missing_summarize_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            tmdl = proj / "Sales.SemanticModel" / "definition" / "tables" / "DimDate.tmdl"
            tmdl.write_text(
                "table DimDate\n\n\tcolumn Date\n\t\tdataType: dateTime\n\n\tcolumn Year\n\t\tdataType: int64\n\n\tcolumn CustomerKey\n\t\tdataType: int64\n\t\tsummarizeBy: none\n",
                encoding="utf-8",
            )
            summary, code = run_gate(proj)
        self.assertEqual(code, 0)
        m04 = [f for f in summary["findings"] if f["rule"] == "PBI-M04"]
        self.assertEqual(len(m04), 1)
        self.assertIn("Year", m04[0]["message"])

    def test_pbi_m05_filter_all_antipattern(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            tmdl = proj / "Sales.SemanticModel" / "definition" / "tables" / "FactSales.tmdl"
            tmdl.write_text(
                tmdl.read_text(encoding="utf-8").split("\tpartition ")[0]
                + "\n\t/// Slow calc\n\tmeasure 'All Sales' = CALCULATE([Total Revenue], FILTER(ALL(FactSales), FactSales[Revenue] > 0))\n\t\tformatString: #,0.0\n",
                encoding="utf-8",
            )
            summary, code = run_gate(proj)
        self.assertEqual(code, 0)
        self.assertIn("PBI-M05", [f["rule"] for f in summary["findings"]])

    def test_pbi_r04_r05_max_visuals_and_slicers_per_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            vis_root = proj / "Sales.Report" / "definition" / "pages" / "overview" / "visuals"
            for i in range(4):
                vdir = vis_root / f"slicer_{i}"
                vdir.mkdir(parents=True, exist_ok=True)
                (vdir / "visual.json").write_text(
                    json.dumps({"name": f"slicer_{i}", "visual": {"visualType": "slicer"}}),
                    encoding="utf-8",
                )
            summary, code = run_gate(proj, max_visuals_per_page=4, max_slicers_per_page=3)
        self.assertEqual(code, 0)
        rules = {f["rule"] for f in summary["findings"]}
        self.assertIn("PBI-R04", rules)
        self.assertIn("PBI-R05", rules)

    def test_pbi_r06_demo_page_and_invisible_chars(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            pjson = proj / "Sales.Report" / "definition" / "pages" / "overview" / "page.json"
            pdata = json.loads(pjson.read_text(encoding="utf-8"))
            pdata["displayName"] = "\u200eDemo Backup Page"
            pjson.write_text(json.dumps(pdata, ensure_ascii=False), encoding="utf-8")
            summary, code = run_gate(proj)
        self.assertEqual(code, 0)
        r06 = [f for f in summary["findings"] if f["rule"] == "PBI-R06"]
        self.assertEqual(len(r06), 2)

    def test_saas_clean_theme_is_valid_json(self):
        theme_path = REPO_ROOT / "examples" / "saas-clean-theme.json"
        data = json.loads(theme_path.read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "SaaS_Clean_Theme")
        self.assertEqual(data["background"], "#F8FAFC")

    def test_pbi_d02_dax_reserved_var_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            tmdl = proj / "Sales.SemanticModel" / "definition" / "tables" / "FactSales.tmdl"
            tmdl.write_text(
                tmdl.read_text(encoding="utf-8").split("\tpartition ")[0]
                + "\n\t/// Bad VAR\n\tmeasure 'Bad Var' =\n\t\tVAR TABLE = 10\n\t\tRETURN TABLE\n\t\tformatString: #,0\n",
                encoding="utf-8",
            )
            summary, code = run_gate(proj)
        self.assertEqual(code, 2)
        self.assertIn("PBI-D02", [f["rule"] for f in summary["findings"]])

    def test_pbi_f01_functions_tmdl_requires_compat_1702(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            func = proj / "Sales.SemanticModel" / "definition" / "functions.tmdl"
            func.write_text("function SafeRatio = (a, b) => DIVIDE(a, b)\n", encoding="utf-8")
            summary, code = run_gate(proj)
        self.assertEqual(code, 2)
        f01 = [f for f in summary["findings"] if f["rule"] == "PBI-F01"]
        self.assertEqual({f["severity"] for f in f01}, {"error", "warning"})

    def test_pbi_h01_h02_h03_html_content_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            tmdl = proj / "Sales.SemanticModel" / "definition" / "tables" / "FactSales.tmdl"
            tmdl.write_text(
                tmdl.read_text(encoding="utf-8").split("\tpartition ")[0]
                + "\n\t/// Bad HTML\n\tmeasure 'HTML_Card' = \"<script>alert(1)</script><img src='https://evil.example/a.png'>\"\n\t\tformatString: @\n",
                encoding="utf-8",
            )
            vis = proj / "Sales.Report" / "definition" / "pages" / "overview" / "visuals" / "html_vis" / "visual.json"
            vis.parent.mkdir(parents=True, exist_ok=True)
            vis.write_text(
                json.dumps({
                    "name": "html_vis",
                    "visual": {
                        "visualType": "htmlContentCustom",
                        "query": {
                            "queryState": {
                                "values": {
                                    "projections": [
                                        {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "FactSales"}}, "Property": "HTML_Card"}}}
                                    ]
                                }
                            }
                        },
                    },
                }),
                encoding="utf-8",
            )
            summary, code = run_gate(proj)
        self.assertEqual(code, 2)
        rules = {f["rule"] for f in summary["findings"]}
        self.assertIn("PBI-H01", rules)
        self.assertIn("PBI-H02", rules)
        self.assertIn("PBI-H03", rules)

    def test_pbi_p01_p02_encoding_and_structure_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = self._copy_sample(tmp)
            (proj / ".DS_Store").write_bytes(b"junk")
            pbir = proj / "Sales.Report" / "definition.pbir"
            pbir.write_bytes(b"\xef\xbb\xbf" + pbir.read_bytes())
            (proj / "Sales.SemanticModel" / "definition" / "database.tmdl").unlink()
            summary, code = run_gate(proj)
        self.assertEqual(code, 2)
        rules = {f["rule"] for f in summary["findings"]}
        self.assertIn("PBI-P01", rules)
        self.assertIn("PBI-P02", rules)


if __name__ == "__main__":
    unittest.main()
