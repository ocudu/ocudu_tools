#!/usr/bin/env python3

# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

"""
Group the failures of a fetched pipeline that are likely one problem, so each group is decided once.

Usage:
    fetch_pipeline.py --quiet <url> | group_failures.py
    group_failures.py <output_dir>

Reads fetch_pipeline.py's JSON from stdin, or <output_dir>/fetch.json. A group is the failures with the same first error
line in their test output (paths, addresses and numbers replaced), in any job; else the same job and test suite. An E2E
(pytest) test is a group of its own: there a test is a scenario, and the same failed criterion in another scenario may
be another problem. A job failure with no failing test (build, setup) is grouped by the error line that ended its log,
in any job; without one, it is a group of its own. An infrastructure failure is grouped by its reason and marked
`infra`: a job that GitLab says failed for a reason other than its script (the runner, the scheduler, a timeout), or a
test or job whose output or own logs have a known cluster or lab error (INFRA_PATTERNS: a pod not created, not enough
resources, a radio or UE device missing).

Writes <output_dir>/groups.json, every group with all its failure IDs, and prints a summary: per group, its jobs, a
few tests, one example failure to read, and `seen`: the issues earlier triages matched the same signature, or the
same job and test, to. `seen` reads the triage threads of the `bug::ci` issues, with $GITLAB_TOKEN.
"""

import json
import os
import re
import sys
from pathlib import Path

from gitlab_api import Client, GitLabError, triage_history

_SANITIZER = r"runtime error:|ERROR: \w*Sanitizer|SUMMARY: \w*Sanitizer"
_CRASH = r"Assertion .* failed|assertion failed|terminate called|Segmentation fault|Aborted|SIG(SEGV|ABRT|BUS|FPE)"
# Error lines, most telling first: the first pattern found in a test's output names its group.
_ERROR_PATTERNS = [re.compile(p) for p in (
    _SANITIZER,
    r"^E {2,}\S",                                                    # pytest's error lines, not its source lines
    _CRASH,
    r"\bFailure\b|didn't pass|Traceback|Exception|\berror:|\bERROR\b|timed out|Timeout",
)]
# GitLab's failure_reason of a job that failed by its own script; any other reason is the infrastructure's.
_SCRIPT_REASONS = {None, "script_failure"}
# Errors of the cluster, not of the code under test, found in a test's output or a job's log: (pattern, reason).
INFRA_PATTERNS = [(re.compile(p), reason) for p, reason in (
    (r"Pod was rejected|Node didn't have enough resource", "k8s: not enough resources"),
    (r"timed out waiting for pod to start|waiting for pods to be ready", "k8s: pod did not start"),
    (r"ImagePullBackOff|ErrImagePull", "k8s: image pull failed"),
    (r"Error creating the pod", "k8s: pod not created"),
    (r"Uploading artifacts for successful job[\s\S]*FATAL: .*artifacts", "runner: artifact upload failed"),
    (r"Could not find Android device", "lab: Android UE not found"),
    (r"LookupError: KeyError: No devices found for", "lab: SDR not found"),
)]
# Error lines of a job's log, most telling first; the last one found of a pattern names its group. A line matching
# _NEXT_LINE is followed by the one that says what failed.
_NEXT_LINE = r"^CMake Error|^The following tests FAILED:"
_JOB_ERROR_PATTERNS = [re.compile(p) for p in (
    _SANITIZER,
    _NEXT_LINE,
    r"\berror:|undefined reference to|^\S*ld(\.\w+)?: ",
    _CRASH,
    r"\bFailure\b|Traceback|Exception|\bERROR\b|\bError\b|timed out|Timeout|\bnot found\b",
)]
# Lines of the job's own script, echoed by the runner or the shell, not output.
_SCRIPT_LINE = re.compile(r"^\s*(\$ |\++ )|\becho [\"']")
_TRACE_TAIL = 300   # lines of a job's log searched for infra errors
_PYTEST_RE = re.compile(r"^E {2,}\S", re.M)
_MAX_SIGNATURE = 160
_SAMPLE_TESTS = 5
_LIST_FAILURES = 10
_MAX_SEEN = 3


def _normalize(line: str) -> str:
    """An error line without paths, addresses and numbers, so that the same error matches."""
    line = re.sub(r"\S*/", "", line)
    line = re.sub(r"0x[0-9a-fA-F]+", "ADDR", line)
    line = re.sub(r"\d+(\.\d+)?(e[+-]?\d+)?", "N", line)
    return re.sub(r"\s+", " ", line).strip()[:_MAX_SIGNATURE]


def error_signature(text: str) -> str | None:
    """The test's first error line, normalized."""
    lines = text.splitlines()
    for pattern in _ERROR_PATTERNS:
        for line in lines:
            if pattern.search(line):
                return _normalize(line)
    return None


def job_error_signature(tail: str) -> str | None:
    """The error that ended a job, from the cleaned end of its log: the last line of the most telling pattern,
    normalized. The runner's and shell's echo of the job's script is skipped."""
    lines = [line for line in tail.splitlines() if line.strip() and not _SCRIPT_LINE.search(line)]
    for pattern in _JOB_ERROR_PATTERNS:
        for n in reversed(range(len(lines))):
            if pattern.search(lines[n]):
                follow = lines[n + 1:n + 2] if re.search(_NEXT_LINE, lines[n]) else []
                return _normalize(" ".join([lines[n], *follow]))
    return None


def _read(path: str | None, tail: int = 0) -> str:
    if not path:
        return ""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    return "\n".join(text.splitlines()[-tail:]) if tail else text


