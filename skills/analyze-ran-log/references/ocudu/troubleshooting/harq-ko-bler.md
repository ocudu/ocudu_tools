# Troubleshooting: DL / UL HARQ KOs (BLER)

Outcome vocabulary (ACK / NACK / DTX, detection status): `../reference/uci.md`.

A KO is a transport block the gNB did not count as delivered. Keep DL and UL apart:

- **DL KO** (`dl_nof_nok`): no positive HARQ-ACK. Lumps a real **NACK** with a
  **DTX** scored as NACK (the UE may have ACKed and the gNB missed the UCI), so it
  is not necessarily lost data. The `*_invalid_harqs` counters tell them apart.
- **UL KO** (`ul_nof_nok`): PUSCH `crc=KO`, observed directly, no DTX ambiguity.

Same counters in `metrics.json` `ue_list[]` and the METRICS scheduler UE lines.
BLER = `nok / (ok + nok)`. Work the ratio and where it sits, not the count.

## Channel regime first

Sets the expected baseline. Ideal channel (ZMQ / RF simulator, no channel model:
`ru_sdr.device_driver: zmq`, PHY `sinr` high and flat): BLER ~0 across the
lifecycle, so any KO cluster points at scheduler or teardown mechanics, not the
radio. Real or noisy channel: a roughly constant baseline everywhere; only KOs
above it are a signal.

## Localize: attach / steady state / release

Bucket per-UE KO periods against `ue_create` / `ue_rem` events:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_metrics.py gnb.log --layer sched_ue \
  --fields dl_nof_ok,dl_nof_nok,ul_nof_ok,ul_nof_nok,f0f1_invalid_harqs --by ue
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_metrics.py gnb.log --layer sched_ue \
  --fields dl_nof_nok,ul_nof_nok,f0f1_invalid_harqs,max_sr_to_pusch_delay --rows --where rnti=0x4601
```

With schedtrace, the blocks never ACKed or CRC OK, and slot-level outcomes
(`../query.md` § execute, schedtrace part):

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_harq.py <trace or run dir> --failed [--rnti 0x4601]
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_ue_metrics.py <trace or run dir> --rnti 0x4601 --period 0.01
```

Around the first KO, the UE timeline: each grant with its DCI type, search space,
VRBs, MCS, NDI and CRC or HARQ-ACK outcome, then the DCI format changes, then
whether SR, PUCCH and CSI stayed alive (`../query.md` § execute, schedtrace UE timeline):

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_harq.py <trace or run dir> --timeline --rnti 0x4601 \
  --after <T> --before <T> --kinds pusch
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_harq.py <trace or run dir> --timeline --rnti 0x4601 \
  --kinds pdcch --transitions
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_harq.py <trace or run dir> --timeline --rnti 0x4601 \
  --after <T> --before <T> --kinds sr,pucch,csi,harq-ack,crc
