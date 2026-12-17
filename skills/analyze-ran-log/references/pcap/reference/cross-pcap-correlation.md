# Cross-pcap correlation

How to align events across the sibling pcaps of a run.

## Time base

`frame.time_epoch` (UTC, µs) is directly comparable between pcaps written by one
process, e.g. the five pcaps of an integrated gNB. In a split run the CU-CP, CU-UP
and DU write their own pcaps and may run on different hosts: see
`../../correlate/cross-correlation.md` § Clocks before comparing them.

A pcap may start later or end earlier than its siblings (e.g. NGAP begins when the
AMF link comes up). When ranges don't overlap, `correlate_run.py` warns.

The expected per-procedure sequences across pcaps are in the `reference/<procedure>.md`
docs (`registration.md`, `pdu-session-setup.md`, `ue-context-release.md`, …).

## Identifier joining

| From | To | Join key |
|---|---|---|
| F1AP `gNB-DU-UE-F1AP-ID` | F1AP `gNB-CU-UE-F1AP-ID` | Both fields appear once the CU assigns its ID (from the first DLRRCMessageTransfer). |
| F1AP UE | NGAP `RAN-UE-NGAP-ID` | The NAS PDU of the UL RRCSetupComplete (F1AP ULRRCMessageTransfer) is the one in NGAP InitialUEMessage. |
| NGAP `RAN-UE-NGAP-ID` | NGAP `AMF-UE-NGAP-ID` | The AMF assigns it in its first DownlinkNASTransport; both appear together from then on. |
| NGAP UE | E1AP `gNB-CU-CP-UE-E1AP-ID` / `gNB-CU-UP-UE-E1AP-ID` | The UPF TEID of NGAP PDUSessionResourceSetup is the one in E1AP BearerContextSetup. |
| F1AP `C-RNTI` (InitialULRRCMessageTransfer, or UEContextSetupResponse on a HO target) | MAC `mac-nr.rnti` | Direct equality. |

`ue_table.py` makes these joins, with the gNB log, into one row per UE:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/correlate/ue_table.py <run-dir>
```

See `../../correlate/ue-identity-map.md` § One table per run. The per-protocol
lists are `f1ap_ue_ids.py`, `ngap_ue_ids.py`, `e1ap_ue_ids.py`.

## Default windows

For investigation drilling around a known failure event at epoch `T_fail`:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/pcap/correlate_run.py <run-dir> \
    --around <T_fail> --window-ms 2000
```

This shows everything in the 2-second window across the pcaps, time-sorted.

Adjust the window:
- Random-access investigations: 50–200 ms is usually enough.
- Handover investigations: 500 ms to a few seconds (preparation + execution).
- AMF / PDU-session timing: extend to several seconds (AMF round-trips).
