# Updating this skill (references & scripts)

Load this **only** when an analysis session has actually surfaced something to
persist — a generalisable learning, or a doc/script that is wrong or stale. For
ordinary analysis it is not needed.

## Scope (hard limits)

- A maintenance edit may touch this skill's `SKILL.md`, `scripts/resolve.py`,
  the `references/<type>/` and `scripts/<type>/` trees (`ocudu`, `amari-ue`,
  `pcap`, `viavi`, `correlate`), the shared `references/common/` subtree, the
  shared `references/*.md` (the `mode-*.md` playbooks, `ci-retrieval.md`, this
  file), and their unit tests in the repo's `tests/`.
- `scripts/_lib/parsers` links to the repo's `tools/parsers/parsers`: a parser
  fix goes there, following the README in the repo's `tools/parsers/`.
- Two co-edits outside the skill: a change under `skills/` also bumps
  `CI_BOX_VERSION` in the repo's `tools/ci_box/ci/version.yml` (the ci-box image
  ships the skills), and a change to § Layering updates the repo's
  `scripts/check_skill_links.py` in the same change.
- Everything else in the repo and the user's project stays as it is.
- Leave edits as working-tree diffs for the user to review: no `git add`,
  `commit` or `push`.

## Step 1 — decide whether it belongs here at all

Before editing, classify what you learned:

0. **Is it worth persisting?** Only a script fix or feature, a gotcha or
   non-obvious semantics, or an efficiency rule. Skip what the agent derives
   cheaply from the log, the OCUDU source or the specs. The OCUDU app logs
   (`gnb.log`, `du.log`, `cu*.log`) change across versions: literal matching goes into a script with a test, where
   breakage is visible; a doc names the layer or procedure instead of quoting the
   line, unless the line is stable and essential. Stable or structured artifacts
   (OCUDU stdout and yml config, Amarisoft, VIAVI, pcaps, schedtrace) may be quoted.
1. **Is it general, or just this run's verdict?** Only write reusable guidance —
   *candidate causes and how to attribute them*, mechanisms, and the observable
   log signal to measure each. Do **not** write the conclusion from the specific
   log under analysis (e.g. "X dominated", "the bottleneck was Y here"). Frame it
   as "this latency/behaviour can come from A/B/C — check signal Z to tell which".
   Never persist the run's verdict or run-specific findings.
2. **Does it hold on OCUDU `origin/dev`?** The skill follows `origin/dev`, not
   the branch a run was built from. Before persisting a log string, config
   option, constant, event name or behaviour read from the source, check it there
   (`git -C <ocudu> fetch origin dev`, then
   `git -C <ocudu> grep -n -F '<string>' origin/dev -- lib apps include`); the
   working tree may sit on a feature branch. Something only on an unmerged branch
   stays in a temp script or note (e.g. under `/tmp`) until it is merged. General
   knowledge about a mechanism can still be written here, phrased against
   signals observable on `origin/dev`.
3. **Is it operator/preference knowledge** (how the user likes to work, a
   workflow correction)? That goes to the project auto-memory under
   `~/.claude/projects/<project-key>/memory/`, **not** here.
4. **Is it run-specific data?** RNTIs, UE-IDs, AMF UE NGAP IDs, frame/slot
   numbers, timestamps, PCIs, KPIs, per-run narratives — **never** persist these.
   Code-derived constants (fixed slot windows, timeout values, message names) are
   fine because they generalise.

If item 0 or 1 fails, or item 3 or 4 applies, do not edit the skill.

## Step 2 — where it goes

- **Single-artifact learning** → the routing table in
  `references/<type>/self-maintenance.md` names the exact file and section.
  Observation-surface detail (a tshark filter, a UE marker, how a gNB layer
  shows a procedure) stays in the type subtree even if it observes a shared
  procedure. Within a type, the
  three activity slots take: a summary-script field or summary-block row →
  `overview.md`; a search flag or question→command row → `query.md`; a
  symptom→playbook dispatch row or a type-specific check → `investigate.md`.
