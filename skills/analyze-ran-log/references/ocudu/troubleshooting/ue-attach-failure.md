# Troubleshooting: UE attach failure

The UE never completes RRC connection and Initial Context Setup (ICS). Ladder:
`../../common/procedures/ue-attach.md`. Find the last phase that happened, then
the first that didn't.

How the phases show in OCUDU: SCHED PRACH, RAR and Msg3 grant (scoped by RNTI;
`ue=8192` before a DU index), MAC Msg3 subPDUs and `MAC UE Creation`, MAC DL PDU
with the `CON_RES` CE (Msg4), `CU-CP-F1` initial UL RRC transfer, `CU-CP`
`UE created`, RRC setup messages, NGAP initial UE message and NAS transfers,
NGAP ICS request, `CU-CP` ICS routine started → finished, NGAP ICS response.
Security mode, capability enquiry, F1 UE context setup and the E1 bearer
exchange (`no-user-plane.md`) run inside the ICS routine.

## Boundary with fallback scheduling

A missing RRC setup complete splits on whether Msg4 was ever emitted: no
`CON_RES` DL PDU and the ConRes timer expires → `ue-fallback-scheduling-issues.md`;
Msg4 scheduled and ACKed but no reply, or a break elsewhere → here.

## Candidate causes → distinguishing signal

| Last phase seen | Candidate cause | Signal |
|---|---|---|
| None | PRACH not detected: UE power, SSB alignment, `prach_config_index` | `phy-issues.md` |
| PRACH | Msg3 not decoded: power, timing, grant | PUSCH `crc=KO` on the TC-RNTI, `msg3_nok` |
| MAC UE created | Msg4 never scheduled | `ue-fallback-scheduling-issues.md` |
| F1 initial UL RRC transfer | CU-CP rejected the UE (e.g. `max_nof_ues`) | no CU-CP `UE created`; warnings |
| Msg4 sent | UE did not decode/ACK Msg4, or UL side failed | no RRC setup complete; UE log |
| 2-step RA MsgB | UE ACKed a successRAR-only MsgB (`tbs=12`, PUCCH `ack=1`), but the following PDSCH under the new C-RNTI (carrying RRC Setup) retransmits and is never ACKed | `S=0` is spec-legal (`../../common/procedures/random-access.md` § 2-step RA type), not the bug. Candidates: UE / test rig not monitoring PDCCH under the fresh C-RNTI vs the gNB search-space config for it |
| RRC setup complete | NAS stalls: AMF authentication, 5GC | no ICS request; `amf_ue` id never assigned |
| ICS routine started | UE did not answer security mode / reconfiguration, or E1 bearer setup failed | routine not finished; `no-user-plane.md` |
| ICS response | AMF released at once: NAS rejected | release command right after; cause IE (`ue-release-issues.md`) |

## Investigation

1. PRACH: summary count, or `--layer SCHED --pattern prach --count`.
2. UE creation: `--layer CU-CP --pattern "UE created" --max-lines 20`.
3. RRC setup complete: `--layer RRC --pattern rrcSetupComplete --max-lines 10`.
4. ICS: `--layer CU-CP --pattern "Initial Context Setup" --max-lines 20`.
5. One UE's gap: `--rnti <hex> --max-lines 200`.
6. UE log (`amari-ue` type): whether it decoded Msg4, sent the reconfiguration
   complete, answered NAS authentication.

## Multi-UE: which UEs missed ICS

When the summary's `Initial Context Setup OK: K/N` has K < N, list each RRC
setup complete whose `ue=N` got another setup complete, or the log ended,
before its ICS finished. It anchors on the RRC setup, not `UE created`:
handover, reestablishment and resume UEs run no ICS.

```bash
C=<cache-dir>; mkdir -p "$C"
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_log_search.py gnb.log --unpaired ics > "$C/ocudu-missed-ics.txt"
wc -l < "$C/ocudu-missed-ics.txt"
```

Empty while the summary shows a gap: the log strings drifted from the
script's; grep looser (`--layer CU-CP --pattern "Initial Context Setup"`).