```

| Where KOs cluster | Candidate cause | Signal |
|---|---|---|
| Attach (after `ue_create` / Msg4) | Msg4 / contention, CSI not yet valid, RA collisions | `msg3_nok`, PRACH, `ue-attach-failure.md` |
| Steady state | Real link (noisy channel only) or overload; in an ideal channel a scheduler / HARQ bug | regime; `throughput-degradation.md` |
| Release (before `ue_rem`) | Teardown feedback race under UL load | § Release-phase KOs |
| UL, with PUCCH still healthy | UE not transmitting on its grants | § UE not transmitting |

## Misattributions

- **OLLA is not the explanation in an ideal channel.** It targets a small BLER
  (`olla_dl_target_bler` / `olla_ul_target_bler`, default 0.01) but with stable
  CQI induces essentially no KOs. Invoke it only in a noisy channel with BLER near
  the target.
- **Failed UCI allocations do not create DL KOs.** When the scheduler cannot place
  the HARQ-ACK resource it skips the PDCCH/PDSCH too: fewer grants, lower
  throughput (`throughput-degradation.md`), never an unacknowledged PDSCH.

## Release-phase KOs

Common in load and churn tests: KOs ~0 through attach and steady state, spiking
when removals begin. The RRC Release (SRB1) and in-flight DL HARQs need UL
feedback (RLC STATUS, HARQ-ACK); under UL backlog the UE gets no PUSCH grant in
time, so the release goes un-ACKed and the DL HARQs retransmit through all RVs
until removal, each a KO. It is **load-dependent, not intrinsic**: the same
release is ACKed once fewer UEs are pending. The bottleneck is the **UL
scheduler** (correlates with failed UCI allocations and large
`max_sr_to_pusch_delay`), not the link, and not "the UE stops UL on release".

- Per-UE symptom: PUCCH `metric≈0`, deeply negative `sinr`, DTX HARQ codes, DL
  `rv` cycling 0→2→3→1 until removal; `f0f1_invalid_harqs` climbs with
  `dl_nof_nok` in the final period.
- RLC confirmation (`rlc.pcap`, cross-artifact: hand to the `correlate` type): the
  release is an SRB1 RLC-AM PDU with the poll bit. Clean = one transmission and a
  UL STATUS whose `ACK_SN` passes it tens of ms later; failed = poll
  retransmissions and no STATUS before max-retx or removal. The release itself
  rides an F1AP UE context release command (`f1ap.pcap`).
- Decisive check: per released UE, RLC-ACKed or not vs release order. Failures
  cluster in the earliest releases (peak backlog) and vanish as it drains.

## UE not transmitting

**Signature:** PUSCH `crc=KO` with the CRC's `rsrp_dbfs` at the noise floor,
tens of dB below the UE's CRC OKs, and `snr` below about -15 dB, while
`metrics.json` `pucch_snr_db` stays above about 10 dB and SRs keep arriving. The
UE is alive on PUCCH but did not transmit on the grant: a UE TX or DCI
reception question, not gNB decoding or link quality. Compare against the CRC
OKs of the same UE; `--kinds pusch` rows carry their CRC's `snr` and `rsrp_dbfs`
next to the grant:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_harq.py <trace or run dir> --timeline --rnti 0x4601 \
  --after <t0> --before <t1> --kinds pusch
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_ue_metrics.py <trace or run dir> --rnti 0x4601 --period 0.01
# SRs, PUCCH and CSI still arriving while PUSCH fails.
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/schedtrace_harq.py <trace or run dir> --timeline --rnti 0x4601 \
  --after <t0> --before <t1> --kinds sr,pucch,csi,crc
```

**Cascade that follows:** the UE keeps sending SRs while ignoring the grants.
When SR_COUNTER reaches `sr-TransMax` (after about `sr_trans_max` × SR period),
TS 38.321 §5.4.4 has the MAC "notify RRC to release PUCCH for all Serving
Cells", release SRS, clear configured grants and "initiate a Random Access
procedure (see clause 5.1) on the SpCell and cancel all pending SRs". So
`pucch_snr_db` collapses and `nof_pucch_f2f3f4_invalid_csis` rises, and every
later SR becomes a RA: RARs with fresh TC-RNTIs every few tens of ms, of which
only the C-RNTI contention-resolution grant gets a PUSCH (`--timeline --kinds
rar,pusch`; Msg3 CRCs are not traced). If those grants are
ignored too, RA fails and the UE declares RLF and reestablishes; its RLF report,
when retrieved, says `rlf-Cause` `randomAccessProblem` with `contentionDetected`
(TS 38.331).

**Rule out the gNB side:**

- Identical grant: the most decisive check. Find a grant with the same DCI
  format, search space, VRBs, MCS and k2 that got a CRC OK shortly before the
  first KO: `schedtrace_harq.py --timeline --rnti <R> --kinds pusch` around the
  KO onset lists each grant with its DCI, ss, VRBs, MCS, NDI, k2 and CRC.
- NDI continuity per HARQ process across the KO window (same rows).
- TA: `timeAlignmentTimer` in the RRC Setup CellGroupConfig, and the TA
  commands in the schedtrace (format 2.2 or later): `ta_cmds` per UE and period
  of `schedtrace_ue_metrics.py`, each one in `--timeline --kinds ta`.
- Closed-loop PUSCH power control: `enable_cl_loop_pw_control` in the CONFIG
  echo; when false, every TPC is 0 dB.

**What gNB artifacts cannot settle:** whether the UE missed the DCI or decoded
it and dropped the PUSCH. Only UE modem logs answer that; say so in the
diagnosis instead of asking for more gNB logs.
