# OCUDU — investigate slot

## symptom — how to identify things here

- Which component: `ocudu-gnb-*` vs `ocudu-cu-*` vs `ocudu-du-*`.
- Which UE, by the identifier of the log at hand (`reference/log-format.md`
  § Identifiers).
- Time window, from the summary's timeline or the METRICS periods.

Run `overview.md`'s summary script if it hasn't run; its anomalies are the
primary leads.

## symptom → playbook

Most specific first; prefer a row whose signal you can point at.

| Symptom | Playbook |
|---|---|
| Crash / abnormal exit | `troubleshooting/abnormal-exit.md` |
| AMF connection or NG setup failed or dropped | `troubleshooting/ngap-amf-connection.md` |
| PHY-only: PRACH undecoded, persistent `crc=KO`, ZMQ rx idle | `troubleshooting/phy-issues.md` |
| UE stuck in fallback: ConRes timer expiry, RRC setup/reestablishment timeout, Msg4 never scheduled | `troubleshooting/ue-fallback-scheduling-issues.md` |
| RRC reestablishment | `troubleshooting/reestablishment.md` |
| Handover triggered but not completed, or RLF after it | `troubleshooting/handover-failure.md` |
| UE released unexpectedly, release stuck | `troubleshooting/ue-release-issues.md` |
| UE never attached, or Initial Context Setup not finished | `troubleshooting/ue-attach-failure.md` |
| Attached but no data, DRB never up | `troubleshooting/no-user-plane.md` |
| UL KOs at PUSCH noise level, PUCCH healthy, SRs then RAs | `troubleshooting/harq-ko-bler.md` § UE not transmitting |
| High DL/UL KOs / BLER | `troubleshooting/harq-ko-bler.md` |
| Low throughput, late HARQs, failed PDCCH, BLER normal | `troubleshooting/throughput-degradation.md` |

Overlaps:

- "Never attached" is an outcome; a fallback-scheduling or PHY signal is a cause.
  Start at the cause when you see it; `ue-attach-failure.md` is the entry when
  you don't.
- High BLER causes low throughput: `harq-ko-bler.md` first,
  `throughput-degradation.md` only when BLER is normal.
- A post-HO RLF matches handover, reestablishment and release:
  `handover-failure.md` owns it when a handover command preceded the drop.

## checks specific to this type

- Scope by `--ue` / `--rnti` / `--pci` before widening a time window.
- Config-driven behaviour: compare the YAML with the CONFIG echo before blaming
  the code; the echo is what ran (`query.md`).
