# OCUDU — query slot

## restate and scope

Pick the file (`gnb.log`, `stdout.log`, YAML, `metrics.json`, schedtrace), the
script flag that answers it, and the scope (UE or cell). List candidates when
scope is ambiguous: the summary script lists UEs and cells; else
`ocudu_log_search.py --pattern 'UE created' --layer CU-CP` (UEs) and
`grep -oE 'pci=[0-9]+' gnb.log | sort -u` (cells).

## execute

Search script first:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_log_search.py <gnb.log> [--layer <exact tag>] \
  [--ue <N>] [--rnti <RNTI>] [--pci <N>] [--after <T>] [--before <T>] \
  [--pattern <regex>] [--level <regex over D|I|W|E>] [--count] [--max-lines 200]
```

- `--pattern` is a case-insensitive regex over the whole block (header plus
  continuation lines). Alternation: `--pattern "A|B"`, the pipe unescaped.
- `--layer` is an **exact** tag, not a substring: pass one the log has
  (`reference/log-format.md` § Layer tags; no `F1AP` tag).
- `--rnti` and `--where rnti=` of every script take `4601` (hex, as logs print
  it), `0x4601` or `17921` (decimal, as F1AP pcaps hold it). Exception:
  `correlate_run.py --ue` reads a bare `4601` as decimal.
- `--after`/`--before` take a time of day (`13:35:40.5`), a date, or both joined
  by `T` or a space, compared at the given precision. Schedtrace scripts compare
  in UTC; `gnb.log` prints host local time (UTC in Retina containers), so on
  other hosts shift by the UTC offset.
- Output is capped by `--max-lines` with a `... N more` note on stdout: for
  complete lists use `--count` or a raw `grep` spilled to `ocudu-query-<sha>.txt`.

Common questions, by layer and procedure (patterns are hints, `SKILL.md`
§ Efficiency rules):

| Question | Where |
|---|---|
| Handovers | summary script; else `--layer CU-CP --pattern 'Handover Target Routine'` (intra-CU), `--layer NGAP --pattern HandoverNotify` (target) |
| Attach time / completion | `--layer RRC --pattern rrcSetupComplete`; `--layer CU-CP --pattern 'Initial Context Setup'` |
| PRACH events | summary script; `--layer SCHED --pattern prach` (form depends on level, `reference/log-format.md` § Line layout) |
| Release, reestablishment | `--layer RRC --pattern 'rrcRelease\b'`, `--pattern rrcReestablishment` |
| Bearer setups | `--pattern BearerContextSetupResponse --count` |
| UE's first RRC message on F1 | `--layer CU-CP-F1 --pattern InitialULRRCMessageTransfer` |

Alternations, kept out of the table since a pipe there splits the cell:
`--layer NGAP --pattern "NGSetupResponse|NGSetupFailure"` (AMF connection),
`--level "E|W"` (errors and warnings).

**YAML/config questions**: read both the YAML (what was supplied; repeated keys,
last wins: `reference/config-format.md` § Multi-document gotcha) and the CONFIG
echo in `gnb.log` (the effective value). Report both when they differ.

**Metrics questions** ("max throughput", "MCS of UE X", "late HARQs"): query
the `[METRICS]` lines; values normalized (times `us`, bitrates `bps`), large logs
parsed in parallel:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_metrics.py <gnb.log>                     # layers and fields
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_metrics.py <gnb.log> --layer sched_ue \
  [--fields dl_brate,ul_brate,dl_mcs] [--by ue|rnti|pci] [--where rnti=0x4601] \
  [--after <T>] [--before <T>] [--rows] [-j <workers>]
```

Without `--rows`: count/min/mean/max per field; with it, the rows with their log
line numbers. The layer listing ends with METRICS lines of no known layer; grep
those. With no `[METRICS]` lines, parse `metrics.json` in python
(`reference/log-format.md` § metrics.json).

**Scheduler collisions** — for "does the scheduler allocate overlapping resources",
search the scheduler event traces (`schedtrace_cell<N>.bin`, written when the
`trace.schedtrace` option is on) for pairs of allocations of a slot that overlap:
PDSCH/PDSCH, PUSCH/PUSCH, PUSCH/PUCCH, PDCCH/PDSCH and PDCCH/PDCCH (shared CCEs):

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_collisions.py <trace or run dir> \
  [--kinds PUSCH-PUCCH,PDCCH-PDCCH] [--rnti 0x4601] [--summary] [-j <workers>]
```

PDSCHs of DCI format 1_0 in a common search space (SIB, RAR, paging, fallback) are
placed from their CORESET, the others from the BWP. PDCCHs take the CRBs of their
CCEs in their CORESET.

**Scheduler per-UE metrics** — for "what did the scheduler do for UE X" at slot
resolution, e.g. throughput, MCS, PRBs, retransmissions, HARQ-ACK outcomes, CQI or
SRs between two times, read the scheduler event traces: a summary per UE, then one
row per period per UE, or the grants and reports themselves:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_ue_metrics.py <trace or run dir> \
  [--rnti 0x4601] [--ue 0] [--after 13:35:40] [--before 13:35:41] [--period 0.01] \
  [--summary] [--grants dl|ul|harq|crc|csi] [-j <workers>]
```

Fields follow the METRICS `Scheduler UE` lines where they mean the same: `dl_brate`
is of the ACKed TBS and `ul_brate` of the CRC OK one, `dl_mcs` the mean of the codewords and `cqi` of the reports, both
rounded half up as METRICS rounds them. Periods are bins
on whole multiples of `--period` since the epoch (UTC), while a METRICS period ends at
the time of its line, so a 1 s period overlaps two METRICS periods: compare trends,
not single values. `ul_sched_brate` is of the scheduled new transmissions, and a DTX
report or CRC counts as not ok. Traces have no buffer status.

**Scheduler HARQ transactions** — for "what happened to this PDSCH/PUSCH" or "which
transport blocks were never ACKed", group the scheduler event traces per HARQ
process of a UE: a transport block's new transmission and retransmissions, their
PDCCHs, the UCI of their HARQ-ACK (PUCCH, or a PUSCH of the UE in that slot,
inferred), the HARQ-ACK reports and the UL CRCs, until an ACK, a CRC OK or the next new
transmission:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_harq.py <trace or run dir> \
  --rnti 0x4601 --harq-id 3 [--slot 263.3] [--after 13:51:52] [--before ...] [--dir dl|ul]
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_harq.py <trace or run dir> --failed [--rnti 0x4601]
```

`--slot` matches a PDSCH or PUSCH at that SFN.slot of any SFN cycle; narrow with
`--after`. Traces have no event of HARQ timeouts: a transaction without ACK or CRC OK
ends at the next new transmission on its process, and `--failed` lists those with
NACK/KO/DTX reports or none.

## answer shape

Answer first with time and `gnb.log:<line>`, then the evidence lines (time,
layer, message, line number), then the commands used.
