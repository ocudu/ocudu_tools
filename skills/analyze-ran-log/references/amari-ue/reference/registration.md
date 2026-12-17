# Registration procedure

UE-log observation surface. The artifact-agnostic attach ladder is
`../../common/procedures/ue-attach.md`. For diagnosing a *failed* registration,
see `../troubleshooting/registration.md`.

Needs `all.level` info or debug in `log_options`; at `warn` (Retina) none of
these records are logged.

## Expected sequence (single UE, initial attach)

```
[NAS]   -  0001 New state : 5GMM-NULL   CM-IDLE
[PROD]  -  - SIM-Event: power_on
[PHY]   DL - 00 - - PSS: n_id_cell=N              ← cell search
[RRC]   DL f000 00 BCCH-BCH-NR: MIB
[RRC]   DL f000 00 BCCH-NR: SIB1
   ↓ (stdout: "Cell 0: SIB found")
[RRC]   DL 0001 00 BCCH-NR: SIB1
[NAS]   UL 0001 5GMM: Registration request
[NAS]   -  0001 New state : 5GMM-REGISTERED-INITIATED   CM-IDLE
[RRC]   UL 0001 00 CCCH-NR: RRC setup request
[PHY]   UL 0001 00 - 32.19 PRACH: ...            ← random access (may repeat)
[RRC]   DL 0001 00 CCCH-NR: RRC setup
[NAS]   -  0001 New state : 5GMM-REGISTERED-INITIATED   CM-CONNECTED
[RRC]   UL 0001 00 DCCH-NR: RRC setup complete
[NAS]   DL 0001 5GMM: Authentication request / UL Authentication response
[NAS]   DL 0001 5GMM: Security mode command / UL Security mode complete
[RRC]   DL 0001 00 DCCH-NR: Security mode command
[RRC]   UL 0001 00 DCCH-NR: Security mode complete
[RRC]   DL 0001 00 DCCH-NR: UE capability enquiry / UL UE capability information
[NAS]   DL 0001 5GMM: Registration accept
[NAS]   -  0001 New state : 5GMM-REGISTERED   CM-CONNECTED   ← attached
[NAS]   UL 0001 5GMM: Registration complete
```

NAS messages travel inside RRC `DL/UL information transfer` records. The PDU
session (`RRC reconfiguration`) follows: `data-session.md`.

## Expected sequence (deregistration)

```
[PROD]  -  - SIM-Event: deregister          ← or power_off
[NAS]   -  0001 New state : 5GMM-DEREGISTERED-INITIATED   CM-CONNECTED
[NAS]   UL 0001 5GMM: Deregistration request
[RRC]   DL 0001 00 DCCH-NR: RRC release
[NAS]   DL 0001 5GMM: Deregistration accept
[NAS]   -  0001 New state : 5GMM-DEREGISTERED   CM-CONNECTED
[NAS]   -  0001 New state : 5GMM-NULL   CM-IDLE
[PROD]  -  - SIM-Event: quit
# Ended on ...
```
