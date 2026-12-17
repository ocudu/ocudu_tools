# Handover in OCUDU logs

Ladder and variants: `../../common/procedures/handover.md`. Failed handovers:
`../troubleshooting/handover-failure.md`. Only what is non-obvious in the gNB log.

## Flavours and where each shows

- **Intra-CU** (intra-DU, or inter-DU in a CU/DU split): CU-CP logs a trigger
  naming intra-DU or inter-DU, then F1 UE context modification towards the DU.
  No NGAP. Completion is the **target** UE's CU-CP `Intra CU Handover Target
  Routine` finishing; the source-side routine logs at debug only.
- **Inter-gNB** over NGAP: the source logs `HandoverRequired` → `HandoverCommand`
  → UE context release; the target `HandoverRequest` →
  `HandoverRequestAcknowledge` → `HandoverNotify`. The RAN status transfers carry
  no UE ids on their log lines. Xn handovers use XnAP (`XNAP`, `CU-CP-XN`) instead.
- On the target cell a new PRACH under a new TC-RNTI follows (a dedicated
  preamble with CFRA), then MAC UE reconfiguration and RRC reconfiguration
  complete. A MAC/SCHED `ue_reconf` event marks it even without RRC lines.

## Levels

The level is per run (Retina `gnb.all.log_level`); check `all_level`,
`rrc_level` and `cu_level` in the YAML (a layer without its own key takes
`all_level`). `reconfigurationWithSync` is visible only in RRC bodies at
`rrc_level: debug`. At `warning` (e.g. VIAVI nightlies) the CU/RRC handover lines
are absent: use the scheduler signals above or `f1ap.pcap` / `ngap.pcap`.

## Retina mobility tests

A run dir is named e.g. `test_gnb[multiue.mobility.inter_ru_ho]`:

- `mobility.intra_ru_ho.key_regen`: intra-gNB, cells of the same RU.
- `mobility.inter_ru_ho.{baseline,cfra_ho,conditional_ho}`,
  `multiue.mobility.inter_ru_ho`, `multiue.mobility.inter_ru_cfra_ho`: intra-gNB,
  cells on different RUs; `cfra` uses contention-free RA on the target.
- `mobility.inter_du_ho.baseline`, `multiue.mobility.inter_du_ho` (`test_cu_2du`):
  intra-CU inter-DU.
- `mobility.inter_cu_ho.{baseline,xn_ho,xn_cho}`, `multiue.mobility.inter_cu_ho`
  (`test_2gnb`): inter-gNB.
- `mobility.reestablishment.intra_ru`, `multiue.mobility.reestablishment`: RLF and
  reestablishment (`../troubleshooting/reestablishment.md`).
