#!/usr/bin/env python3

# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

"""Tests of ocudu_run_table.py on a synthetic CI job tree, whose test directory names hold brackets, and of its job
fetch through a stand-in glab.

Usage:
    python3 test_ocudu_run_table.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
SCRIPT = TEST_DIR.parents[1] / "skills" / "analyze-ran-log" / "scripts" / "ocudu" / "ocudu_run_table.py"
FAIL_TEST = "test_gnb[singleue.bw_90_udp]"
PASS_TEST = "test_gnb[singleue.bw_50_udp]"
JUNIT = f"""<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests"><testsuite name="bw">
<properties><property name="url" value="https://gitlab.example/g/p/-/jobs/4242" /></properties>
<testcase classname="tests.iperf" name="{FAIL_TEST}"><failure message="Failed: Reestablishment requests&#10;more" />
</testcase><testcase classname="tests.iperf" name="{PASS_TEST}" /></testsuite></testsuites>
"""


def ue(rnti: int, ul_ok: int, ul_nok: int, dl_ok: int = 1, dl_nok: int = 0) -> dict:
    return {"rnti": rnti, "pci": 1, "ul_nof_ok": ul_ok, "ul_nof_nok": ul_nok, "dl_nof_ok": dl_ok, "dl_nof_nok": dl_nok}


def record(second: int, ues: list[dict], reest: int | None = None) -> dict:
    rec = {"timestamp": f"2026-12-11T22:01:{second:02d}.000",
           "cells": [{"cell_metrics": {"pci": 1}, "ue_list": ues}]}
    if reest is not None:
        rec["cu-cp"] = {"rrcs": {"du": [{"rrc_connection_reestablishment":
                                         {"attempted_rrc_connection_reestablishments": reest}}]}}
    return rec


def make_job(root: Path) -> Path:
    log = root / "e2e" / "log"
    tests = log / "tests" / "iperf.py"
    log.mkdir(parents=True)
    (log / "out.xml").write_text(JUNIT)
    runs = {
        FAIL_TEST: [record(1, [ue(0x4601, 12, 21)], 0), record(2, [ue(0x4601, 0, 119)], 0),
                    record(3, [ue(0x4601, 4, 104), ue(0x460E, 31, 0)], 1), record(4, [ue(0x460E, 316, 4)], 1)],
        PASS_TEST: [record(1, [ue(0x4601, 16, 0)], 0), record(2, [ue(0x4601, 125, 42)], 0)],
    }
    for name, records in runs.items():
        gnb = tests / name / "ocudu-gnb-1" / "2026-12-11_22-01-00"
        gnb.mkdir(parents=True)
        (gnb / "metrics.json").write_text(json.dumps(records))
        android = tests / name / "android-ue-1"
        android.mkdir()
        (android / "agent-log-2026-12-11_22-01-00.log").write_text(
            "2026-12-11 22:01:28,748 - INFO - Parameter testbed.model set to phone-x\n")
    return root


class OcuduRunTableTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def table(self, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env)

    def row(self, out: str, test: str) -> str:
        return next(line for line in out.splitlines() if line.split()[1:2] == [test])

    def test_rows_of_bracketed_test_dirs(self):
        job = make_job(self.root / "job")
        res = self.table(str(job), "--periods", "2")
        self.assertEqual(res.returncode, 0, res.stderr)
        fail = self.row(res.stdout, FAIL_TEST)
        # The job ID comes from the JUnit XML, not the directory name.
        self.assertEqual(fail.split()[:5], ["4242", FAIL_TEST, "phone-x", "fail", "1"])
        self.assertIn("0x4601 UL 12/21 0/119 | DL 1/0 1/0 ; 0x460e UL 31/0 316/4 | DL 1/0 1/0", fail)
        self.assertEqual(self.row(res.stdout, PASS_TEST).split()[2:6], ["phone-x", "pass", "0", "0x4601"])
        self.assertIn(f"4242 {FAIL_TEST}: Failed: Reestablishment requests\n", res.stdout)

    def test_one_test_dir(self):
        job = make_job(self.root / "job")
        res = self.table(str(job / "e2e" / "log" / "tests" / "iperf.py" / PASS_TEST))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(res.stdout.splitlines()), 2)
        self.assertIn("pass", self.row(res.stdout, PASS_TEST))

    def test_fetches_job_once(self):
        archive = self.root / "artifacts.zip"
        job = make_job(self.root / "src")
        with zipfile.ZipFile(archive, "w") as z:
            for p in job.rglob("*"):
                z.write(p, p.relative_to(job))
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        calls = self.root / "calls"
        glab = bin_dir / "glab"
        glab.write_text(f'#!/bin/sh\necho "$@" >> "{calls}"\ncat "{archive}"\n')
        glab.chmod(0o755)
        env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
        cache = self.root / "cache"
        for _ in range(2):
            res = self.table("https://gitlab.example/g/sub/p/-/jobs/77", "--cache-dir", str(cache), env=env)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(self.row(res.stdout, FAIL_TEST).split()[0], "77")
        self.assertEqual(calls.read_text(), "api --hostname gitlab.example projects/g%2Fsub%2Fp/jobs/77/artifacts\n")
        self.assertIn("(hit)", res.stderr)

    def test_job_id_needs_project(self):
        res = self.table("77", "--cache-dir", str(self.root))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("--project", res.stderr)


if __name__ == "__main__":
    unittest.main()
