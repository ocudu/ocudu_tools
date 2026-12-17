# Procedure: random access (VIAVI)

VIAVI-log observation surface. The artifact-agnostic RA ladder is
`../../common/procedures/random-access.md`; this file is the tester-side view.

Random access is the most common VIAVI failure signal and the entry point for
most attach/mobility problems. Every PRACH attempt is an `I: CMPI L2 Random
Access …` line keyed by `UE Id:<N>`.

## Line shapes

```
L2 Random Access Initiated :UE Id:N (<trigger>: Cell Id C, Dl Freq F, SSB Id S)
L2 Random Access Complete  :UE Id:N (TC-RNTI: 0xXXXX, TimingAdv: T, PreambleTxCount: P)
L2 Random Access Error     :UE Id:N (Result: <reason>, TC-RNTI: -, TimingAdv: -, PreambleTxCount: P)
L2 Random Access Cancelled :UE Id:N (…)
```

`<trigger>` tells you *why* the UE did RA:

| Trigger | Cause |
|---|---|
| `Connection Establish` | Initial / idle-to-connected access |
| `Handover` | Contention-free RA onto a target cell |
| `SR MAX Exceeded` | Scheduling-request retries exhausted → RA fallback |
| `SR NO Resource` | No SR resource configured → RA fallback |

`PreambleTxCount` = preambles sent before success/failure (1 = first-shot
success; high values = poor coverage / contention). An **Error** is typically
followed immediately by `RRC RRC Connection Re-establishment Started` for the
same UE.

## Counting

The summary script's Random Access section; by hand: `log-format.md` § Key grep
recipes.

Initiated vs Complete vs Error do **not** reconcile to a single arithmetic
identity across the run — a UE can be Initiated in one window and Complete/Error
in another, and an attempt may be Cancelled. Read them as rates, not a balance.
