# Troubleshooting: handover / reestablishment failure

A handover or RRC reestablishment did not go as expected. For the expected
handover and reestablishment sequences, see `../reference/handover.md`.

## Investigation checklist

First check `log_options` in `amarisoft_ue.cfg`: at `all.level=warn` (Retina)
`ue.log` holds no PHY/RRC/NAS info records, so the greps below return nothing.
Use the `metrics.json` counters (summary script) and the gNB side instead.

### HO: expected but not seen

Greps: `../reference/handover.md` § Grep for handovers, § Grep for reestablishments.

1. Check if HO was supposed to happen (config has multiple cells, or intra-RU HO test).
2. Count all reconfigurations vs. those with sync (`../reference/handover.md`
   § Distinguishing HO from bearer-only reconfiguration); if counts differ, some
   were bearer-only.
3. Check if RLF occurred instead of clean HO: reestablishment requests or a
   `crc=FAIL` spike.

### HO: seen but UE lost connectivity (CBR loss spike)

1. Find the exact HO timestamp (`reconfigurationWithSync {` grep).
2. Check reconfiguration complete was sent (expected: ~10–30 ms later on target cell):
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/amari-ue/ue_log_search.py ue.log \
     --layer RRC --pattern "reconfiguration complete" --after <HO-time>
   ```
3. Check PRACH on target cell (CFRA/CBRA RA needed for HO):
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/amari-ue/ue_log_search.py ue.log \
     --layer PHY --pattern "PRACH:" --after <HO-time>
   ```
4. Many PRACH lines on the target cell → RA failure there. CFRA still sends a
   preamble, so no PRACH line at all means either the log level hides PHY
   records or the HO was RACH-less; check the gNB log for the target-cell RA.

### Reestablishment: rejected or looping

1. Find the reestablishment request and response (`[RRC] .* RRC reestablishment` grep).
2. If followed by `RRC setup` (not `RRC reestablishment`) → gNB rejected,
   forcing full re-attach. Likely the UE's context was released on the gNB side.
3. If no response at all → gNB did not respond; check gNB logs.
