---
name: analyze-ran-log
description: >
  Analyze, summarize, query, or root-cause RAN test artifacts — a single
  log/config/capture or a whole OCUDU/Retina run directory — and serve as the
  format and procedure reference for each. Covers OCUDU gnb/du/cu/cu_cp/cu_up
  (`gnb.log`, `ocudu_*.yml`, `metrics.json`), Amarisoft UE (`ue.log`,
  `amarisoft_ue.cfg`), VIAVI RU-simulator command logs, NGAP/F1AP/E1AP/MAC-NR/
  RLC-NR pcaps, and cross-artifact correlation (clock/slot alignment,
  UE-identity joining, PRACH/PUSCH sent-vs-received). Triggers:
  "analyze/summarize this run", "why did this test fail", "what went wrong with
  X", "did the UE's PRACH reach the gNB", "correlate the UE and gNB logs", a
  `test_gnb[...]` / `ocudu-*` / `amarisoft-*` directory, a GitLab CI job URL, or
  a format question with no artifact in hand ("what does <log line> mean", "how
  does OCUDU log a handover").
version: 0.3.0
user-invocable: true
allowed-tools: Bash(python3 *analyze-ran-log/scripts*), Bash(python3 -m zipfile *), Bash(python3 -m unittest *), Bash(mkdir:*), Bash(LC_ALL=C grep:*), Bash(grep:*), Bash(git log:*), Bash(git show:*), Bash(git diff:*), Bash(git status:*), Bash(git rev-parse:*), Bash(glab api *jobs/*), Bash(curl -fsSL:*), Bash(ls:*), Bash(file:*), Bash(stat:*), Bash(wc:*), Bash(head:*), Bash(tail:*), Bash(sed -n:*), Bash(awk:*), Bash(sort:*), Bash(uniq:*), Bash(comm:*), Bash(capinfos:*), Bash(tshark:*), Bash(realpath:*), Bash(sha256sum:*), Bash(cat:*), Skill, AskUserQuestion, Edit(**/analyze-ran-log/**), Write(**/analyze-ran-log/**), Edit(//**/analyze-ran-log/**), Write(//**/analyze-ran-log/**)
---

# Analyze a RAN log / capture / run

Makes RAN log analysis efficient (scripts first, size limits, caching) and
records the gotchas and points of confusion of each artifact. Not a catalogue of
log lines.

| Type | Artifacts | Subtree |
|---|---|---|
| `pcap` | `*.pcap`/`*.pcapng` Upper-PDU captures (NGAP/F1AP/E1AP/MAC-NR/RLC-NR), usually five siblings per run | `references/pcap/`, `scripts/pcap/` |
| `ocudu` | OCUDU `gnb`/`du`/`cu`/`cu_cp`/`cu_up`: `gnb.log`, `stdout*.log`, `ocudu_gnb.yml`, `metrics.json` | `references/ocudu/`, `scripts/ocudu/` |
| `amari-ue` | Amarisoft UE simulator: `ue.log`, `stdout.log`, `amarisoft_ue.cfg` | `references/amari-ue/`, `scripts/amari-ue/` |
| `viavi` | VIAVI RU-simulator (TM500) command/event log: `*_Command_Log*.txt` (or `.zip`) | `references/viavi/`, `scripts/viavi/` |
| `correlate` | Several artifacts of one run lined up: clock/slot alignment, UE-identity joining, sent-vs-received | `references/correlate/`, `scripts/correlate/` |

`references/common/` holds what *should* happen (procedure ladders, protocol
message sets, UE identifiers, spec map, FAPI); the type subtrees hold how it
*looks* in each artifact.

Each type subtree has `conventions.md` (scoping and size facts, read it before
working on that type), `overview.md` / `query.md` / `investigate.md` (the
type-specific part of each activity), `reference/` (formats and expected
sequences) and `troubleshooting/` (symptom-first failure playbooks). Read what
the task needs; single-artifact work rarely needs a sibling type's subtree.

## Getting started

- **GitLab CI job URL:** fetch it per `references/ci-retrieval.md`, then treat it
  as a local run.
- **Artifact or directory:** resolve it (below), then pick a playbook:
  - `references/mode-overview.md` — what happened in this run (also the default
    for a bare path with no question).
  - `references/mode-query.md` — a concrete question ("how many handovers",
    "did the UE's PRACH reach the gNB").
  - `references/mode-investigate.md` — why something failed.

  They compose: an overview can turn into an investigation that reuses the
  script output already in context or spilled to the cache dir.
- **No artifact, a knowledge question:** answer "what should happen" from
  `references/common/`, and "how does it look here" from the matching type's
  `reference/`. Vocabulary overlaps across types (`crc=KO` on the gNB vs
  `crc=FAIL` on the UE), so when the question doesn't say which side, answer
  from `common/` and name the per-type difference.

## Resolve & classify

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/resolve.py <artifact-or-dir>
```

Classifies the input (`pcap` / `ocudu` / `amari-ue` / `viavi`, or `correlate`
for a run dir spanning ≥2 RAN components), runs that type's resolve/preflight,
and prints the inventory and a `verdict:` line. A non-OK verdict means the
artifacts are unusable as given; report why instead of analysing. When nothing
matches, ask the user what the input is.

A Retina `test_gnb[...]` directory typically contains:

| Component dir | Artifacts | Type |
|---|---|---|
| `ocudu-gnb-*` / `ocudu-du-*` / `ocudu-cu-*` / `ocudu-cu-cp-*` / `ocudu-cu-up-*` / `ocudu-odu-*` / `ocudu-ocu-*` | `gnb.log`/`du.log`/`cu*.log`, `stdout*.log`, `ocudu_*.yml`, `metrics.json` | `ocudu` |
| (the same dirs) | `*.pcap` (`ngap`/`f1ap`/`e1ap`/`mac`/`rlc`) | `pcap` |
| `amarisoft-ue-*` | `ue.log`, `stdout.log`, `amarisoft_ue.cfg` | `amari-ue` |
| VIAVI tester output | `*_Command_Log*.txt`/`.zip` | `viavi` |
| `amarisoft-mme-*` / `amarisoft-5gc-*` | `<ts>/` or `mme/<ts>/`: `mme.log`, `stdout_mme.log`, `amarisoft_mme.cfg` | no type yet: light-touch greps only (`[NAS]` Registration/Service/PDU session/Deregistration, `[NGAP]`, `[GTPC]`, `[E]`), capped at 200 lines |
| (each component dir) | `agent-log-*.log`: Retina agent, SUT lifecycle | read directly |
| (top level) | `testbed.json`, `test.html` | read directly |

## Other sources

- **`spec-explorer` skill:** canonical 3GPP text when a finding depends on
  expected behaviour (procedure sequence, IE meaning, timer).
- **OCUDU source:** when behaviour depends on the implementation.
  `references/ocudu/source-code.md` covers finding a checkout that matches the
  run's build and the permission model for reading or changing it.

## Efficiency rules

`references/<type>/conventions.md` adds per-type facts.

- Raw `gnb.log` / `ue.log` / VIAVI logs run to hundreds of thousands of lines and
  pcaps to huge frame dumps; reading one into context exhausts it. Use the
  per-type summary/search scripts or targeted greps.
- Cap grep / `tshark -T fields` output at ~200 lines; spill larger results to
  `<cache-dir>/<type>-<purpose>-<sha>.{txt,tsv}` and report the path.
- The scripts in `scripts/<type>/` encode parsing quirks hand-written greps miss
  and print compact summaries; they are the first tool for anything they cover.
  Running them from this skill needs no permission prompt.
- Session cache dir (`<cache-dir>` in these docs): the scratchpad directory the
  harness names, so one investigation's files stay together; with none named,
  `${CLAUDE_CODE_TMPDIR:-/tmp}/claude-skills-${CLAUDE_CODE_SESSION_ID}/`. Give
  each file a type prefix (`pcap-`, `ocudu-`, `amari-`, `viavi-`,
  `correlate-`). Pass `--cache-dir <cache-dir>` to the scripts that read pcaps;
  the `pcap` ones print each extraction as `cache: <path>` on stderr. The other
  scripts print to stdout only, so spill their output to `<cache-dir>` yourself
  when it is large. Post-filter an existing output instead of re-running the
  script on the same input.
- Commands under `references/` start with the skill-directory variable, which
  the shell does not define: replace it with the directory of the resolve
  command above.
- Before comparing wall-clocks across sources: `references/correlate/cross-correlation.md` § Clocks.
- Literal strings of the OCUDU app logs (`gnb.log`, `du.log`, `cu*.log`) in
  these docs are hints that drift across OCUDU versions. When one does not
  match, grep looser (layer tag, procedure name, identifier) or check the source
  at the run's build (`references/ocudu/source-code.md`); a missing marker does
  not prove the event did not happen.
- In multi-UE runs, scope by UE identifier (`ue=N`, `c-rnti=0xNNNN`, UE-id,
  `--rnti`) early; the cross-product over UEs is large.

## Self-maintenance

When a session surfaces a generalisable learning or a wrong/stale doc or
script, or the user asks to "reorganize <type> knowledge" / "reorganize the
mode playbooks", load `references/self-maintenance.md`. It sets which files
such an edit may touch; leave every edit as a working-tree diff for the user
to review. Edits to the OCUDU source follow `references/ocudu/source-code.md`.
