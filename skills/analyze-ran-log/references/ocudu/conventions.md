# ocudu conventions

Facts particular to `ocudu` artifacts (OCUDU `gnb`/`du`/`cu`/`cu_cp`/
`cu_up` binaries).

A single run directory typically contains:

| File | Description |
|---|---|
| `gnb.log` | Per-layer protocol trace (CONFIG echo + RRC/NGAP/F1AP/E1AP/MAC/PHY/SCHED/PDCP/GTPU/...) |
| `stdout.log` | Console: banner, cell config, AMF connection, metrics table, shutdown lines |
| `ocudu_gnb.yml` | YAML config the binary was started with |
| `metrics.json` | Per-period JSON metrics (a single JSON array of records) |
| `ps_info_gnb.txt` | Process CPU/memory snapshot (rarely needed) |
| `*.pcap` | Optional protocol captures — analyze with the `pcap` type (`references/pcap/`) |

## Subtree layout

Beyond `SKILL.md`'s layout: `troubleshooting/` also holds cross-cutting
diagnostics with no `reference/` pair (abnormal exit, PHY / radio link, HARQ
KOs/BLER, throughput degradation, fallback scheduling); `reference/uci.md` is the
UCI outcome vocabulary; the top level adds `latency-profiling.md` (UE-lifecycle
latency) and `source-code.md` (escalate to the OCUDU source when these docs don't
explain a behaviour).

## Resolve & scope

The dispatcher runs `scripts/ocudu/resolve.py`, which accepts an app log
(`gnb.log`, `du.log`, `cu.log`, `cu_cp.log`, `cu_up.log`), a run directory, an
`ocudu-*` component dir, or a Retina `test_gnb[...]` dir, and resolves to the
latest run directory holding an app log. It prints the resolved run dir, the
artifacts present (the log, `stdout*.log` or `<app>.stdout`, `metrics.json`,
`ocudu_*.yml` or `<app>-config.yml`), and a `verdict:` line; it exits non-zero
(`BAIL`) if no app log is found or it is empty. **Bail if the verdict is not
OK.**

**Scope** — when a `test_gnb[...]` dir holds more than one OCUDU app component
(e.g. `ocudu-gnb-1-1` + `ocudu-gnb-1-2`, or a CU/DU split), `resolve.py` reports
them and notes which one it resolved to; scope explicitly to the component you
mean before going further.

## Efficiency rules (ocudu)

- Size: `gnb.log` runs 75k–500k+ lines — never read it into context.
- Skip the CONFIG echo at the top of `gnb.log` (the `[CONFIG  ] [D]` block, several
  hundred lines) unless the user explicitly asks about an effective-config value —
  see `reference/log-format.md` § Header (the CONFIG echo).
- `stdout.log` is short (typically 30–300 lines; longer for multi-UE runs that
  print the metrics table many times) — safe to read in full when single-UE.
  For multi-UE traffic runs, `head -n 50` plus `tail -n 30` is enough.
- `ocudu_gnb.yml` is short (100–200 lines) — safe to read in full. Repeated keys:
  `reference/config-format.md` § Multi-document gotcha.
- `metrics.json` is a standard JSON array of per-period records — parse it with
  `python3 -c 'import json; json.load(open("metrics.json"))'`, never `cat` it
  into context. The summary script rolls it up already.
- Scope by `ue=N` (CU side) or `c-rnti=0xNNNN` (DU side) — the identifier differs
  by component, so pick the one the log you're searching actually carries.
