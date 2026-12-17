# Procedure: radio-link failure and reestablishment (VIAVI)

VIAVI-log observation surface. The artifact-agnostic ladder is
`../../common/procedures/reestablishment.md`.

For diagnosing a failure, see `../troubleshooting/radio-link.md`.

## Expected sequence (one UE)

All lines are `I: CMPI` events keyed by `UE Id:N`; exact shapes in
`log-format.md` § CMPI events.

```
L2 RLC maximum retransmissions reached (UE Id: N, UL SRB Id: 1)   ← optional trigger
L2 Random Access Initiated :UE Id:N (SR MAX Exceeded: …)
L2 Random Access Error :UE Id:N (Result: Max_Preambles_Exceeded, …)
RRC RRC Connection Re-establishment Started: UE Id: N             ← or Dropped / Error
RRC Cell Selection: UE Id: N
L2 Random Access Initiated :UE Id:N (Connection Establish: …)
L2 Random Access Complete :UE Id:N (…)
MTE 0 NR DISCONNECTION IND:UE Id:N
MTE 0 NR CONNECTION IND:UE Id:N
```

## Vocabulary

| Line | Meaning |
|---|---|
| `RRC UE Id:N: RRC Re-establishment Dropped (…)` | Not attempted (disabled in the tester, or UE not registered); the UE drops to a new connection |
| `RRC UE Id:N: User Triggered RRC Re-establishment Error (…)` | Refused: no AS security or DRB yet; the UE drops to a new connection |
| `MTE 0 NR LOWER LAYER FAILURE IND:UE Id:N` | Link lost below RRC; often right after `NR CONNECTION FAILED IND` |

The RA retry after a reestablishment carries the `Connection Establish` trigger,
not a reestablishment one.
