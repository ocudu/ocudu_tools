# VIAVI — investigate slot

## symptom — how to identify things here

- Which `UE Id` (decimal, e.g. `113`).
- Expected vs observed behaviour, and an approximate time window.

Run `overview.md`'s summary script if it hasn't run; treat its **Anomalies** as
primary leads.

## symptom → playbook

Ordered **most-specific first** — take the first row that matches.

| Symptom | Playbook |
|---|---|
| Random-access errors (`Max_Preambles_Exceeded`) | `troubleshooting/random-access.md` |
| `LOWER LAYER FAILURE IND`, Re-establishment Started / Dropped / Error, RLC max-retx | `troubleshooting/radio-link.md` |
| UE never connected / `CONNECTION FAILED IND` | `troubleshooting/ue-attach.md` |
| UE connected but never `REGISTRATION IND` | `troubleshooting/ue-attach.md` |
| Low throughput / high BLER | `troubleshooting/throughput.md` |
| Non-`0x00` response or MTE `RETURN CODE` != 0 | § checks specific to this type |

Load the matching playbook and follow its § Investigation checklist.

## checks specific to this type

- The VIAVI log is the **tester's** view. A failure here usually needs the OCUDU
  gNB log or a pcap to confirm the network-side cause — always name what to
  compare against.
- Tester command responses carry a status code: a non-`0x00` response, or an MTE
  `RETURN CODE` != 0, means the *tester* rejected the command, which is a
  test-harness problem, not a RAN failure. Rule that out before investigating
  the network.
