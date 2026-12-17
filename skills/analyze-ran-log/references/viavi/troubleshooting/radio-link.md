# Troubleshooting: radio-link failure and reestablishment (VIAVI)

A connected UE lost its link. The artifact-agnostic ladder is
`../../common/procedures/reestablishment.md`; the expected sequence is
`../reference/radio-link.md`.

## Failure markers

| Marker | Meaning |
|---|---|
| `MTE 0 NR LOWER LAYER FAILURE IND:UE Id:N` | RLF declared below RRC |
| `RRC RRC Connection Re-establishment Started: UE Id: N` | UE attempts reestablishment |
| `RRC UE Id:N: RRC Re-establishment Dropped (…)` | Not attempted: disabled by `RRC_DISABLE_CONNECTION_REESTABLISHMENT` or UE not registered |
| `RRC UE Id:N: User Triggered RRC Re-establishment Error (…)` | Refused before AS security / DRB setup |
| `L2 RLC maximum retransmissions reached (UE Id: N, …)` | RLC gave up (a common RLF trigger) |

## Investigation checklist

1. Trace one affected UE (from the summary's Anomalies UE Ids):
   `viavi_log_search.py <log> --ue N`. Note what precedes the failure: RA Error
   (then `random-access.md`), RLC max-retx, or nothing.
2. Dropped / Error right after attach (before `REGISTRATION IND`) is expected
   tester behaviour, not a RAN fault; check whether it only hits such UEs.
3. Time-cluster the markers (`--event "LOWER LAYER FAILURE" --after … --before …`):
   many UEs at once points at the cell or gNB, a few spread out at per-UE radio.
4. Attribute the side with the gNB log and MAC pcap per
   `../../correlate/procedures/radio-link-failure.md`, joining UE Id to C-RNTI per
   `../../correlate/ue-identity-map.md` § Joining via the VIAVI log.
