"""Offline unit tests for pbi_kit.desktop (`dax` & `capture`, Windows-native & SSH)."""

from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from pbi_kit import desktop
from pbi_kit.cli import main as cli_main

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PBIP = REPO_ROOT / "examples" / "sample-sales-pbip"


class TestDesktopRunner(unittest.TestCase):
    def test_bundled_ps1_scripts_exist_and_have_clean_defaults(self):
        self.assertTrue(desktop.EVAL_DAX_PS1.is_file())
        self.assertTrue(desktop.CAPTURE_PBIP_PS1.is_file())
        cap_txt = desktop.CAPTURE_PBIP_PS1.read_text(encoding="utf-8")
        self.assertIn("[int]$PageCount = 0", cap_txt)
        self.assertIn("C:\\pbi-agent-work", cap_txt)

    def test_resolve_pbip_file_from_file_or_dir(self):
        from_dir = desktop.resolve_pbip_file(SAMPLE_PBIP)
        from_file = desktop.resolve_pbip_file(SAMPLE_PBIP / "Sales.pbip")
        self.assertEqual(from_dir, from_file)
        self.assertEqual(from_dir.name, "Sales.pbip")

        with self.assertRaises(FileNotFoundError):
            desktop.resolve_pbip_file(REPO_ROOT / "docs")

    def test_eval_dax_windows_native_invokes_powershell_with_base64(self):
        query = 'EVALUATE ROW("Revenue", [Total Revenue])'
        fake_stdout = json.dumps({"port": "12345", "row_count": 1, "rows": [{"[Revenue]": 100}]})
        fake_res = subprocess.CompletedProcess(args=["powershell"], returncode=0, stdout=fake_stdout, stderr="")
        with mock.patch.object(desktop.subprocess, "run", return_value=fake_res) as m_run:
            res = desktop.eval_dax(query, expected_table="FactSales", platform="win32")
        self.assertEqual(res["port"], "12345")
        cmd = m_run.call_args[0][0]
        self.assertIn("-DaxBase64", cmd)
        b64_val = cmd[cmd.index("-DaxBase64") + 1]
        self.assertEqual(base64.b64decode(b64_val).decode("utf-8"), query)
        self.assertIn("-ExpectedTable", cmd)
        self.assertEqual(cmd[cmd.index("-ExpectedTable") + 1], "FactSales")

    def test_eval_dax_ssh_remote_syncs_and_runs_over_ssh(self):
        fake_stdout = json.dumps({"port": "54321", "row_count": 1, "rows": []})
        ok_res = subprocess.CompletedProcess(args=["ssh"], returncode=0, stdout=fake_stdout, stderr="")
        with mock.patch.object(desktop.subprocess, "run", return_value=ok_res) as m_run:
            res = desktop.eval_dax("EVALUATE FactSales", ssh_host="win-box", platform="darwin")
        self.assertEqual(res["port"], "54321")
        self.assertEqual(m_run.call_count, 3)
        self.assertEqual(m_run.call_args_list[0][0][0][0], "ssh")
        self.assertEqual(m_run.call_args_list[1][0][0][0], "scp")
        self.assertEqual(m_run.call_args_list[2][0][0][0], "ssh")

    def test_non_windows_without_ssh_host_returns_guidance_error(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WIN_PBI_HOST", None)
            with self.assertRaises(RuntimeError) as ctx:
                desktop.eval_dax("EVALUATE FactSales", platform="darwin")
            self.assertIn("WIN_PBI_HOST", str(ctx.exception))

            with mock.patch.object(desktop.sys, "platform", "darwin"):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    code = cli_main(["capture", str(SAMPLE_PBIP)])
                self.assertEqual(code, 2)
                self.assertFalse(json.loads(buf.getvalue())["ok"])

    def test_capture_pbip_windows_native_copies_single_and_multi_page_pngs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_single = Path(tmp) / "out_single.png"

            def fake_run_single(cmd, **kwargs):
                wd = Path(cmd[cmd.index("-WorkDir") + 1])
                (wd / "verify_latest.png").write_bytes(b"PNG1")
                return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

            with mock.patch.object(desktop.subprocess, "run", side_effect=fake_run_single):
                res1 = desktop.capture_pbip(SAMPLE_PBIP, out_single, pages=1, platform="win32")
            self.assertTrue(res1["ok"])
            self.assertEqual(res1["mode"], "windows-native")
            self.assertEqual(out_single.read_bytes(), b"PNG1")

            out_dir = Path(tmp) / "multi_pages"

            def fake_run_multi(cmd, **kwargs):
                wd = Path(cmd[cmd.index("-WorkDir") + 1])
                (wd / "verify_page_1.png").write_bytes(b"P1")
                (wd / "verify_page_2.png").write_bytes(b"P2")
                return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

            with mock.patch.object(desktop.subprocess, "run", side_effect=fake_run_multi):
                res2 = desktop.capture_pbip(SAMPLE_PBIP, out_dir, pages=2, platform="win32")
            self.assertEqual(len(res2["outputs"]), 2)
            self.assertEqual((out_dir / "verify_page_1.png").read_bytes(), b"P1")
            self.assertEqual((out_dir / "verify_page_2.png").read_bytes(), b"P2")


if __name__ == "__main__":
    unittest.main()
