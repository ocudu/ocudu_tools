# OCUDU log format

Structure and traps. Quoted `gnb.log` strings are version-dependent hints (`SKILL.md`
§ Efficiency rules); count and search with the scripts (`../overview.md`,
`../query.md`).

## gnb.log

### Line layout

```
YYYY-MM-DDTHH:MM:SS.uuuuuu [LAYER   ] [L] message
```

- **Timestamp**: microseconds, no timezone: host local time (UTC in Retina
  containers). Correlating with other sources: `../../correlate/cross-correlation.md` § Clocks.
- **Layer tag**: space-padded to 8 chars (longer tags overflow), so grep `\[RRC +\]`,
  not `[RRC]`.
- **Level**: `D`, `I`, `W`, `E`; no critical level.
- **Message**: free text with `key=value` fields (§ Identifiers) and, on slot-level
  layers, a slot indicator `[ SFN.slot]`.
- **Continuation lines** have no timestamp: multi-line RRC/ASN.1 bodies, the
  CONFIG echo, debug-level event lists. A line-oriented grep sees them detached
  from their header; `ocudu_log_search.py --pattern` matches the whole block.
- Some messages change form with the level of their layer. PRACH detection in
  `SCHED`: at info one header line lists `prach(...)` entries (several per line);
  at debug the header ends with `:` and each event is a `- PRACH: ...`
  continuation line. Count events with `grep -o`, not lines.

### Head of file

The build line (`Built in <mode> mode using commit <sha> on branch <branch>`)
identifies the source revision (`../source-code.md` § Match the build). Then, at
`config_level: debug`, the CONFIG echo: the **effective** config after defaults
and merges, every key, body lines untimestamped, several hundred lines. It is not
`ocudu_gnb.yml` (only the supplied keys). Skip it unless asked about an effective
value; `ocudu_log_search.py` skips it by default (`--include-config-echo`), and
`--config-echo` prints its body alone.

### End of file

- **Clean exit**: the file sink's last line is a bare `(END)`. Older builds
  without it end with the workers-stopped line of the shutdown.
- `Stopping...` (forced to info) marks the start of shutdown only: a crash or
  hang after it still leaves no `(END)`.
- The shutdown stages between them (PCAP close, workers) print only when their
  logger is at info, so a missing stage line proves nothing at warning.
- A crash during the run often ends with an `[APP] [E]` emergency flush line, or
  a truncated last line.

### Layer tags

A tag appears only when its layer logs at the configured level
(`config-format.md` § Common overrides). List the tags of one log:

```bash
LC_ALL=C grep -aoE '^\S+ \[[^]]+\]' gnb.log | sed -E 's/.*\[ *//; s/ *\]$//' | sort | uniq -c
```

Traps:

- **No `F1AP` tag.** F1AP and E1AP PDUs are logged per endpoint: `CU-CP-F1`,
  `DU-F1`, `CU-CP-E1`, `CU-UP-E1`. `E1AP` tags only ASN.1 conversion messages;
  `F1AP-ASN1-PCK` / `E1AP-ASN1-PCK` only packer errors.
- **No `sched_level`.** `SCHED` lines are gated by `mac_level`.
- The top-level tag is `GNB` in the monolithic binary, `CU` / `DU` in the split
  ones.
- `CU-CP` owns UE creation and the CU routines (Initial Context Setup, UE
  Removal, handover); `CU-UP` logs its own `UE created` for the bearer context,
  so counting `UE created` without the `CU-CP` tag overcounts.
- `DU-MNG` owns the DU UE procedures (`UE Create`, `UE Configuration`,
  `UE Delete`); `MAC` the MAC ones (`MAC UE Creation`, ...), as `proc="..."`.
- `SEC` key dumps are blank when `hex_max_size: 0`.
- `zmq:rx:N:N` / `zmq:tx:N:N` (ZMQ radio) log `Waiting for data` when idle,
  normal after the UE stops.
- Optional subsystems tag only when enabled: E2 (`E2*`), XnAP (`XNAP`,
  `CU-CP-XN`), `NRPPA`, `OFH`, `RU`/`RF`, `HWACC`/`EAL`, `NTN`, `ROHC`.

### Identifiers

The same UE carries a different id per component and interface (joining them:
`../../correlate/ue-identity-map.md`):