def infra_reason(failure: dict, text: str) -> str | None:
    """Why the infrastructure, not the code, failed it: GitLab's failure_reason of a job that failed for anything but
    its script, else a known cluster or lab error in `text`."""
    reason = failure["job"].get("failure_reason")
    if failure["test"] is None and reason not in _SCRIPT_REASONS:
        return reason
    return next((why for pattern, why in INFRA_PATTERNS if pattern.search(text)), None)


def _group_key(failure: dict) -> tuple[tuple, str | None]:
    """(grouping key, error signature)."""
    if failure["test"] is None:
        text = _read(failure.get("trace"), _TRACE_TAIL)
    else:
        text = _read(failure["output"])
    e2e = failure["test"] is not None and _PYTEST_RE.search(text)
    # An E2E test's own logs (`tests/<file>/<test>/...`) may name a lab device that is missing.
    logs = [a for a in failure["artifacts"] if f"/{failure['test']}/" in a] if e2e else []
    infra = infra_reason(failure, text) or next(filter(None, (infra_reason(failure, _read(a)) for a in logs)), None)
    if infra:
        return ("infra", infra), None
    if failure["test"] is None:
        signature = job_error_signature(_read(failure.get("trace_tail")))
        return (("error", signature) if signature else ("job", failure["job"]["id"])), signature
    signature = error_signature(text)
    if e2e:
        # E2E: a test is a scenario; the same failed criterion in another scenario may be another problem.
        return ("test", failure["job"]["id"], failure["test"]), signature
    if signature:
        return ("error", signature), signature
    return ("suite", failure["job"]["id"], re.split(r"[/.]", failure["test"])[0]), None


def group_failures(failures: list[dict]) -> list[dict]:
    """Failures that are likely one problem: the same error line in their test output, in any job; else the same job
    and test suite. An E2E (pytest) test is a group of its own; a job failure is grouped by the error line that ended
    its log. Infrastructure failures are grouped by their reason."""
    groups: dict = {}
    signatures: dict = {}
    for f in failures:
        key, signatures[f["id"]] = _group_key(f)
        groups.setdefault(key, []).append(f)
    out = []
    for n, (key, members) in enumerate(groups.items(), 1):
        gid = f"G{n}"
        jobs = list({f["job"]["id"]: f["job"] for f in members}.values())
        tests = list(dict.fromkeys(f["test"] for f in members if f["test"]))
        out.append({
            "id": gid,
            "signature": signatures[members[0]["id"]],
            "infra": key[1] if key[0] == "infra" else None,
            "count": len(members),
            "jobs": [{k: j.get(k) for k in ("name", "allow_failure", "via")} for j in jobs],
            "tests": tests[:_SAMPLE_TESTS],
            "more_tests": max(0, len(tests) - _SAMPLE_TESTS),
            "failures": [f["id"] for f in members],
            "example": members[0]["id"],
        })
    return out


def seen(signature: str | None, runs: set[tuple], history: list[dict]) -> list[dict]:
    """The issues earlier triages matched a failure of this group to: by its signature, else by job and test."""
    out = []
    for issue in history:
        same = [o for o in issue["triage"] if signature and o.get("signature") == signature]
        match = "signature" if same else "test"
        same = same or [o for o in issue["triage"] if (o.get("job"), o.get("test")) in runs]
        if same:
            out.append({"issue": issue["ref"], "state": issue["state"], "match": match,
                        "runs": len({o.get("pipeline") for o in same}), "last": max(o.get("date") or "" for o in same)})
    out.sort(key=lambda s: s["last"], reverse=True)
    out.sort(key=lambda s: (s["match"] != "signature", s["state"] != "opened"))
    return out[:_MAX_SEEN]


def summary(fetched: dict, grouped: list[dict], history: list[dict]) -> dict:
    """What the model reads: the groups, each with one example failure to open and the issues it was matched to."""
    by_id = {f["id"]: f for f in fetched["failures"]}
    groups = []
    for g in grouped:
        ex = by_id[g["example"]]
        runs = {(by_id[fid]["job"]["name"], by_id[fid]["test"]) for fid in g["failures"]}
        groups.append({
            **{k: g[k] for k in ("id", "signature", "infra", "count", "jobs", "tests", "more_tests")},
            "seen": [] if g["infra"] else seen(g["signature"], runs, history),
            **({"failures": g["failures"]} if g["count"] <= _LIST_FAILURES else {}),
            "example": {k: ex[k] for k in ("id", "output", "trace", "trace_tail", "recent_failures")} |
                       {"artifacts": ex["artifacts"][:_SAMPLE_TESTS]},
        })
    return {"pipeline": fetched["pipeline"], "output_dir": fetched["output_dir"], "groups": groups}


def main():
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1].startswith("-")):
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    if len(sys.argv) == 2:
        fetched = json.loads((Path(sys.argv[1]) / "fetch.json").read_text(encoding="utf-8"))
    else:
        fetched = json.load(sys.stdin)
    grouped = group_failures(fetched["failures"])
    (Path(fetched["output_dir"]) / "groups.json").write_text(json.dumps({"groups": grouped}, indent=2),
                                                             encoding="utf-8")
    pipeline = fetched["pipeline"]
    try:
        client = Client(re.match(r"https?://[^/]+", pipeline["web_url"]).group(), os.environ.get("GITLAB_TOKEN", ""))
        history = triage_history(client, pipeline["project"].split("/")[0])
    except GitLabError as exc:
        print(f"warning: no triage history, `seen` is empty: {exc}", file=sys.stderr)
        history = []
    print(json.dumps(summary(fetched, grouped, history), indent=2))


if __name__ == "__main__":
    main()
