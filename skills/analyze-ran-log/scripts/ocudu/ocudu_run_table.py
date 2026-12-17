#!/usr/bin/env python3

# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

"""
ocudu_run_table.py — One row per Retina test run across CI jobs or local run directories.

Per test_*[...] run: its job, test, UE model (testbed.model of the android-ue-* agent logs), result (from the JUnit
XML that Retina writes above its tests, e.g. e2e/log/out.xml), the RRC reestablishments the CU-CP attempted, and per
RNTI of the scheduler UE metrics of metrics.json, in first-seen order, the UL and DL ok/nok of its first periods.
Failure messages follow the table.

Usage:
  python3 ocudu_run_table.py <job-or-dir>... [--periods N] [--project GROUP/PROJECT] [--cache-dir DIR]
  python3 ocudu_run_table.py https://gitlab.com/<group>/<project>/-/jobs/<id> <id2> <job-dir>

<job-or-dir>: a GitLab CI job URL, a job ID (with --project), a directory holding Retina test directories (e.g. an
extracted CI job), or one test directory. Jobs are fetched with `glab api` into <cache-dir>/ci-<id>/run/, reused when
present.

Options:
  --periods <N>       metrics.json periods shown per RNTI (default: 5).
  --project <P>       Project path of bare job IDs, e.g. group/project.
  --cache-dir <DIR>   Session cache directory (default: from CLAUDE_CODE_TMPDIR and CLAUDE_CODE_SESSION_ID).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR.parent / "_lib"))

from parsers.log import metrics_json  # noqa: E402
from parsers.log.run import test_dirs, test_name  # noqa: E402

DEFAULT_CACHE_ROOT = (
    Path(os.environ.get("CLAUDE_CODE_TMPDIR", "/tmp"))
    / f"claude-skills-{os.environ.get('CLAUDE_CODE_SESSION_ID', 'default')}"
)
JOB_URL_RE = re.compile(r"https?://(?P<host>[^/]+)/(?P<project>.+?)/-/jobs/(?P<id>\d+)")
JOB_ID_RE = re.compile(r"\d+")
MODEL_RE = re.compile(r"testbed\.model set to (\S+)")
JUNIT_JOB_RE = re.compile(r"/jobs/(\d+)")
MAX_MESSAGE = 160


@dataclass
class Run:
    job: str
    test: str
    model: str = "-"
    result: str = "-"
    message: str = ""
    reest: int | None = None
    # (ul_ok, ul_nok, dl_ok, dl_nok) per metrics period, by RNTI in first-seen order.
    periods: dict[str, list[tuple[int, int, int, int]]] = field(default_factory=dict)


def fetch_job(host: str | None, project: str, job_id: str, cache: Path) -> Path | None:
    """The extracted artifacts of a CI job, downloaded with glab unless already in the cache."""
    job_dir = cache / f"ci-{job_id}"
    run_dir = job_dir / "run"
    if run_dir.is_dir():
        print(f"cache: {run_dir} (hit)", file=sys.stderr)
        return run_dir
    job_dir.mkdir(parents=True, exist_ok=True)
    zip_path = job_dir / "artifacts.zip"
    if not zip_path.is_file():
        part = zip_path.with_suffix(".zip.part")
        api = f"projects/{urllib.parse.quote(project, safe='')}/jobs/{job_id}/artifacts"
        with open(part, "wb") as out:
            host_args = ["--hostname", host] if host else []
            res = subprocess.run(["glab", "api", *host_args, api], stdout=out, stderr=subprocess.PIPE)
        if res.returncode != 0:
            part.unlink(missing_ok=True)
            print(f"error: job {job_id}: glab api failed: {res.stderr.decode(errors='replace').strip()}",
                  file=sys.stderr)
            return None
        part.rename(zip_path)
    tmp = job_dir / "run.part"
    shutil.rmtree(tmp, ignore_errors=True)
    # zipfile, not unzip, which reads the brackets of test directory names as patterns.
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(tmp)
    tmp.rename(run_dir)
    print(f"cache: {run_dir} (miss)", file=sys.stderr)
    return run_dir


def junit_cases(test_dir: Path, root: Path) -> tuple[dict[str, ET.Element], str | None]:
    """The JUnit test cases by name of the nearest directory at or above test_dir's parent, up to root, with a JUnit
    XML, and the CI job ID its properties name.
    """
    d = test_dir.parent
    while True:
        cases, job = {}, None
        for xml in sorted(p for p in d.iterdir() if p.suffix == ".xml" and p.is_file()):
            try:
                top = ET.parse(xml).getroot()
            except (ET.ParseError, OSError):
                continue
            if top.tag not in ("testsuites", "testsuite"):
                continue
            for prop in top.iter("property"):
                if prop.get("name") == "url" and (m := JUNIT_JOB_RE.search(prop.get("value") or "")):
                    job = m.group(1)
            # A rerun test case appears again; the last one is its result.
            for case in top.iter("testcase"):
                cases[case.get("name")] = case
        if cases or d == root or d.parent == d:
            return cases, job
        d = d.parent


def outcome(case: ET.Element | None) -> tuple[str, str]:
    if case is None:
        return "-", ""
    for tag, result in (("failure", "fail"), ("error", "error"), ("skipped", "skip")):
        if (el := case.find(tag)) is not None:
            lines = (el.get("message") or "").splitlines()
            return result, lines[0][:MAX_MESSAGE] if lines else ""
    return "pass", ""


def ue_models(test_dir: Path) -> str:
    models = []
    for comp in sorted(test_dir.iterdir()):
        if not (comp.is_dir() and comp.name.startswith("android-ue-")):
            continue
        model = None
        for log in sorted(comp.iterdir()):
            if log.name.startswith("agent-log-") and log.name.endswith(".log"):
                for line in log.read_text(errors="replace").splitlines():
                    if m := MODEL_RE.search(line):
                        model = m.group(1)
        if model and model not in models:
            models.append(model)
    return ",".join(models) or "-"


def metrics_files(test_dir: Path) -> list[Path]:
    found = []
    for comp in sorted(test_dir.iterdir()):
        if comp.is_dir() and comp.name.startswith("ocudu-"):
            found += sorted(Path(r) / "metrics.json" for r, _, files in os.walk(comp) if "metrics.json" in files)
    return found


def summarize(test_dir: Path, job: str, case: ET.Element | None) -> Run:
    run = Run(job, test_dir.name, model=ue_models(test_dir))
    run.result, run.message = outcome(case)
    for path in metrics_files(test_dir):
        records = metrics_json.load_records(path)
        if (n := metrics_json.rrc_reestablishments(records)) is not None:
            run.reest = (run.reest or 0) + n
        for _, row in metrics_json.rows(records, ["sched_ue"]):
            if rnti := row.get("rnti"):
                run.periods.setdefault(rnti, []).append(
                    tuple(int(row.get(k) or 0) for k in ("ul_nof_ok", "ul_nof_nok", "dl_nof_ok", "dl_nof_nok")))
    return run


def runs_of(path: Path, job: str | None) -> list[Run]:
    tests = [path] if test_name(path) == path.name else test_dirs(path)
    if not tests:
        print(f"warning: no Retina test directory under {path}", file=sys.stderr)
    runs = []
    for t in tests:
        cases, junit_job = junit_cases(t, path)
        runs.append(summarize(t, job or junit_job or path.name, cases.get(t.name)))
    return runs


def rnti_cell(rnti: str, periods: list[tuple[int, int, int, int]], n: int) -> str:
    first = periods[:n]
    ul = " ".join(f"{p[0]}/{p[1]}" for p in first)
    dl = " ".join(f"{p[2]}/{p[3]}" for p in first)
    return f"{rnti} UL {ul} | DL {dl}"


def print_table(runs: list[Run], n: int) -> None:
    header = ("job", "test", "ue_model", "result", "reest", f"rntis: UL | DL ok/nok of the first {n} periods")
    rows = [(r.job, r.test, r.model, r.result, "-" if r.reest is None else str(r.reest),
             " ; ".join(rnti_cell(k, v, n) for k, v in r.periods.items()) or "-") for r in runs]
    widths = [max(len(x[i]) for x in [header, *rows]) for i in range(len(header) - 1)]
    for row in [header, *rows]:
        print("  ".join(c.ljust(w) for c, w in zip(row, widths)) + "  " + row[-1])
    failed = [r for r in runs if r.result in ("fail", "error")]
    if failed:
        print("\nfailures:")
        for r in failed:
            print(f"  {r.job} {r.test}: {r.message}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+", metavar="job-or-dir")
    ap.add_argument("--periods", type=int, default=5)
    ap.add_argument("--project")
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_ROOT)
    args = ap.parse_args()
    if args.periods < 1:
        ap.error("--periods must be positive")
    cache = args.cache_dir.expanduser()
    runs, ok = [], True
    for arg in args.inputs:
        job = None
        if m := JOB_URL_RE.match(arg):
            path = fetch_job(m["host"], m["project"], m["id"], cache)
            job = m["id"]
        elif JOB_ID_RE.fullmatch(arg) and not Path(arg).exists():
            if not args.project:
                ap.error(f"job ID {arg} needs --project, or give its URL")
            path = fetch_job(None, args.project, arg, cache)
            job = arg
        else:
            path = Path(arg)
            if not path.is_dir():
                print(f"error: {arg}: not a directory, job URL or job ID", file=sys.stderr)
                ok = False
                continue
        if path is None:
            ok = False
            continue
        runs += runs_of(path, job)
    print_table(runs, args.periods)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
