# correlate — overview slot

The cross-source layer added **on top of** the per-component summaries,
and the value-add of a whole-run overview: things no single artifact can see.

## clock / slot alignment

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/correlate/align_clocks.py <test-dir>
# A dir without Retina component dirs, e.g. a bare gnb.log + pcaps:
python3 ${CLAUDE_SKILL_DIR}/scripts/correlate/align_clocks.py --cu <gnb.log> [--gnb <gnb or du log>] [--ue <ue.log>]
```

What it checks: `cross-correlation.md` § Scripts. Surface a non-zero log↔pcap Δ
or any PHY slot offset as an anomaly. The UE↔gNB check needs a `ue.log`; for a
gNB+VIAVI run only the same-process line remains. Report an off-host source as
"offset not measured" (`cross-correlation.md` § Clocks).

## radio reconciliation (optional)

When the run has PHY-level data on both sides and the overview should state
whether the air interface was healthy:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/correlate/correlate_radio.py <run-dir> --kind pusch
```

Reports rx-ok / rx-ko / missing / contention. Skip for a quick overview; include
when the per-component summaries already flagged PHY anomalies. In a split run it
takes the first DU log and lists the other DUs; UE events on their cells read
`gnb-missing`, so rerun with `--gnb <other du.log>`. It exits with an error on a
gNB log without PHY lines (CU, or `phy_level` below info), and on a UE log without
them (empty, or PHY logging off in its `log_options`).

## cross-source block

Feeds the *Clocks*, *Cross-source picture* and *Anomalies* parts of the driving
playbook's consolidated block:

```
**Clocks:** all UTC; log↔pcap Δ <x> ms; UE↔gNB PHY slots aligned | offset <n> slots

### Cross-source picture
- Attach/release counts reconciled across UE ↔ gNB ↔ pcap
- Radio: <PUSCH rx-ok / rx-ko / contention, if correlate_radio.py was run>
- Timeline headline: first PRACH → attach → traffic → release
```

## cross-source anomalies

The ones worth calling out, because no single type can see them:

- UE reached REGISTERED but the gNB has no matching UE context (or vice-versa).
- pcap shows a release/cause the logs don't, or the counts disagree.
- Clock or PHY-slot misalignment reported by `align_clocks.py`.
- Side attribution (`crc=KO` with a UE TX) and count reconciliation:
  `cross-correlation.md` § Cross-source signals only this layer can see. Report
  *where* UEs are lost, not the raw tallies.
