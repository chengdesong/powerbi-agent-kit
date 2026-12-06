"""Offline unit tests for pbi_kit.pbix_inspect and CLI `inspect` command."""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from pbi_kit.cli import main as cli_main
from pbi_kit.pbix_inspect import classify_pq_source, inspect_pbix


def _build_synthetic_pbix(path: Path, include_datamodel: bool = True) -> None:
    layout = {
        "filters": json.dumps([
            {"expression": {"Column": {"Expression": {"SourceRef": {"Entity": "DimDate"}}, "Property": "Year"}}}
        ]),
        "sections": [
            {
                "ordinal": 0,
                "name": "ReportSection1",
                "displayName": "Overview",
                "width": 1280,
                "height": 720,
                "visualContainers": [
                    {
                        "config": json.dumps({
                            "name": "v1",
                            "singleVisual": {
                                "visualType": "card",
                                "vcObjects": {
                                    "title": [{"properties": {"text": {"expr": {"Literal": {"Value": "'Total Revenue'"}}}}}]
                                },
                                "projections": {
                                    "Values": [{"queryRef": "FactSales.Total Revenue"}]
                                },
                            },
                        })
                    }
                ],
            }
        ],
    }
    diagram = {"diagrams": [{"nodes": [{"nodeIndex": "FactSales"}, {"nodeIndex": "DimDate"}]}]}

    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("Connections", "{}")
        zf.writestr("Metadata", "{}")
        zf.writestr("DiagramLayout", json.dumps(diagram))
        zf.writestr("Report/Layout", json.dumps(layout).encode("utf-16-le"))
        if include_datamodel:
            zf.writestr("DataModel", b"dummy")


class TestPbixInspect(unittest.TestCase):
    def test_classify_pq_source_variants(self):
        sql = classify_pq_source('let Source = Sql.Database("srv", "db", [Query="SELECT * FROM fact_orders JOIN dim_item ON 1=1"]) in Source')
        self.assertEqual(sql["source_kind"], "SQL_SERVER")
        self.assertEqual(sql["dw_tables"], ["dim_item", "fact_orders"])

        manual = classify_pq_source('let Source = SharePoint.Files("https://contoso.sharepoint.com/sites/bi") in Source')
        self.assertEqual(manual["source_kind"], "MANUAL_SHAREPOINT_OR_FILE")
        self.assertEqual(manual["urls"], ["https://contoso.sharepoint.com/sites/bi"])

        hybrid = classify_pq_source(
            'let A = Sql.Database("srv", "db"), B = Excel.Workbook(File.Contents("C:\\\\Data\\\\budget.xlsx")) in B'
        )
        self.assertEqual(hybrid["source_kind"], "HYBRID_SQL_AND_MANUAL")
        self.assertEqual(hybrid["file_paths"], ["C:\\\\Data\\\\budget.xlsx"])

        inline = classify_pq_source('let Source = Table.FromRows({{1, "a"}}) in Source')
        self.assertEqual(inline["source_kind"], "INLINE_OR_CALCULATED")

        other = classify_pq_source('let x = "2026-01" in x')
        self.assertEqual(other["source_kind"], "OTHER_OR_PARAM")

    def test_classify_pq_source_custom_table_pattern(self):
        res = classify_pq_source("SELECT * FROM custom_tbl_sales", table_pattern=r"\bcustom_tbl_[a-z0-9_]+\b")
        self.assertEqual(res["dw_tables"], ["custom_tbl_sales"])

    def test_inspect_pbix_layout_only_extracts_report_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            pbix = Path(tmp) / "sample.pbix"
            out_dir = Path(tmp) / "out"
            _build_synthetic_pbix(pbix, include_datamodel=True)

            result = inspect_pbix(pbix, out_dir, layout_only=True)
            self.assertTrue(result["audit"]["layout_only"])
            self.assertFalse(result["audit"]["is_live_connection"])
            self.assertEqual(result["audit"]["pages"], 1)

            md = (out_dir / "report_structure.md").read_text(encoding="utf-8")
            self.assertIn("Overview", md)
            self.assertIn("FactSales.Total Revenue", md)
            self.assertIn("DimDate.Year", md)
            self.assertTrue((out_dir / "data_source_audit.json").exists())

    def test_inspect_pbix_live_connection_skips_datamodel(self):
        with tempfile.TemporaryDirectory() as tmp:
            pbix = Path(tmp) / "thin.pbix"
            out_dir = Path(tmp) / "out"
            _build_synthetic_pbix(pbix, include_datamodel=False)

            code = cli_main(["inspect", "--pbix", str(pbix), "--out-dir", str(out_dir)])
            self.assertEqual(code, 0)
            audit = json.loads((out_dir / "data_source_audit.json").read_text(encoding="utf-8"))
            self.assertTrue(audit["is_live_connection"])
            self.assertTrue((out_dir / "model_summary.md").exists())


if __name__ == "__main__":
    unittest.main()
