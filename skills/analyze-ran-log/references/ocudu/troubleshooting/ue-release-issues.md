# Troubleshooting: UE release issues

A UE released unexpectedly, a release never completed (context leak), or releases
produced DL KO bursts. Ladder and cause values:
`../../common/procedures/ue-release.md`.

How it shows in OCUDU: NGAP release command → RRC release → E1 bearer context
release (CU-UP disconnects the PDU session) → F1 UE context release → DU-MNG
`UE Delete` procedure → CU-CP `UE Removal Routine` finished → NGAP release
complete. The CU-CP routine finishing is the CU-side completion; `UE Delete`
the DU side. `ue=` indexes are reused by the next UE.

## Gotchas

- The DU-F1 "RRC container not ACKed within a time window" during release is
  common and benign in simulated runs: the UE does not ACK the final RRC Release
  because the test is ending. A concern on real radios only if persistent.
- That un-ACKed release plus in-flight DL HARQs shows as DL KOs in the UE's final
  metrics period: a UL scheduling race under load, not a link fault
  (`harq-ko-bler.md` § Release-phase KOs).
- Inactivity release (`cu_cp.inactivity_timer`) is normal in idle tests; CU-CP
  logs it at debug only.

## Candidate causes → distinguishing signal

| Cause | Signal |
|---|---|
| AMF-initiated, by cause | NGAP release command; cause IE in `ngap.pcap`, or in `gnb.log` with `ngap_level: info` and `hex_max_size > 0` (values: common ladder) |
| gNB-initiated (RLF) | NGAP UE context release **request** before the command; DU RLF trigger (`../reference/log-format.md` § Non-obvious markers) |
| CU-UP stuck | No E1 bearer context release complete; `CU-UP` lines |
| Release stuck mid-flow (context leak) | Release command without the CU-CP removal routine finishing; F1/E1 timeout warnings |

## Investigation

1. Triggers: `--pattern UEContextReleaseCommand --max-lines 20`.
2. Completions: `--layer CU-CP --pattern "UE Removal Routine" --count`.
3. UEs never released (creations > removals at a clean shutdown): each CU-CP
   creation (`<time> ue=N`) whose `ue=N` was created again, or the log ended,
   before its removal finished. Anchor on `CU-CP` (CU-UP also logs `UE created`);
   patterns are version-dependent hints:
   ```bash
   LC_ALL=C grep -aE '\[CU-CP +\] \[I\] ue=[0-9]+( c-rnti=0x[0-9a-f]+: UE created|: "UE Removal Routine" finished)' gnb.log \
     | awk '{ match($0, /ue=[0-9]+/); u = substr($0, RSTART, RLENGTH) }
            /UE created/ { if (u in p) print p[u]; p[u] = $1 " " u; next }
            { delete p[u] } END { for (u in p) print p[u] }' | sort
   ```
