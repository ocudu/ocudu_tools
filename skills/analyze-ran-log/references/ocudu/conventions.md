# ocudu conventions

Facts particular to `ocudu` artifacts (OCUDU `gnb`/`du`/`cu`/`cu_cp`/`cu_up`
binaries). A run dir typically holds the app log (`gnb.log`, `du.log`, `cu*.log`),
`stdout.log` (or `<app>.stdout`), the YAML config (`ocudu_gnb.yml` or
`<app>-config.yml`), `metrics.json`, optional `*.pcap` (`pcap` type) and
`schedtrace_cell<N>.bin` (`query.md`), and `ps_info_gnb.txt` (process snapshot).

## Subtree layout

`troubleshooting/` holds symptom playbooks, each with the candidate causes and
the signal that tells them apart; `reference/` holds formats (`log-format.md`,
`config-format.md`), UCI semantics (`uci.md`) and how handovers show
(`handover.md`). Abstract procedure ladders are in `../common/procedures/`.
`latency-profiling.md` covers UE-lifecycle latency; `source-code.md` the OCUDU
source, for behaviour these docs don't explain.

## Resolve & scope

`scripts/ocudu/resolve.py` (run by the dispatcher) resolves to the latest run
dir holding an app log and bails on a missing or empty one. When a
`test_gnb[...]` dir holds several OCUDU components (two gNBs, a CU/DU split), it
names the one it picked: scope explicitly before going further. A symptom in one
component of a split with no counterpart there means the next check belongs in
the other component's log.

## Efficiency rules (ocudu)

- `gnb.log` runs 75k–500k+ lines: never read it into context.
- The CONFIG echo at the top is several hundred untimestamped lines: skip it
  unless asked about an effective value (`reference/log-format.md` § Head of file).
- `stdout.log` (banner, cell config, AMF connection, metrics table, shutdown
  lines) is short, typically 30–300 lines: safe to read whole for single-UE
  runs; for multi-UE traffic runs that reprint the metrics table, `head -n 50`
  plus `tail -n 30`.
- The YAML config is 100–200 lines, safe to read whole; repeated keys:
  `reference/config-format.md` § Multi-document gotcha.
- `metrics.json`: `json.load` it in python, never `cat` it; the summary script
  rolls it up.
- Scope by UE early. `ue=N` is per component (CU-CP index on CU lines, DU index on
  DU lines) and reused fast; the C-RNTI is the stable DU-side key
  (`reference/log-format.md` § Identifiers).
- Before trusting the absence of a line, check the level of its layer in the
  config: most procedure lines are info, many are debug.
