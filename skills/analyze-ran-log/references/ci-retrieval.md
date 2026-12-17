# GitLab CI job → local run directory

When the user gives a GitLab CI job URL instead of a local path, fetch the job
log and artifacts into the session cache, then continue as a local run. A job
URL `https://gitlab.com/<group>/<project>/-/jobs/<job_id>` gives the project
path (URL-encode the `/` as `%2F` for the API) and the job id.

`glab` keeps its own credentials, so it works for private projects without a
token on the command line; `curl` works only for public ones.

## Fetch the job log

```bash
# <cache-dir>: SKILL.md § Efficiency rules.
C=<cache-dir>; mkdir -p "$C"
glab api "projects/<group>%2F<project>/jobs/<job_id>/trace" > "$C/ci-job.log"
# Public project alternative:
# curl -fsSL "https://gitlab.com/<group>/<project>/-/jobs/<job_id>/raw" -o "$C/ci-job.log"
```

## Find the test runs

```bash
C=<cache-dir>
sed 's/\x1b\[[0-9;]*m//g' "$C/ci-job.log" > "$C/ci-job-clean.log"
grep -A200 'short test summary info' "$C/ci-job-clean.log" | grep -E '(FAILED|PASSED|SKIPPED|ERROR) tests/'
# Retina's per-component error/warning summaries are fast, high-value signals:
grep -E 'has [0-9]+ errors|has [0-9]+ warnings' "$C/ci-job-clean.log" | head -20
```

A job may hold several test runs. When the user's request names one, or only one
failed, analyse that one. Otherwise list them (status, test name, failure
reason) and ask which to analyse.

## Download the artifacts

One archive per job (not per test), so it can be fetched while the user picks:

```bash
C=<cache-dir>
glab api "projects/<group>%2F<project>/jobs/<job_id>/artifacts" > "$C/ci-artifacts.zip"
python3 -m zipfile -e "$C/ci-artifacts.zip" "$C/ci-run/"
find "$C/ci-run" -maxdepth 4 -name testbed.json
```

Use `python3 -m zipfile`, not `unzip`: `unzip` treats `[...]` in paths as globs
and silently skips entries like `test_gnb[functional.singleue...]`. The same
trap hits a script: `glob.glob(f"{run_dir}/*/metrics.json")` reads the brackets
of the run path as a character class and matches nothing. Wrap the path in
`glob.escape()`, or pattern only below it (`Path(run_dir).glob(...)`).

Several jobs at once: `scripts/ocudu/ocudu_run_table.py` takes job URLs or IDs
and extracts each to `<cache-dir>/ci-<job_id>/run/`, reused on the next call.

## Continue as a local run

Point `scripts/resolve.py` at the selected test's directory under
`$C/ci-run/...`. The layout matches a local Retina run.
