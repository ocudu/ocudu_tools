# correlate — query slot

For answers that require lining up ≥2 sources.

## question → tool

| Question | Tool |
|---|---|
| "Did every PRACH/PUSCH the UE sent reach the gNB?" | `correlate_radio.py <run-dir> --kind pusch` (and `--kind prach`) |
| "Is the UE↔gNB↔pcap on the same clock?" | `align_clocks.py <test-dir>`, or `--cu/--gnb/--ue <log>` without Retina component dirs |
| "Trace UE 0003 end to end" | `ue_table.py` + `correlate_radio.py --rnti`, guided by `procedures/attach-end-to-end.md` |
| "Which UE owns C-RNTI 0x4607 across the logs and pcap?" | `ue_table.py <run-dir> --where rnti=0x4607` (log, F1AP, NGAP and E1AP ids), guided by `ue-identity-map.md` |
| "Follow one UE through its handovers" | `ue_table.py <run-dir> --where ue_trace=N` (or `--where amf_ngap=…`), `--traces` for one row per UE |
| "Did the handover complete on the target cell?" | `procedures/handover-end-to-end.md` |
| "Which side dropped the UE — UE, radio, or gNB?" | `procedures/radio-link-failure.md` |

Scripts live in `${CLAUDE_SKILL_DIR}/scripts/correlate/` and are run with
`python3 <full path>`.

## anchor on the right key

Matching-key priority: `cross-correlation.md` § Matching-key priority. For UE
identity, anchor on the Amarisoft UEID / C-RNTI chain (`ue-identity-map.md`): the
UEID is stable across a handover, the C-RNTI is not.
