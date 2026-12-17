# Troubleshooting: NGAP / AMF connection

The CU-CP failed to connect to the AMF or complete NG Setup, or the association
dropped. Nothing UE-related happens before it: rule it out first when a run does
nothing. Ladder: `../../common/procedures/ngap-setup.md`.

Where it shows: SCTP bind/connect under `SCTP-GW`, the N2 connection result under
`CU-CP` (the summary keys on it), the setup PDUs under `NGAP`. On stdout the
milestone is `N2: Connection to AMF on <ip>:<port> completed` followed by
`==== gNB started ===`.

## Candidate causes → distinguishing signal

| Cause | Signal |
|---|---|
| AMF unreachable, wrong address/port, AMF down | `SCTP-GW` connect failure (warning while retried, error when not; also on stdout) |
| TAC / PLMN / slice mismatch | NGAP `NGSetupFailure`; compare `cu_cp.amf.supported_tracking_areas` with the AMF config, cause IE in `ngap.pcap` |
| Slow or wedged AMF | SCTP up, no `NGSetupResponse` (summary anomaly) |
| Association dropped after setup | CU-CP reconnection / TNL retry lines |
| Not logged | `ngap_level` below info hides the NGAP section; check the YAML before concluding |

## Investigation

1. `ocudu_log_search.py gnb.log --layer SCTP-GW --max-lines 20`, then
   `--layer NGAP --max-lines 20`.
2. AMF endpoint: `cu_cp.amf` (`addrs`, `port`, `bind_addrs`) in the YAML
   (`../reference/config-format.md` § Field reference).
3. On NGSetupFailure, the cause IE: `ngap.pcap` (`pcap` type).
4. AMF side: a sibling `amarisoft-5gc-*` / `amarisoft-mme-*` component, if present.
