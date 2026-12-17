# Investigation mode (playbook)

Goal: find why the run failed and attribute it to the right layer, procedure and
side (UE TX vs gNB decode vs CN), at the confidence the evidence supports. The
per-type specifics (which identifier names a UE, which symptom maps to which
troubleshooting playbook) live in `references/<kind>/investigate.md`.

## Confidence

A cause is **confirmed** only once a check has pinned it: a correlation that
shows which side failed, a spec/source lookup, a reproduced signal. Everything
else is a **hypothesis**, stated with the check that would settle it ("leading
hypothesis: X; confirm with `<check>`"). A single suggestive signal is a lead.
A claim resting on 3GPP behaviour is confirmed only once the clause has been
read through the `spec-explorer` skill and is cited (spec, section, quoted
wording); from memory it stays a hypothesis, above all in an issue, MR or report.
The user acts on the diagnosis, so overstated confidence sends them down the
wrong fix.

## Starting points

- State the symptom: which run/artifact, which UE and by which identifier,
  expected vs observed, and the approximate time/slot window.
- Run the type's summary script if it hasn't run for this input
  (`references/<kind>/overview.md` names it); its anomalies are the first leads.
- When the run has siblings (a CI job's runs of the same test family with other
  parameters), summarise every run first, in one call where the summary script
  takes the job directory, and diff the failing run against a passing one at
  the same procedure stage. A signal the passing runs share is context, not the
  cause; where they diverge (how far the signal goes, whether it recovers) is
  the lead.
- When the question is "how often" or "does it always happen", tabulate the
  failing job together with the other jobs the issue or the CI history names,
  one row per run (the several-jobs table of `references/ci-retrieval.md`).
  Count the signal per test parameter before attributing it to one.
- With several components, align clocks first per
  `references/correlate/overview.md`; a misalignment invalidates every later
  correlation.
- `references/<kind>/investigate.md` maps symptoms to `troubleshooting/*.md`
  playbooks, most specific first. Prefer a row whose failure marker you can
  point at in the log over one that only describes the outcome. Each playbook
  cites the expected sequence (its `reference/` sibling or the `common/` ladder).
- With no matching row: find the last successful event before the symptom and
  the first divergent one after it; the gap is the hypothesis space.

## Working the problem

Keep a short list of live hypotheses, each with the check that would
discriminate it, and drop one as soon as a check refutes it. When checks stop
discriminating, or the symptom points across an interface, widen:

- a sibling artifact of another kind shows the other side of the interface (a UE
  log: MIB/SIB decode, PRACH TX, the UE RRC/NAS state; a pcap: the full
  F1AP/E1AP/NGAP bodies): load its `references/<kind>/` subtree;
- with ≥2 components, `references/correlate/investigate.md` traces a procedure
  across sources, which is what attributes a failure to the right side;
- `spec-explorer` gives the expected 3GPP behaviour, and the OCUDU source
  (`references/ocudu/source-code.md`) the implemented one.

Carry on until there is a diagnosis. Stop and ask the user only when:

- confirming a hypothesis needs an OCUDU source change (a unit test, a temporary
  log line): the source tree is read-only until the user authorizes it,
  `references/ocudu/source-code.md` § Modifying the source;
- the scope is ambiguous in a way the artifacts can't settle (which UE, which
  test of a CI job);
- the artifacts can't take it further and the next step needs something only
  the user has (a re-run, another capture, context about the setup).

When the investigation runs long, give a one-line status at each real finding
(what, where, which hypothesis it moved) so the user can redirect.

## Diagnosis

```
## Diagnosis

- **What worked:** <procedures/sources that were consistent>
- **What failed:** <source, layer/protocol, timestamp or slot/frame, the evidence>
- **Root cause (confirmed | hypothesis):** <one paragraph in NR/5G terms, naming
  the specific message / counter / config knob, and at the whole-run altitude the
  failing side. For a hypothesis, the check that would confirm it>
- **Key evidence:** <confirmed findings only>
  - `<source> <timestamp|slot|frame#> <excerpt>` — <why it matters>
  - <the correlation row that pinned which side failed, if cross-artifact>
- **Open leads:** <unconfirmed hypotheses, each with its check>
- **Suggested next steps:** <config knob, deep-dive, spec/source check, re-run
  variant, sibling artifact to correlate>
```

Example of a side attribution: "gNB PUSCH `crc=KO` while the UE logged the
transmission → the UE did send; the issue is gNB-side decode / ZMQ alignment, not
UE DTX". No single artifact type can reach that conclusion.
