# Cross-protocol identifiers

The identifier model (assigning node, scope, HO and reestablishment stability) is
`../../../common/identifiers.md`. tshark fields per protocol are in `ngap.md`,
`f1ap.md`, `e1ap.md`, `mac.md`, `rlc.md`.

Per-protocol UE lists:

- `f1ap_ue_ids.py <f1ap.pcap>` — F1AP UEs (cu_ue_f1ap_id, du_ue_f1ap_ids, C-RNTIs)
- `ngap_ue_ids.py <ngap.pcap>` — NGAP UEs (ran_ue_ngap_id, amf_ue_ngap_id)
- `e1ap_ue_ids.py <e1ap.pcap>` — E1AP UEs (e1_cp_ue_id, e1_up_ue_id)

Joining them across protocols and the time base: `../cross-pcap-correlation.md`.
