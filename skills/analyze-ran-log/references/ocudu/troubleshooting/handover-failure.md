# Troubleshooting: handover failure

A handover was triggered but did not complete: no RRC reconfiguration complete
on the target, or RLF / reestablishment after the handover command. How each
flavour shows, levels and the Retina test names: `../reference/handover.md`.

## Candidate causes → distinguishing signal

| Cause | Signal |
|---|---|
| UE failed RA on the target | No PRACH from the UE on the target pci after the command; UE log shows the target RACH failing |
| Sync failure, fallback to reestablishment | Reestablishment request shortly after the command, cause `reconfigurationFailure` or `handoverFailure` (`reestablishment.md`) |
| Target radio / stale TA | Late HARQs or KOs on the target pci around the handover time |
| Command never sent | Measurement reports arrive but no trigger: A3 threshold not met or no neighbour configured (`cu_cp.mobility.trigger_handover_from_measurements`) |

## Investigation

1. Levels: if RRC and CU resolve to `warning`, go to step 4.
2. Attempted vs completed: the summary counts completions. Intra-CU: CU-CP
   triggers minus target-routine finishes = handovers not completed
   (`--layer CU-CP --pattern 'Trigger intra-CU' --count` against
   `--pattern 'Handover Target Routine' --count`). Inter-gNB: NGAP
   `HandoverRequired` on the source vs `HandoverNotify` on the target.
3. Per-UE timeline: `--pattern 'handover' --ue <N>` (CU-CP and NGAP).
4. Without RRC lines: the command body is in `f1ap.pcap` (UE context
   modification with `reconfigurationWithSync`) or `ngap.pcap` (`pcap` type);
   infer the handover from SCHED PRACH on a new pci and `ue_reconf` events.
5. The UE log (`amari-ue` type) settles whether the UE acquired the target, sent
   the complete, or declared RLF.
