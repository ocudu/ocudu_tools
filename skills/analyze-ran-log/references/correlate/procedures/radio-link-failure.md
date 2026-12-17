# Radio link failure (cross-artifact triage)

When a UE drops or reestablishes, the central question is **which side failed**:
did the UE stop transmitting (DTX), did the channel degrade, or did the gNB fail
to decode a transmission the UE actually sent? Only cross-correlation answers
this — `gnb.log` alone cannot tell a UE DTX from a gNB decode miss.

## Step 1 — locate the failure window

Get the RNTI and the approximate time from the symptom (or from
`ocudu` flagging a reestablishment). Some builds print an explicit RLF marker —
check for it first, it names the trigger directly:

```text
[MAC     ] [I] ue=N: RLF detected. Cause: <N> consecutive undecoded CSIs
[DU-MNG  ] [W] ue=N rnti=0x<RNTI>: RLF detected with cause "MAC max consecutive undecoded CSIs reached". Timer of 1000 msec to release UE started...
```

(there is an equivalent UL-HARQ-KO cause line too — grep `RLF detected` broadly,
don't assume the wording). If no such line is present (older builds may not log
it), fall back to inferring the failure from the reestablishment it triggers:
the UE logs `CCCH UL rrcReestablishmentRequest` and the gNB logs
`"RRC Reestablishment Procedure" for old c-rnti=0x<RNTI> ... started`. Either
way, note **which** consecutive-failure counter tripped — UL HARQ KOs
(`max_consecutive_kos`, PUSCH) and consecutive undecoded CSI reports (PUCCH
format 2) are two distinct RLF triggers with different implications: a HARQ-KO
RLF means the UE's UL PUSCH stopped landing; an undecoded-CSI RLF means the
gNB stopped receiving *any* PUCCH format-2 report from the UE at all — which is
also what you'll see if the UE never completed RRC connection in the first
place (e.g. it never got the DL message that would have told it to keep
transmitting) rather than a mid-call radio drop. Don't conflate the two just
because both end in "RLF".

## Step 2 — classify the UL failure across sources

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/correlate/correlate_radio.py <run-dir> --kind pusch --rnti 0x<RNTI>
```

Read the status of the slots leading into the failure:

| `correlate_radio` status | Meaning | Verdict |
|---|---|---|
| `rx-ok`, then no more UE TX | UE stopped transmitting cleanly (went idle / released elsewhere) | `clean-stop` |
| `rx-ko/ue-silent` (gNB `crc=KO sinr=inf`, no UE TX) | UE sent nothing: lost DL (no grant decoded), or UE RLF first | `DTX` |
| `rx-ko/ue-tx` (gNB `crc=KO`, UE did transmit), sinr falling | real TX lost on a degrading channel | `channel-degradation` |
| `rx-ko/ue-tx`, sinr steady | gNB could not decode a real TX: decode / ZMQ-sample misalignment | `gNB-decode-miss` |
| `rx-ko/ue-missing` (gNB `crc=KO`, finite sinr, no UE TX matched) | suspect the join first (ref-date, truncated `ue.log`); if it holds, the UE sent nothing | `DTX` |
| `gnb-missing` (UE TX, no gNB event) | gNB PHY never saw the transmission: scheduling / RU / fronthaul | `gNB-decode-miss` |

This `rx-ko/ue-tx` vs `rx-ko/ue-silent` split is the key cross-source verdict.

## Step 3 — if DTX, look at the DL toward the UE

A UE goes silent when it stops receiving DL grants (PDCCH). Delegate to
`amari-ue` to inspect the UE's PDCCH decoding around the window
(e.g. spurious search-space / `ss_id` mismatches in ZMQ), and to
`ocudu` for the DL scheduling the gNB believed it sent. Correlate
PDCCH/PDSCH on `(SFN.slot, RNTI)`:
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/correlate/correlate_radio.py <run-dir> --kind pdcch --rnti 0x<RNTI>
```

## Step 4 — reestablishment outcome

If the UE reestablished, use `ue_table.py <run-dir> --where rnti=<old RNTI> --traces`
to see whether the gNB kept the UE (context transferred: same `ran_ngap`/`amf_ngap`,
new `cu_ue` and C-RNTI, one trace) or the UE fell back to a new attach (a new
trace). After a HO, also follow `handover-end-to-end.md`.

## What to report

Fill the playbook's Diagnosis block — don't invent a second
format. This trace supplies its **What failed** and **Key evidence** content:

- the failure window as `rnti 0x<RNTI>, slots <a>..<b>, ~<ts>`;
- the UL verdict from the Verdict column of the status table above, with the rows,
  the sinr trend, and whether a UE TX was present as its evidence;
- whether anything was scheduled toward the UE on DL (PDCCH/PDSCH present,
  `ss_id` anomaly);
- which side failed, in NR terms — this is the **Root cause** line, and it is
  `confirmed` only once a status row actually pins the side.
