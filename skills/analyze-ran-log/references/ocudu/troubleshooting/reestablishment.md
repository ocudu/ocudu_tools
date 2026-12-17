# Troubleshooting: RRC reestablishment

The UE declared RLF and tries to restore its connection. Two questions: **what
caused the RLF**, and **did recovery succeed**. Ladder and fallback:
`../../common/procedures/reestablishment.md`.

How it shows in OCUDU: a new PRACH and TC-RNTI, a new DU UE, an F1 initial UL RRC
transfer whose RRC message is the reestablishment request (old C-RNTI, old pci,
cause); CU-CP matches it to the old `ue=` context. The gNB answers on **DCCH
(SRB1), not CCCH**, then reconfigures. Reestablishment grants run in fallback
(`ue-fallback-scheduling-issues.md`).

## Outcome → signal

| Outcome | Signal |
|---|---|
| Recovered | Reestablishment complete, then reconfiguration complete |
| Rejected (max UEs, mismatched ids) | CCCH `rrcReject` after the request |
| Fallback to full setup (old context gone, other gNB, or `cu_cp.rrc.force_reestablishment_fallback: true`) | CCCH `rrcSetup` after the request |
| No complete | UE did not answer: radio gone, or the DCCH grant never scheduled (fallback scheduling) |

## RLF cause

The request's cause (continuation line, or the pcap):
`reconfigurationFailure` / `handoverFailure` → `handover-failure.md`;
`otherFailure` → generic RLF (out-of-sync, T310, RA max). On the gNB side, DU RLF
detection logs one of two triggers (`../reference/log-format.md` § Non-obvious
markers).

## Investigation

1. Attempts: `--pattern rrcReestablishment --max-lines 30`.
2. Old UE before the request: `--rnti <old> --before <request time> --max-lines 80`.
3. Radio before it: `--layer PHY --rnti <old> --after <T-2s> --before <request time> --pattern "crc=KO|sr=yes" --max-lines 30`.
4. UE log (`amari-ue` type): its reestablishment event and RLF reason.
