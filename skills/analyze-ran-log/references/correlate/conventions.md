# correlate — conventions

Entry point for the **cross-artifact** type: lining up the same event across the
Amarisoft UE log, the OCUDU gNB log, the pcaps, and (where present) the VIAVI
tester log for a whole run.

**Read `cross-correlation.md` first**: the master clock/slot/matching-key model
every correlation depends on.

## Subtree layout

Differs from `SKILL.md`'s layout: reference material is flat (no `reference/`),
and `procedures/` holds cross-artifact traces (the same procedure from every
source, join key named at each hop) in place of `troubleshooting/`.
`components.md` covers the Retina run-dir layout and `testbed.json`;
`ue-identity-map.md` the UE identifiers per source and how they chain.

## Resolve & scope

The dispatcher runs `scripts/correlate/resolve.py`, which classifies a whole run
directory spanning **≥2 RAN application components** and prints the components,
their artifacts, the `testbed.json` map, and the clock anchors, ending in a
`verdict:` line. **Bail if the verdict is not OK.**

**Scope** — this type composes the per-artifact subtrees it joins (`ocudu`,
`amari-ue`, `pcap`, `viavi`); load those *in addition* (`../<type>/query.md`,
`../<type>/investigate.md`, their `reference/`) when a correlation needs one
side's parsing detail. This is the one type permitted to reach into siblings.
