# Loading the OCUDU source tree

These docs cover what the logs show and their traps. The source at the run's
build is the authority on exact log strings, field meanings, threading and why a
procedure or metric works the way it does.

## When

- A doc's quoted log string does not match the log (strings drift across
  versions).
- The meaning of a `gnb.log` field, METRICS field or `metrics.json` key is in doubt.
- Behaviour depends on the implementation (a scheduler rule, a timer, a
  procedure order).

## Where — preference order

If `$ANALYZE_RAN_LOG_OCUDU_PATH` is set, use that checkout. Otherwise:

1. **In-project**: a submodule or cloned directory in the current project
   (`.gitmodules`, an `ocudu` directory). Already permissioned.
2. **Elsewhere under `$HOME`**: ask the user which path, and confirm, before
   relying on it.
3. **Public `https://gitlab.com/ocudu/ocudu`**: with the user's permission,
   shallow-clone into the session cache dir.

Once resolved, offer to persist the path as `ANALYZE_RAN_LOG_OCUDU_PATH` in the
project settings (`.claude/settings.json` `env`).

## Match the build

The build line at the top of the log names the commit and branch: check out, or
verify against, that revision. Switching revisions is destructive: if the
checkout is not in-project, or has pending changes, ask first; if the user
declines, use a temporary worktree at that revision or skip the source analysis.
An in-project checkout with a clean tree can be switched without asking.

Analysis reads the run's build; an edit to this skill checks against
`origin/dev` instead (`../self-maintenance.md` § Step 1).

## How to navigate

Start at the subsystem directory's `README.md`, which indexes the `.md` docs
beside it. Some subsystems document their log output in-tree (e.g.
the scheduler's `log_reference` doc in `lib/scheduler/`: `SCHED` lines by level, field meanings): at the
run's build it beats any string quoted here. Without docs, read the headers and
source, or the `spec-explorer` skill for 3GPP behaviour (`../common/spec-map.md`).
To find where a log line comes from, grep the source for its fixed words.

## Modifying the source

Reading is the default. When confirming a hypothesis needs a change (a unit test,
a temporary log line), the first time in a session ask the user, offering:

1. **Edit the `$ANALYZE_RAN_LOG_OCUDU_PATH` checkout in place.**
2. **A throwaway git worktree** at the matching build revision.
3. **No authorization**: reason from the read-only source, or leave the
   hypothesis unconfirmed.

The choice holds for the session; without it the tree stays read-only.
