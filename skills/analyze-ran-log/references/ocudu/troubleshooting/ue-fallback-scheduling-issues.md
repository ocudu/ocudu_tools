# Troubleshooting: UE starvation in fallback

UEs in fallback (post-RA, before their dedicated config is confirmed) whose
SRB0 / SRB1 / ConRes traffic drains too slowly or not at all. Surface symptoms:
SCHED warning that `ra-ContentionResolutionTimer` expired before the ConRes CE
was scheduled; RRC setup or reestablishment procedure timeouts; a MAC-created UE
that never gets a Msg4 / RRC Setup grant; `conres_timer_expired > 0` in metrics.

Root question: **why did `ue_fallback_scheduler` not get this UE's grant out in
time?** It owns DL SRB0/SRB1 and the ConRes CE, and UL SRB1, for fallback UEs,
on the RA / common search space (`ra_search_space_id`, typically `ss_id=1`) with
DCI 1_0 on TC-RNTI or C-RNTI. It applies to attach, reestablishment and
F1AP-created UEs alike.

Boundary: Msg4 **never emitted** → here; emitted but unanswered →
`ue-attach-failure.md`.

## The symptom layer is usually not the bottleneck

The failure shows on DL (no Msg4), but the fallback DL search space is often
**idle** while the UE starves: the block is elsewhere (the UL ACK resource, the
attempt budget, a state gate). Measure utilization first.

## Code invariants

`lib/scheduler/ue_scheduling/ue_fallback_scheduler.cpp`; constants are re-tuned,
verify at the run's build (`../source-code.md`):

- **Run order per slot**: DL new-tx ConRes-only → DL retx → UL → SRB0 → SRB1. One
  attempt counter (`max_dl_sched_attempts`, ~22) spans all of them; when hit,
  `stop_dl_scheduling` aborts the rest of DL for the slot. Its own comment: only
  ~1 fallback UE allocated per TDD period is guaranteed.
- **Fallback runs before the dedicated scheduler**, but only for the current DL
  slot's grid. The HARQ-ACK PUCCH / PUSCH lands on a **future** UL slot that
  dedicated grants already filled in earlier slots: per-slot order loses that
  cross-slot race.
- **ConRes/Msg4 ACK needs a fully-UL slot**: common PUCCH
  (`alloc_common_harq_ack`) is accepted only where `is_fully_ul_enabled`; a TDD
  special slot's UL symbols do not count.
- **Fallback k1 is capped** to `[min_k1 .. 7]` (`dci_1_0_k1_values`); dedicated k1
  is not, so dedicated ACKs reach and pre-fill the same UL slots from further back.
- **Timer**: `ra-ContentionResolutionTimer` (`ra_con_res_timer`, subframes) runs
  from `msg3_rx_slot`; on expiry `handle_conres_expiry` deactivates the UE.

## Candidate causes → distinguishing signal

| Cause | Signal |
|---|---|
| **UL ACK-slot funneling**: UL-scarce TDD plus a high `min_k1`/`min_k2` puts all HARQ-ACK/PUSCH on one slot position; its PUCCH (incl. the band-edge common PUCCH) depletes | Fallback SS idle while the DL grid has room; PUCCH/PUSCH concentrated on one slot position mod period; special-slot UL unused; no fallback grants on DL positions whose `[min_k1..7]` window reaches no full-UL slot |
| **Bursty RA**: many UEs on one PRACH occasion exceed ~1 fallback UE per period | Several UEs with the same Msg3 rx slot; ConRes expiries in bursts aligned to those slots |
| **Attempt budget exhausted** by failed ConRes / retx allocations | Non-trivial fallback DL retx (`newtx=false` on the RA SS); ~1 success per slot then nothing |
| **DL common PDCCH/PDSCH contention** | `failed_common_dl_pdcch > 0` (if 0, not this cause); DL grid full on fallback slots |
| **ConRes / C-RNTI CE never pending** (state gate: F1AP-created vs UL-CCCH UE; C-RNTI CE vs UE ConRes id CE) | UE in no RA-SS DL grant and no ConRes attempt; check the pcell ConRes state, `is_con_res_id_pending` |

