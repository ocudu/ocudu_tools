# Procedure: UE release

gNB-log observation surface. The artifact-agnostic message ladder (and the
cause-IE values) is `../../common/procedures/ue-release.md`; this file maps it to
the OCUDU `gnb.log` lines. For an unexpected / stuck release, or release-phase DL
KO bursts, diagnose with `../troubleshooting/ue-release-issues.md`.

## Expected sequence

| Step | Layer | Log line |
|---|---|---|
| 1 | NGAP | `Rx PDU ... UEContextReleaseCommand` (carries `cause` IE) |
| 2 | RRC  | `DCCH DL rrcRelease` |
| 3 | CU-CP-E1 | `Tx PDU ... BearerContextReleaseCommand` |
| 4 | CU-UP-E1 | `Rx PDU ... BearerContextReleaseCommand` |
| 5 | CU-UP | `ue=N: Disconnecting PDU session with psi=N` |
| 6 | CU-UP-E1 | `Tx PDU ... BearerContextReleaseComplete` |
| 7 | CU-CP-E1 | `Rx PDU ... BearerContextReleaseComplete` |
| 8 | CU-CP-F1 | `Tx PDU ... UEContextReleaseCommand` |
| 9 | DU-F1 | `Rx PDU ... UEContextReleaseCommand` |
| 10 | DU-MNG | `ue=N: DRB traffic stopped` |
| 11 | DU-F1 | `proc="UE Context Release": RRC container not ACKed within a time window of 120msec.` *(common in simulated runs — the UE doesn't ack the DL because the test ends; benign)* |
| 12 | DU-MNG | `ue=N proc="UE Delete": Procedure started....` |
| 13 | DU-MNG | `ue=N: SRB and DRB traffic stopped` |
| 14 | DU-F1 | `ue=N c-rnti=0xNNNN ... F1 UE context removed.` |
| 15 | DU-MNG | `ue=N proc="UE Delete": Procedure finished successfully.` |
| 16 | DU-F1 | `Tx PDU ... UEContextReleaseComplete` |
| 17 | CU-CP-F1 | `Rx PDU ... UEContextReleaseComplete` |
| 18 | CU-CP | `ue=N: "UE Removal Routine" finished successfully` |
| 19 | NGAP | `Tx PDU ran_ue=N amf_ue=N: UEContextReleaseComplete` |

The un-ACKed RRCRelease at step 11 shows up as DL KOs in the UE's final metrics
interval: `../troubleshooting/harq-ko-bler.md` § Release-phase KOs in depth.

After step 19 the AMF considers the UE released. The gNB context for `ue=N`
no longer exists; a re-attach gets a fresh context, possibly under the same
`ue=N` index (indexes are reused).

## Diagnosing failures

For failure markers (stuck release, context leak, inactivity trigger) and the
investigation checklist, see `../troubleshooting/ue-release-issues.md`.

## Cross-references

- `ue-attach.md` — release reverses the attach.
- `../troubleshooting/harq-ko-bler.md` — release-phase DL KO bursts.
- `pcap` type: `ngap.pcap` carries the `cause` IE in `UEContextReleaseCommand`.