| Field | Meaning | Where |
|---|---|---|
| `ue=N` | UE index local to the logging component: the CU-CP index on RRC/CU-CP/NGAP/PDCP/GTPU lines, a DU index on DU lines. Reused fast | most layers |
| `c-rnti=0xNNNN`, `rnti=0xNNNN` | C-RNTI, hex; DU-assigned | MAC, SCHED, RRC, PHY |
| `tc-rnti`, `ra-rnti`, `msgb-rnti` | RA-phase RNTIs | SCHED PRACH / RAR / MsgB |
| `du_ue=N` / `cu_ue=N` | gNB-DU / gNB-CU UE F1AP IDs; `du_ue` is not the DU `ue=` index | F1 lines |
| `ran_ue=N` / `amf_ue=N` | RAN / AMF UE NGAP IDs; `amf_ue` only after the first AMF message | NGAP |
| `cu_cp_ue=N` / `cu_up_ue=N` | E1AP UE ids | E1 lines |
| `pci=N`, `du_cell_index=N` | cell | SCHED, MAC, DU-MNG |
| `psi=N`, `teid=0x...`, `qfi` | PDU session, GTP-U tunnel, QoS flow | CU-UP, GTPU |
| `crc=OK/KO`, `sinr=` | PUSCH decode result, SNR estimate | PHY |

Scheduler lines of the RA phase carry `ue=8192` (invalid DU UE index, e.g. on
the Msg3 grant) before the UE has one: scope those by RNTI.

### Non-obvious markers

- `reconfigurationWithSync` (handover command) is in RRC message bodies, which
  log only at `rrc_level: debug`.
- 2-step RA: SCHED logs a MsgB under `msgb-rnti`; `tbs=12` is a successRAR-only
  MsgB (`S=0`), spec-legal (`../../common/procedures/random-access.md`
  § 2-step RA type); the RRC response follows as a separate PDSCH under the new
  C-RNTI.
- RLF has two triggers in the DU, logged distinctly (MAC / DU-MNG): consecutive
  UL HARQ KOs (`max_consecutive_kos`, PUSCH) and consecutive undecoded PUCCH CSI
  reports. Name which one fired.
- The DU-F1 `RRC container not ACKed within a time window` at UE release is
  common and benign in simulated runs: the UE does not ACK the final RRC Release
  (`../troubleshooting/ue-release-issues.md`).

### METRICS lines

With `metrics.enable_log`, `[METRICS]` lines carry per-period `key=value`
metrics per layer (scheduler cell, scheduler UE, MAC, RLC, executors, ...).
Query them with `ocudu_metrics.py` (`../query.md`), which normalizes units.
Field names drift across builds: list the fields of the run's build before
relying on one (`ocudu_metrics.py <log> --layer <l>` without `--fields`). Known
renames: `nof_prach_preambles` → `total_prach_preambles`; one `failed_pdcch` →
`failed_dl_pdcch` / `failed_ul_pdcch` (with `failed_common_*_pdcch` as their
common-SS part). The scheduler cell line ends with an `events=[...]` list
(`ue_create`, `ue_reconf`, `ue_rem`) with slot and RNTI.

## stdout.log

Short file (30–300 lines for clean runs; thousands for long multi-UE traffic
runs where the metrics table is reprinted every period). Layout:

```
--== OCUDU gNB (commit <sha>) ==--

Lower PHY in executor sequential baseband mode.
Available radio types: uhd and zmq.
Cell pci=1, bw=50 MHz, 1T1R, dl_arfcn=368500 (n3), dl_freq=1842.5 MHz, dl_ssb_arfcn=364090, ul_freq=1747.5 MHz

N2: Connection to AMF on 172.20.0.10:38412 completed
Remote control server listening on 0.0.0.0:8001
==== gNB started ===
Type <h> to view help

          |

## metrics.json

One JSON array of per-period records (`[ {...}, {...} ]`): parse it whole with
`json.load`, never line by line, never `cat` it (hundreds of KB). Records
alternate by kind, e.g. MAC latency (`du.du_high.mac`) and scheduler cells
(`cells[].cell_metrics`, `cells[].event_list[]`, `cells[].ue_list[]`). The set
of records and fields varies by build and `metrics.layers.*` config: list the
keys before relying on one. `ocudu_log_summary.py` rolls up the common ones;
`ocudu_metrics.py` queries the per-cell and per-UE scheduler rows (`../query.md`
Metrics questions). Keys are sorted, and `rnti` is decimal.
