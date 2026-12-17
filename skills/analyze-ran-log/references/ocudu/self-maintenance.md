# ocudu memory routing

Loaded during self-maintenance (see `../self-maintenance.md` § Step 2), not during
analysis: where a new `ocudu` learning goes. Match the surrounding format; no dates.

App-log lines (`gnb.log`, `du.log`, `cu*.log`) drift across OCUDU versions, so a
learning that is a literal match on them goes into `scripts/ocudu/*.py` with a
test; the docs take the structure, the gotcha or the distinguishing signal,
naming the layer or procedure. stdout is stable and may be quoted.

- log structure (line layout, layer tag, identifier, level-dependent form, end of
  file), a stdout marker, or a `metrics.json` / METRICS trap →
  `reference/log-format.md`
- UCI outcome semantics (ACK/NACK/DTX, SR, CSI, detection status) → `reference/uci.md`
- YAML field or quirk → `reference/config-format.md`
- a failure's candidate cause and its distinguishing signal →
  `troubleshooting/<name>.md`; a new symptom-reachable playbook also gets a row in
  `investigate.md` § symptom → playbook
- how OCUDU shows a procedure that is non-obvious (which side logs it, which level
  hides it) → the procedure's `troubleshooting/` doc, or `reference/handover.md`;
  the abstract ladder → `../common/procedures/<name>.md`
- a new `scripts/ocudu/<name>.py` → `overview.md` / `query.md` and the doc that uses it
- OCUDU source tree (location, permission, navigation) → `source-code.md`
- a script bug → `scripts/ocudu/*.py`
