# Troubleshooting: throughput degradation

The run completes but DL or UL throughput is below what the bandwidth and MCS
allow, or METRICS show late HARQs. High BLER first: `harq-ko-bler.md`.

The summary's scheduler metrics (from `metrics.json`) come first: peak bitrates,
max latency, late HARQs, failed PDCCH, error indications. Field names vary by
build: list them before relying on one (`../reference/log-format.md` § METRICS
lines).

## Candidate causes → distinguishing signal

| Cause | Signal |
|---|---|
| Poor radio | Low CQI / RI, low MCS with low `pusch_snr_db` |
| Link adaptation | MCS well below the table max (27 for 256QAM, 28 for 64QAM) at high SNR (`pusch_snr_db > 25`) |
| Scheduler HARQ timing | Late DL/UL HARQs; latency histogram's right bins growing over time |
| PDCCH / CORESET crowded | Failed DL/UL PDCCH counters |
| HARQ-ACK resource not placed | Failed UCI allocations: grants skipped, no KOs |
| Workload-limited | `dl_brate` matches the test's CBR rate (UE log `cbr_recv` / `cbr_send`) |
| Host overload (ZMQ) | Latency spikes with late HARQs; `ps_info_gnb.txt` |
| Logging load | PDCP (or other per-packet layers) at info in a performance test; expect `pdcp_level: warning` |
| Deliberate throttle | `ru_sdr.expert_cfg.low_phy_dl_throttling` non-zero |
| Cell not found / wrong ARFCN | UE log (`amari-ue` type) |

stdout table extras: buffer status (`dl_bs`, `bsr`) high without throughput ⇒
scheduler / PDCCH; `phr` < 10 ⇒ UE near max power; drifting `ta` ⇒ clock issue
or moving UE.

## Investigation

1. Spike windows: `--layer METRICS --pattern "late_dl_harqs=[1-9]|failed_(common_)?(dl_|ul_)?pdcch=[1-9]" --max-lines 20`.
2. Per cell and per UE:
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_metrics.py gnb.log --layer sched --by pci
   python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_metrics.py gnb.log --layer sched_ue \
       --fields dl_brate,ul_brate,dl_mcs,ul_mcs,cqi,pusch_snr_db,dl_error_rate,ul_error_rate --by ue
   ```
3. Slot-level grants of one UE: `schedtrace_ue_metrics.py` (`../query.md`).
