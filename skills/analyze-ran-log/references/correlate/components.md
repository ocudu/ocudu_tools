# Components & routing

How a Retina `test_gnb[...]` directory is laid out, which analyze-ran-log type
analyses each artifact, and how `testbed.json` maps components to the network.

## Directory layout

```
test_gnb[<params>]/
├── testbed.json            # component -> address:port (a Python repr, NOT JSON)
├── test.html               # Retina result summary
├── ocudu-gnb-1-1/          # (or split: ocudu-cu-cp-*, ocudu-cu-up-*, ocudu-du-*)
│   ├── agent-log-*.log      # Retina agent log (SUT lifecycle, SIGTERM/SIGKILL)
│   └── YYYY-MM-DD_HH-MM-SS/  # the run subdir (occasionally artifacts are flat)
│       ├── gnb.log  stdout.log  ocudu_gnb.yml  metrics.json  ps_info_gnb.txt
│       └── rlc.pcap  ngap.pcap  f1ap.pcap  e1ap.pcap  mac.pcap   # whichever enabled; names: ../pcap/reference/pcap-format.md
├── amarisoft-ue-1/ … amarisoft-ue-N/
│   └── YYYY-MM-DD_HH-MM-SS/ {ue.log, stdout.log, amarisoft_ue.cfg, metrics.json}
└── amarisoft-mme-1/          # (older runs: amarisoft-5gc-1[-1]/YYYY-MM-DD_HH-MM-SS/)
    ├── mme/YYYY-MM-DD_HH-MM-SS/ {mme.log or stdout_mme.log, amarisoft_mme.cfg, metrics.json}
    └── ims/
```

`scripts/correlate/resolve.py` resolves all of this (latest run subdir per
component, flat fallback, artifact list, clock anchors).

## Routing

Component dir → type: `SKILL.md` § Resolve & classify. All OCUDU app logs share
the same log format, so `ocudu` handles `gnb.log`, `du.log`, `cu*.log` alike.

## testbed.json

A **Python `repr`** of an OrderedDict of `NodeInfo(address=..., port=...)` — not
valid JSON, so it cannot be `json.load`ed. `utils.parse_testbed()` extracts
`component -> {address, port}` by regex. Use it to:
- map a component name to its container IP (e.g. which UE simulator IP appears in
  a pcap's GTP-U / SCTP endpoints);
- confirm which gNB a UE/5GC was wired to in multi-gNB tests.

Multi-UE tests list every UE (`amarisoft-ue-1 … -64`) on one IP with incrementing
ports — they are virtual UEs inside one `lteue` process.
`scripts/correlate/resolve.py` collapses them to a range line.