- **Artifact-agnostic learning** (protocol/procedure *semantics* shared across
  types, an identifier definition, a 3GPP spec pointer, a FAPI message) →
  `references/common/` (`protocols/<proto>.md`, `procedures/<name>.md`,
  `identifiers.md`, `spec-map.md`, `fapi.md`). If a per-type doc restates it, thin
  that doc to link here.
- **Cross-artifact learning** (clock/slot alignment, identifier joining, a
  multi-source procedure trace) → `references/correlate/`
  (`cross-correlation.md`, `ue-identity-map.md`, or `correlate/procedures/*.md`);
  a correlation-script fix → `scripts/correlate/`.
- **Script bug/feature** → the matching `scripts/<type>/*.py`; classification
  of an input → `scripts/resolve.py`; a parsing bug shared with `tools/viz` →
  `tools/parsers/parsers/`.
- **Playbook / session-conduct learning** — how to run an activity *regardless of
  artifact type*: a loop refinement, a reporting-format change, a conduct rule
  (confidence wording, when to ask), an escalation path →
  `references/mode-{overview,query,investigate}.md`. If it only holds for one
  type, it belongs in that type's activity slot instead.
- **CI retrieval learning** (fetching a job, parsing the job log, the artifact
  layout) → `references/ci-retrieval.md`.

### Layering — the dependency direction is one-way

What `common/` holds versus the type subtrees: `common/README.md`.

The subtrees form layers; a doc may link **down** (to a more general layer) but
not up, except per-type → `correlate/` for a step that needs another source:

```
common/            (base: artifact-agnostic semantics, spec, FAPI, identifiers)
   ▲
per-type subtrees  (ocudu / pcap / amari-ue / viavi — observation of common)
   ▲
correlate/         (composes per-type observations)
   ▲
mode-*.md          (generic playbooks, parametric over <kind>)
```

(`ci-retrieval.md` is operational, not knowledge — it sits outside this stack.)

- A `references/common/` doc must **not** reference `ocudu` / `pcap` / `amari-ue`
  / `viavi` / `correlate` (no `../../<type>/…` or `../correlate/…` paths). It may
  *name* an artifact kind descriptively (e.g. a "where seen" column: "pcap `f1ap`
  (11)", "gNB log (SCHED)") — that is not a folder link. Keep it self-contained;
  link only to sibling `common/` docs.
- A per-type doc **may** link into `common/` (this is how an observation cites
  its semantics/ladder) and into `correlate/` (docs and scripts) for a step that
  needs another source, but not into a sibling per-type subtree.
- `correlate/` may link into both `common/` and the per-type subtrees it joins.
- A `mode-*.md` playbook may link **down** to anything. Per-type docs it names
  *parametrically* (`references/<kind>/investigate.md`, not a hard-coded type);
  the single fixed targets `references/correlate/` and
  `references/ocudu/source-code.md` it may name directly. Nothing links **up**
  to a `mode-*.md`: a type subtree must never reference a playbook, because the
  playbook is what loaded it.

When adding to `common/`, the observation mapping lives on the artifact side: the
per-type doc links up to the common ladder, not the other way round.

## Step 3 — apply (confirm flow)

For every edit:

1. Propose the **path + section + exact diff**.
2. Confirm via `AskUserQuestion` (**Apply** / **Edit wording** / **Skip**) — unless
   the user has already explicitly told you to make the change.
3. Apply on approval.
4. For a `.py` change, from the repo root run the skill's tests,
   `python3 -m unittest discover -s tests -p "test_*.py"`, plus
   `python3 -m unittest discover -s tools/parsers/tests -t tools/parsers` for a
   parser change. Add a test for the fixed behaviour, and re-run the script on
   the input when practical.
5. Report what changed.

## Maintenance trigger

On "reorganize <type> knowledge" (e.g. "reorganize pcap knowledge"): re-read all
of `references/<type>/`, dedupe, fix stale tshark/grep syntax and dead pointers,
and report a one-paragraph summary — each edit under the confirm flow above.

On "reorganize the mode playbooks": re-read `references/mode-*.md` and
`ci-retrieval.md`, dedupe against the per-type activity slots (generic mechanics
belong in the playbook, type-specific detail in the slot — drift between them is
the failure mode this split exists to prevent), fix dead pointers, and report the
same way.
