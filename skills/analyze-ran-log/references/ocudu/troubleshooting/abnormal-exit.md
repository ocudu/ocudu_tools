# Troubleshooting: abnormal exit

Clean exit = the log's closing `(END)` line; `Clean shutdown: no` in the summary
means it is missing. Shutdown signals and their traps:
`../reference/log-format.md` § End of file.

## Candidate causes → distinguishing signal

| Cause | Signal |
|---|---|
| Crash (SIGSEGV, abort) during the run | No shutdown start line; last line truncated or an `[APP] [E]` emergency flush |
| Crash or hang during shutdown | Shutdown started, no `(END)`; the last stage lines name where it stopped |
| External SIGKILL | Same shape as a crash: no shutdown handler ran |
| OOM kill | Host `dmesg` / journal; `ps_info_gnb.txt` RSS near the host limit |
| Retina timeout | `agent-log-*.log` (component dir, one level up) shows SIGTERM sent and no exit, then SIGKILL |

## Investigation

1. `tail -n 30 gnb.log`: how it ended.
2. Errors before the end: `ocudu_log_search.py gnb.log --level E --max-lines 20`.
3. Retina's SUT lifecycle: `tail -n 40 ../agent-log-*.log`.
4. `head -n 5 ps_info_gnb.txt`: CPU and RSS at snapshot time.
5. Shutdown stage reached: search the layer stop lines after the shutdown start
   (`--after <its time> --max-lines 40`). Only a stage whose start is logged and
   whose end is missing is stuck; stages below info log nothing.
6. If the host keeps core dumps, point the user at them (`coredumpctl list`).

Scheduler latency wedging before a crash shows in the METRICS periods
(`throughput-degradation.md`).
