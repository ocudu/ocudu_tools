# Troubleshooting: attached but no user-plane data

The UE attached at RRC level but no data flows: no GTPU SDUs, DRB never usable.
The break is in PDU session / DRB setup. Ladder:
`../../common/procedures/pdu-session-setup.md`; it overlaps the tail of Initial
Context Setup.

How it shows in OCUDU:

- E1 bearer context setup between `CU-CP-E1` and `CU-UP-E1`; `CU-UP` then logs
  its own `UE created` for the bearer context. The PDU session's tunnel details
  at CU-UP log at debug only.
- The F1 UE context modification registers the DRBs at the DU, which returns
  its F1-U DL TEIDs; the E1 bearer context **modification** feeds them to the
  CU-UP, before the RRC reconfiguration. CU-UP then logs the F1-U attach and the
  modified DRB.
- `GTPU` logs the tunnels added, then per-SDU lines once traffic flows.

## Candidate causes → distinguishing signal

| Cause | Signal |
|---|---|
| CU-UP not started or rejected the bearer | Bearer context setup request without response; `CU-UP` warnings |
| Bearer setup failed (QoS, DRB id) | Response lists failed bearers; cause IE in `e1ap.pcap` |
| F1-U tunnel attach failed on the DU | Bearer modification stalls; no F1-U attach at CU-UP |
| Tunnel not created | Reconfiguration complete but no GTPU tunnel lines (or GTPU below info) |
| No UE traffic | Everything up, no UL GTPU SDUs: UE not generating traffic or its PDU session not active (UE log) |

## Investigation

1. Bearer context: `--pattern "BearerContext(Setup|Modification)(Request|Response)" --max-lines 40`.
2. F1-U attach: `--layer CU-UP --pattern "F1-U|teid" --max-lines 20`.
3. User plane: `--layer GTPU --max-lines 30`.
4. Reconfiguration: `--layer RRC --pattern rrcReconfiguration --max-lines 30`.
5. E1 below info: `e1ap.pcap` / `f1ap.pcap` with the `pcap` type.

Attach itself incomplete: `ue-attach-failure.md`.
