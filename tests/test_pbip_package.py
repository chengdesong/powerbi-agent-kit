"""Offline unit tests for pbi_kit.pbip_package and CLI `package` command."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from pbi_kit.cli import main as cli_main
from pbi_kit.pbip_package import package_delivery_zip, verify_delivery_zip

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PBIP = REPO_ROOT / "examples" / "sample-sales-pbip"


class TestPbipPackage(unittest.TestCase):
    def test_package_and_roundtrip_verify_excludes_transient_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            proj = tmp_path / "sample-sales-pbip"
            shutil.copytree(SAMPLE_PBIP, proj)
            pbi_dir = proj / "Sales.SemanticModel" / ".pbi"
            pbi_dir.mkdir(parents=True, exist_ok=True)
            (pbi_dir / "localSettings.json").write_text("{}", encoding="utf-8")
            (pbi_dir / "cache.abf").write_bytes(b"binary-cache")

            out_zip = tmp_path / "dist" / "sample.zip"
            code, report = package_delivery_zip(proj, out_zip)
            self.assertEqual(code, 0)
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["hash_diff_count"], 0)
            self.assertTrue(out_zip.is_file())
            self.assertTrue(all("localSettings.json" not in k and "cache.abf" not in k for k in report["manifest"]))

    def test_verify_zip_detects_tampered_entry_and_junk(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            proj = tmp_path / "sample-sales-pbip"
            shutil.copytree(SAMPLE_PBIP, proj)
            out_zip = tmp_path / "sample.zip"
            code, _ = package_delivery_zip(proj, out_zip)
            self.assertEqual(code, 0)

            tampered = tmp_path / "tampered.zip"
            with zipfile.ZipFile(out_zip, "r") as zin, zipfile.ZipFile(tampered, "w") as zout:
                for item in zin.infolist():
                    data = zin.read(item.filename)
                    if item.filename.endswith("Sales.pbip"):
                        data = b'{"version":"1.0","artifacts":[{"report":{"path":"Sales.Report"}}],"extra":1}'
                    zout.writestr(item, data)
                zout.writestr("sample-sales-pbip/.DS_Store", b"junk")

            v_code, v_report = verify_delivery_zip(tampered, source_dir=proj)
            self.assertEqual(v_code, 2)
            rules = {f["rule"] for f in v_report["findings"]}
            self.assertIn("PBI-Z01", rules)
            self.assertIn("PBI-Z02", rules)

    def test_cli_package_and_verify_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_zip = tmp_path / "cli_out.zip"
            report_json = tmp_path / "report.json"
            c1 = cli_main(["package", str(SAMPLE_PBIP), "--out", str(out_zip), "--report-out", str(report_json)])
            self.assertEqual(c1, 0)
            self.assertTrue(report_json.is_file())
            parsed = json.loads(report_json.read_text(encoding="utf-8"))
            self.assertEqual(parsed["status"], "PASS")

            c2 = cli_main(["package", str(out_zip), "--verify-zip", "--source-dir", str(SAMPLE_PBIP)])
            self.assertEqual(c2, 0)


if __name__ == "__main__":
    unittest.main()
