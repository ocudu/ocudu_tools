# Troubleshooting: PHY / radio link issues

The gNB log is a poor source of raw radio quality; the UE log holds most of it
(`amari-ue` type). The gNB shows PHY trouble indirectly.

## Candidate causes → distinguishing signal

| Cause | Signal |
|---|---|
| UE did not transmit PRACH, or too weak | PHY PRACH occasions with an empty detected-preamble list; no SCHED PRACH events |
| Msg3 / UL decode failure | PHY PUSCH `crc=KO` for the TC-RNTI; METRICS `msg3_nok > 0` |
| UL degradation | Persistent PUSCH `crc=KO` with low `sinr`; `sinr=-inf` is UL silence, a problem only when the UE should transmit |
| HARQ feedback missing or late | Late DL/UL HARQ counters; SCHED logs PDSCH/PUSCH allocations skipped because all HARQs await ACK / CRC |
| PDCCH capacity | `failed_(common_)?(dl_\|ul_)?pdcch` non-zero (older builds one `failed_pdcch`) |
| Simulator UE side not started | ZMQ rx `Waiting for data` before any UE attached and persisting (after release it is normal idle) |

## Investigation

1. PRACH vs UE creations. Count PRACH events with `grep -o` (one SCHED line can
   list several; form depends on level, `../reference/log-format.md` § Line
   layout). Count DU UE creations under `DU-MNG` (`UE Create` procedure
   finished); `UE created` also matches CU-UP and overcounts. Far more PRACHs
   than creations ⇒ Msg3/Msg4 failing or PRACH config wrong. Handovers also
   create UEs on the target DU.
2. CRC failures: `--layer PHY --pattern "crc=KO" --max-lines 100`.
3. Late HARQs per period:
   `ocudu_metrics.py gnb.log --layer sched --fields late_dl_harqs,late_ul_harqs --rows`.
4. ZMQ stall: `--pattern "Waiting for data" --max-lines 5`; if before any attach,
   check the `amarisoft-ue-*` component.
5. UE log for ground truth: PRACH transmissions, CSI, RLF.

Throughput impact of late HARQs and PDCCH failures: `throughput-degradation.md`.
