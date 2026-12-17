#!/usr/bin/env python3

# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

"""Tests of the classification of single files and of --help by scripts/resolve.py.

Usage:
    python3 test_top_resolve.py
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
SCRIPTS = TEST_DIR.parent / "skills" / "analyze-ran-log" / "scripts"
SCHEDTRACE = TEST_DIR.parent / "tools" / "parsers" / "tests" / "schedtrace" / "data" / "schedtrace_cell0.bin"
GNB_LOG = "2026-09-29T21:31:50.000000 [GNB     ] [I] Built in RelWithDebInfo mode\n"
UE_LOG = "# lteue version 2026-06-10, Copyright (C) 2012-2026 Amarisoft\n"


def _load_resolve():
    # Under its own name, as other resolve.py scripts load as module resolve.
    spec = importlib.util.spec_from_file_location("top_resolve", SCRIPTS / "resolve.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / "resolve.py"), *args], capture_output=True, text=True)


class ClassifyFileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.resolve = _load_resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_ocudu_sidecars(self):
        (self.root / "gnb.log").write_text(GNB_LOG)
        for name in ("ocudu_gnb.yml", "metrics.json", "stdout.log"):
            (self.root / name).write_text("x")
            self.assertEqual(self.resolve.classify(self.root / name)[0], "ocudu", name)

    def test_amari_ue_sidecars(self):
        (self.root / "ue.log").write_text(UE_LOG)
        for name in ("amarisoft_ue.cfg", "stdout.log"):
            (self.root / name).write_text("x")
            self.assertEqual(self.resolve.classify(self.root / name)[0], "amari-ue", name)

    def test_lone_sidecar_is_unknown(self):
        (self.root / "metrics.json").write_text("x")
        self.assertIsNone(self.resolve.classify(self.root / "metrics.json")[0])

    def test_lone_schedtrace(self):
        self.assertEqual(self.resolve.classify(SCHEDTRACE)[0], "ocudu")
        res = _run(str(SCHEDTRACE))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("verdict: OK", res.stdout)

    def test_help(self):
        res = _run("--help")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("Usage:", res.stdout)
        self.assertNotIn("kind:", res.stdout)


if __name__ == "__main__":
    unittest.main()
