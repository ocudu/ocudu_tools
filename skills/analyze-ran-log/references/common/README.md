# common — artifact-agnostic reference

Protocol/procedure **semantics** and standards material that hold regardless of
which artifact you are looking at. The F1AP message set, the UE-attach message
ladder, and the UE identifier model are the same facts whether observed in a gNB
log, a UE log, or a pcap — only the *observation surface* differs. This subtree
carries that shared layer so the per-type subtrees don't each restate it.

The three axes, and where each lives:

| Axis | Question | Where |
|---|---|---|
| **Semantics** | What *should* happen, per the standard? | **`common/`** (here) |
| **Observation** | How does it *look* in this artifact? | the per-type subtree of the artifact kind |
| **Alignment** | How do I line up several artifacts' observations? | the cross-source correlation subtree |

**How to use it:** `resolve.py` never selects `common/` — it is loaded *in
addition* to a type subtree (or the correlation subtree) when you need the protocol/procedure
meaning behind an observation, an identifier definition, a 3GPP clause, or a FAPI
message. A per-type doc points here for the shared semantics and keeps only its
own log-line / tshark / UE-marker detail.

MAC-NR and RLC-NR have no cross-artifact duplication to lift, so they live only
in the pcap subtree as pcap dissection.
