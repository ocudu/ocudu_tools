# OCUDU — overview slot

Assumes the input is resolved and `conventions.md` § Efficiency rules (ocudu) apply.

## inventory

Resolve reported the run dir and the artifacts present. Note sibling `*.pcap`
(defer to the `pcap` type) and sibling OCUDU components (`ocudu-cu-cp-*/`,
`ocudu-du-*/`): the overview covers this component only.

## run summary script

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_log_summary.py <run-dir>
```

One pass: build, configuration (from the config file, else the log echo), run
lifecycle (AMF connection, NG setup, clean shutdown), cells and UEs, procedure
counts, scheduler metrics (from `metrics.json`, else the METRICS lines) and
anomalies. Reading it:

- Procedure counts carry a note when the layers they key on log below info;
  trust the note, a zero there means "not logged".
- Handover counts cover intra-CU (target routine), conditional intra-CU and NGAP
  (`HandoverNotify`); Xn and inter-CU CHO are not counted.
- `Initial Context Setup OK: K/N` is the most useful multi-UE health signal;
  carry it even when K == N. N counts RRC setups in the log; completions of UEs
  set up before the log start are reported apart.
- Traffic figures are **per-UE peaks, not per-cell**, and the script computes
  **no BLER**: don't invent either.

Given a directory of several Retina `test_*[...]` runs, e.g. a CI job's, the
script prints one summary per run, headed by its test name; for the per-UE
scheduler totals of their traces, `schedtrace_ue_metrics.py <dir> --summary`
does the same, with an empty block for a run without a trace.

Across several CI jobs or run directories, one row per run (job, test, UE model,
result, RRC reestablishments, and per RNTI the UL/DL ok/nok of the first
`--periods N` metrics.json periods), fetching job URLs or IDs into the cache dir:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_run_table.py <job-url|job-id|dir>... \
  [--project <group/project>] [--periods N] [--cache-dir <cache-dir>]
```

If the script fails, collect the same with `ocudu_log_search.py` (`query.md`).
UE-lifecycle latency (creation, reconfiguration, removal timings):
`latency-profiling.md`.

## stdout quick-scan

Read `stdout.log` within the size rule of `conventions.md`, to capture:

- gNB version banner (`OCUDU gNB (commit ...)`).
- Per-cell freq config lines.
- `N2: Connection to AMF on ...` success/failure.
- `==== gNB started ===` (start marker) presence.
- Final `Stopping...` / `Logfile stored in ...` / `RLC PCAP stored in ...` lines
  (absence ⇒ abnormal exit).

## summary block

```
## OCUDU gNB Run Overview

**Path:** <run-dir>  **Test:** <parent test dir>  **Build:** <sha> on <branch>

### Configuration
- gNB ID <id> · cells: pci=<N> band=n<X> BW=<Y> MHz <T>T<R>R dl_arfcn=<A> · duplex
- AMF <ip>:<port> (NG setup: success | failure cause=<X>)
- Log levels: rrc, ngap, f1ap, pdcp, mac, phy · PCAPs enabled

### Timeline
- <time> gNB started · <time> ue=0 c-rnti=0x4601 created · ... · <time> stopped (clean)

### Procedures
- UE attaches N, Initial Context Setup OK K/N · RRC reconfig N · handovers N
- Reestablishments N · bearer setups/mods/releases · PRACH N · CRC failures N
- Warnings N · errors N

### Traffic
- Peak DL/UL per UE, max latency · late DL/UL HARQs · failed PDCCH/UCI · Msg3 ok/nok

### Anomalies
- <one bullet per anomaly, or "None">
```
