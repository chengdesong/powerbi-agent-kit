"""Offline unit tests for pbi_kit.pbip_map and CLI `map` command."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pbi_kit.cli import main as cli_main
from pbi_kit.pbip_map import map_pbip

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PBIP = REPO_ROOT / "examples" / "sample-sales-pbip"


class TestPbipMap(unittest.TestCase):
    def test_map_pbip_indexes_tables_measures_and_pages(self):
        idx = map_pbip(SAMPLE_PBIP)
        self.assertEqual(idx["table_count"], 2)
        self.assertEqual(idx["relationship_count"], 1)
        self.assertEqual(idx["measure_count"], 3)
        self.assertEqual(idx["page_count"], 1)
        self.assertEqual([t["table"] for t in idx["tables"]], ["DimDate", "FactSales"])
        rev = next(m for m in idx["measures"] if m["measure"] == "Total Revenue")
        self.assertEqual(rev["line"], 4)
        self.assertEqual(idx["pages"][0]["display_name"], "Sales Overview")
        self.assertEqual(idx["pages"][0]["visual_count"], 1)

    def test_map_pbip_filter_and_summary(self):
        filtered = map_pbip(SAMPLE_PBIP, filter_text="Revenue")
        self.assertEqual([m["measure"] for m in filtered["measures"]], ["Total Revenue"])
        self.assertEqual(filtered["tables"], [])

        summary = map_pbip(SAMPLE_PBIP, summary_only=True)
        self.assertEqual(summary["measures"], [])
        self.assertTrue(summary["summary_only"])

    def test_map_pbip_missing_path_raises(self):
        with self.assertRaises(FileNotFoundError):
            map_pbip(Path("/no/such/pbip/dir"))

    def test_cli_map_outputs_json_and_returns_0(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["map", str(SAMPLE_PBIP / "Sales.pbip"), "--filter", "Gross"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual([m["measure"] for m in data["measures"]], ["Gross Margin %"])


if __name__ == "__main__":
    unittest.main()
