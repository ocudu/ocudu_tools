# UE-lifecycle latency profiling

For *how long UE creation / reconfiguration / removal takes* (per stage and
end to end).

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ocudu/ocudu_ue_proc_latency.py <gnb.log> [proc-filter-substr]
```

The filter matches in any case (`sched` keeps `Sched UE Config`); with no match it lists the procedures of the log.

**Prerequisite: L2 log levels.** The DU/MAC `proc="..."` traces it keys on log
only with `du_level` and `mac_level` (which also gates SCHED) at info or debug.
At `warning` the tool prints `no DU UE procedure in the log`: a config artifact,
not a fast run; check the summary's log levels first. The same makes a
monolithic gNB log look CU-only when only `rrc`/`cu` are at info. At info,
`MAC UE Creation`, `MAC UE Reconfiguration`, `MAC UE Removal` and
`Sched UE Config` log only their done stage (`no latency`; their starts need
`mac_level: debug`); `UE Create`, `UE Configuration` and `UE Delete` have
latencies at info.

Reports per-stage and total latency (n, mean, p50, p90, p99, max) of every UE
procedure instance, grouped into creation, configuration and removal.

The tool keys on DU/MAC `proc="..."` stage markers, so it degrades gracefully:
builds with only start/finish lines give the total, builds with granular stages
the breakdown; a transition with no logged stages has no row. Instances are
keyed per `(ue, procedure)` and reopened on each start, so `ue=` reuse and
repeated reconfigurations count separately. Racing stages (MAC UL/DL context
creation) are measured from the MAC start, the commit from `max(UL, DL)`.

Compare builds on mean and tail (§ Reading the shapes). The stage registry
(`PROCEDURES`, `TRANSITIONS`) is in `parsers.log.procedures` (`tools/parsers/`),
outside this skill: propose changes to the user.

## Attributing UE-lifecycle latency

Where a stage's time may come from. Check the signals rather than assume executor
queueing; verify code references at the run's build.

### UE removal — candidate contributors

- **Scheduler removal deferral.** The scheduler can intentionally hold a UE
  before freeing it: `ue_repository::schedule_ue_rem` sets
  `rem_slot = last_sl_tx + get_max_slot_ul_alloc_delay(ntn_cs_koffset) + 1`, and
  `slot_indication` frees the UE only once `sl_tx >= rem_slot` **and**
  `is_ue_ready_for_removal` (all DL/UL HARQs empty) — to avoid PUCCH collisions
  with CSI/SR PDUs already in the resource grid and to let HARQs drain. To
  measure it, the scheduler logs the actual free as SCHED
  `ue=N rnti=…: UE has been successfully removed.` (gated by `mac_level`); its gap
  from the removal-procedure start is the deferral, separate from any
  control-executor resume after it.
- **RRC-Release guard.** The `ran_resource_release_timeout` → MAC
  `min_removal_delay` guard is applied only when the F1AP `UE Context Release`
  carries an RRC container; without one the F1AP `Started → Initiate UE release`
  gap is instead `srb_flush_grace_period`. Check which path applies before
  attributing that gap.
- **Cross-executor hops.** The DL/UL MAC `remove_ue` steps hop between control
  and cell/UL executors and can queue under bursts.
- **Often negligible** (confirm with a direct measurement rather than assuming):
  `deallocate_ue_buffers`, `ue_mng.remove_ue`, the control-executor resume after
  scheduler completion.

### Creation — candidate contributors

Per-stage MAC context creation involves cross-executor handshakes that are
slot-quantized; the post-context scheduler-commit steps tend to carry the tail
under concurrency. A small median with a large, UE-count-dependent tail points to
queue contention rather than a single slow operation.

### Reading the shapes

- Flat, low-variance stage (mean ≈ p50 ≈ p99) ⇒ a fixed timer/deferral.
- Large mean-vs-p50 gap that grows with UE count ⇒ burst / executor-queue
  contention.
- To split a stage that bundles a hop + a synchronous op, add a direct
  `steady_clock` measurement around the op (log the elapsed µs) rather than
  inferring from the stage delta.