## Investigation

Needs the SCHED `Slot decisions` lines (`mac_level` info or debug). Their entry
format differs by level and build: at info, compact entries on the header line
(`DL: ... ss_id= ... k1= ... newtx=`); at debug, one entry per continuation line,
`ss_id` on the DL PDCCH line and `k1` on the PDSCH line. The OCUDU tree at the
run's build documents it (`../source-code.md` § How to navigate). With
schedtrace, grants carry the same data in a stable format (`../query.md`).

1. **Utilization**: DL grants per search space (both forms),
   `grep -oE "DL(: | PDCCH: )[^,]*ss_id=[0-9]+" gnb.log | grep -oE "ss_id=[0-9]+" | sort | uniq -c`.
   DL room with sparse fallback grants ⇒ not DL contention.
2. **DL common PDCCH, retx**: `failed_common_dl_pdcch` in METRICS; fallback retx
   on the RA SS (`newtx=false`, or `rv`≠0 / `nrtx`>0 on the PDSCH entry).
3. **UL funneling, the decisive histograms**: PUCCHs per slot position mod the
   TDD period, and fallback DL grants per (slot position, k1); handles both
   forms. Set `PERIOD` (`dl_ul_tx_period`) and `RA_SS`:
   ```bash
   python3 - gnb.log <<'PY'
   import re,sys
   from collections import Counter
   PERIOD=5; RA_SS='1'
   pucch=Counter(); pos_k1=Counter(); pos=-1; ss=None
   for ln in open(sys.argv[1],errors='replace'):
       if 'Slot decisions' in ln:
           p=re.search(r'\[\s*\d+\.(\d+)\]',ln); pos=int(p.group(1))%PERIOD if p else -1
           m=re.search(r'(\d+) PUCCHs?\b',ln); pucch[pos]+=int(m.group(1)) if m else 0
           for g in re.findall(rf'DL: [^,]*ss_id={RA_SS}\b[^,]*',ln):
               k=re.search(r'k1=(\d+)',g); pos_k1[(pos,k.group(1) if k else '?')]+=1
       elif ln[:1].isdigit(): pos=-1
       elif pos>=0 and 'DL PDCCH' in ln:
           m=re.search(r'ss_id=(\d+)',ln); ss=m.group(1) if m else None
       elif pos>=0 and 'PDSCH' in ln and ss==RA_SS:
           k=re.search(r'k1=(\d+)',ln); pos_k1[(pos,k.group(1) if k else '?')]+=1; ss=None
   print("PUCCHs by slot-pos mod period:", dict(sorted(pucch.items())))
   print("fallback DL grants by (slot-pos, k1):", dict(sorted(pos_k1.items())))
   PY
   ```
   With `tdd_ul_dl_cfg` (`dl_ul_tx_period`, `nof_dl_slots`, `nof_ul_slots`,
   symbols) and the `min_k1`/`min_k2` in effect: a DL position `p` can host a
   fallback ConRes only if some `k1 ∈ [min_k1..7]` makes `(p+k1) mod period` a
   fully-UL slot.
4. **Dedicated k1 spread**: k1 counts of dedicated-SS grants; k1 well past 7
   means dedicated ACKs pre-book the sparse UL slots.
5. **Burstiness**: Msg3 rx slots per UE (the ConRes-expiry warning, or the Msg3
   grant's slot plus `msg3_delay`); several UEs per slot expiring together ⇒
   arrival rate vs throughput.

## Mitigation directions (report, don't apply)

- Lower `min_k1`/`min_k2`: nearer UL opportunities (special-slot UL symbols for
  short formats) un-funnel the UL slot and unlock DL positions.
- Widen UL (TDD ratio, `nof_ul_slots`) or the common PUCCH pool.
- Scheduler code: a UL allocation failure should not consume the DL attempt
  budget or abort the ConRes pass; prioritise ConRes over other UEs' retx/SRB1.

UE side (`amari-ue` type) confirms the UE sent Msg3 and listened for Msg4.
