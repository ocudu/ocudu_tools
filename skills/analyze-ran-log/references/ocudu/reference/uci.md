# UCI outcomes

How the gNB scores a UE's Uplink Control Information (HARQ-ACK, SR, CSI; TS 38.213
§9.2) and where each outcome shows. Every outcome is a **receiver verdict**: the
gNB decides what the UE sent even when it sent nothing. KO diagnosis:
`../troubleshooting/harq-ko-bler.md`.

## HARQ-ACK: ACK / NACK / DTX

- **DTX is inferred by the gNB, never sent by the UE**: feedback was expected
  and no valid UCI was detected (UE missed the PDCCH, or the PUCCH/PUSCH was
  undecodable). It is scored as NACK for retransmission, so a DL KO is either a
  real NACK or an undetected ACK.
- Only a **NACK** feeds outer-loop link adaptation; DTX is excluded (it says
  nothing about the PDSCH MCS). Both retransmit (RV 0→2→3→1) and, unresolved,
  end in a HARQ-ACK timeout.
- Rule of thumb: NACK-heavy → PDSCH MCS / coverage; DTX-heavy → PDCCH
  reachability or UL control coverage.

## Detection status

For CRC-protected UCI (PUSCH, PUCCH F2/3/4), enum
`uci_pusch_or_pucch_f2_3_4_detection_status`: only `crc_pass` and `no_dtx` give
a usable payload; `crc_failure`, `dtx` and `dtx_not_checked` are dropped and
counted as invalid HARQs / CSIs. PUCCH F0/F1 HARQ has no CRC and reports
`ack` / `nack` / `dtx` directly. Enums: `include/ocudu/ran/harq_id.h`,
`include/ocudu/ran/uci/uci_mapping.h`.

## SR and CSI

- SR is positive or negative; with HARQ/CSI on one PUCCH an all-zero SR field is
  negative for all SR resources (TS 38.213 §9.2.5.1). An SR slow to become a grant
  shows as a large `max_sr_to_pusch_delay`.
- Only valid CSI updates CQI/RI/PMI. CSI Part 2's size derives from Part 1 (TS
  38.214 §5.2.3): Part 1 undecoded makes Part 2 unusable.

## Where it shows

- Per UE (stdout table, METRICS scheduler UE lines, `metrics.json` `ue_list[]`):
  DL `nok` mixes NACK and DTX; UL `nok` is PUSCH `crc=KO`. `cqi` / `ri` are from
  the last valid CSI (`n/a` before the first).
- Per cell: `nof_pucch_f0f1_invalid_harqs`, `nof_pucch_f2f3f4_invalid_harqs`,
  `nof_pusch_invalid_harqs` (high ⇒ UL control reception problem; the way to tell
  an undetected ACK from a NACK); `nof_pucch_f2f3f4_invalid_csis`,
  `nof_pusch_invalid_csis`; `failed_uci` / `nof_failed_uci_allocs` (HARQ-ACK
  resource not placed, so the DL grant is **skipped**, not a KO); late DL/UL HARQs.
- PHY lines: PUCCH carries `metric`, `sinr` and the HARQ codes (DTX included);
  PUSCH `crc=OK/KO`. PUCCH `metric≈0`, deeply negative `sinr` and DTX codes on a
  releasing UE is missing UL feedback (`../troubleshooting/harq-ko-bler.md`
  § Release-phase KOs).
