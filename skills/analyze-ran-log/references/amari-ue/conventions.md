# amari-ue conventions

Facts particular to `amari-ue` artifacts (Amarisoft UE simulator).

A single run directory typically contains:

| File | Description |
|---|---|
| `ue.log` | Detailed per-layer protocol trace (NAS/RRC/PHY/MAC/RLC/PDCP) |
| `stdout.log` | Console output: UE stats table, CBR traffic results, warnings |
| `amarisoft_ue.cfg` | JSON5 configuration: cell groups, UE list, sim events, `log_options` |
| `metrics.json` | JSON list of `stats` records, one per ~5 s: cumulative message counters, per-cell interval counts |
| `ps_info_lteue-avx2.txt` | Process CPU/memory snapshot (rarely needed) |

`metrics.json` may be empty in older runs. When `log_options` sets `all.level=warn`
(Retina runs), `ue.log` holds no PHY/NAS/RRC info records: its PRACH, NAS state and
RRC counts are 0 or undercounted, and the `metrics.json` counters (`prach`,
`nr_rrc_setup`, `5gs_nas_registration_accept`, ...) are the source of truth.

## Subtree layout

`troubleshooting/` holds per-procedure failure playbooks (registration,
data-session, handover), each paired with its expected-sequence doc in
`reference/`; `investigate.md` § symptom → playbook picks one.

## Resolve & scope

The dispatcher runs `scripts/amari-ue/resolve.py`, which accepts a UE log file
(`ue.log`, or another name such as `ue0.log`, used as given), a run directory,
an `amarisoft-ue-N/` component dir, or a Retina `test_gnb[...]` dir; a directory
resolves to the `ue.log` of the latest run directory under it. It prints the
resolved run dir, the analysis artifacts present (the UE log, `stdout.log`,
`amarisoft_ue.cfg`, `metrics.json`), the **simulated UE count**, and a `verdict:` line; it exits
non-zero (`BAIL`) if no UE log is found, it is empty, or its first lines are not
a UE log (`#` header or `HH:MM:SS.mmm[uuu] [LAYER]` records). A directory with
only `ue0.log`-style names bails; pass the file.

**UE count**: sum `ue_count` across every group in `amarisoft_ue.cfg` (one cfg
can hold many imsi/ue_count blocks — e.g. 500 IMSIs at `ue_count: 1` = 500 UEs).
Never infer it from the testbed's `amarisoft-ue-N` slot count — that's
container slots, not simulated UEs, and is commonly 1 even for hundreds of UEs.

**Scope** — when the input holds more than one UE component dir (e.g.
`amarisoft-ue-1` + `amarisoft-ue-2`, or one per test dir above several
`test_gnb[...]` dirs), `resolve.py` lists them by path and notes which one it
resolved to; scope explicitly to the UE you mean before going further.

## Efficiency rules (amari-ue)

- `ue.log` can exceed 100k lines.
- `stdout.log` and `amarisoft_ue.cfg` are about 100–200 lines in single-UE and
  small multi-UE runs, but load tests reach 400k-line stdout and 50k-line cfgs.
  `wc -l` them first; read in full only under ~300 lines, otherwise use the
  summary script and greps (`config-format.md` § Quick checks).
- Scope by the 4-char hex UE ID when `ue_count > 1`.
