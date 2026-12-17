# viavi conventions

Facts particular to `viavi` artifacts (the VIAVI RU-simulator command log).

A VIAVI test produces a single artifact in two forms:

| File | Description |
|---|---|
| `YYMMDD_HHMMSS_Command_Log<NNN>.txt` | The command/event log — commands sent, `C:` responses, and the `I: CMPI` runtime event stream |
| `YYMMDD_HHMMSS_Command_Log<NNN>.zip` | A compressed copy of the **identical** `.txt` — not a distinct artifact |

The VIAVI tester emulates the RU, RF channel, NR UEs, and core; this log is the
control/observation channel for an OCUDU test, not an OCUDU app log. See
`reference/log-format.md` for the full grammar.

## Subtree layout

`troubleshooting/` holds the failure playbooks (random-access, ue-attach,
radio-link, throughput); `investigate.md` § symptom → playbook picks one.
random-access and ue-attach pair with an expected-sequence doc in `reference/`.

## Resolve & scope

The dispatcher runs `scripts/viavi/resolve.py`, which accepts the `.txt`, the
`.zip`, or a directory containing either, and resolves to the command-log file
(newest basename if several; a `.txt` is preferred over its identical `.zip`).
It confirms the file is non-empty and readable (a broken `.zip` bails) and
carries the VIAVI signature (`RSET` / `C: RSET 0x00 Ok` / `I: CMPI`, or for a
log cut before the RSET `I: TMAE 0x` / `C: PORT|CONNECT|ABOT 0x`, in the first
lines), then prints the path, format, size, and
a `verdict:` line.

**Scope** — a single command log already aggregates *all* simulated UEs (often
100+). Scope queries by `UE Id` early; the per-UE
cross-product over a multi-hour run is large.

## Efficiency rules (viavi)

- Size: up to hundreds of thousands of lines (655k lines / 55 MB seen).
- The file has **CRLF** endings and some **non-UTF-8 bytes** — always grep with
  `LC_ALL=C grep -a`; the helper scripts already strip CR and use
  `errors="replace"`.
- Read the `.zip` in place (the scripts do, via `zipfile`); don't extract a
  55 MB `.txt` to disk just to grep it.
- Records span several lines (untimestamped `Cell Info:` bodies, GETSTATS rows
  that repeat their header's timestamp); use `viavi_log_search.py` (block-aware)
  rather than line greps when you need whole records.
