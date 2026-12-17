# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from parsers.log import console, metrics_json, summary

LOG = """\
2026-07-27T15:44:57.314934 [GNB     ] [I] Built in RelWithDebInfo mode using commit 404c93d34d on branch main
2026-07-27T15:44:57.315000 [CONFIG  ] [D] gNB input configuration (all values):
log:
  all_level: info
2026-07-27T15:44:58.000000 [CU-CP   ] [I] Connection to AMF on 10.0.0.1:38412 was established
2026-07-27T15:44:58.100000 [NGAP    ] [I] Rx PDU: NGSetupResponse
2026-07-27T15:44:58.200000 [SCHED   ] [I] Cell creation idx=0, pci=1, plmn=00101
2026-07-27T15:45:00.000000 [SCHED   ] [I] [  10.1] Slot decisions pci=1 t=5us: prach(ra-rnti=0x10f)
2026-07-27T15:45:00.100000 [CU-CP   ] [I] ue=0 c-rnti=0x4601: UE created
2026-07-27T15:45:01.100000 [RRC     ] [I] ue=0 c-rnti=0x4601: Tx DL-DCCH rrcReconfiguration
2026-07-27T15:45:01.200000 [RRC     ] [I] ue=0 c-rnti=0x4601: Rx UL-DCCH rrcReconfigurationComplete
2026-07-27T15:45:01.300000 [CU-CP   ] [I] ue=0: "Initial Context Setup Routine" finished successfully
2026-07-27T15:45:01.400000 [CU-CP-E1] [I] Rx PDU: BearerContextSetupResponse
2026-07-27T15:45:02.000000 [MAC     ] [W] MAC UE creation (ue=0) took 2ms
2026-07-27T15:45:02.100000 [SCHED   ] [W] [  12.3] pci=1 rnti=0x4601: late HARQ
2026-07-27T15:45:02.200000 [PHY     ] [E] [  12.4] crc=KO
2026-07-27T15:45:03.000000 [METRICS ] Scheduler UE ue=0 pci=1 rnti=0x4601 metrics: dl_mcs=27
2026-07-27T15:45:04.000000 [CU-CP   ] [I] ue=0: "UE Removal Routine" finished successfully
2026-07-27T15:45:05.000000 [GNB     ] [I] Closing PCAP files...
2026-07-27T15:45:05.100000 [GNB     ] [I] Workers stopped successfully
""".splitlines(keepends=True)

STDOUT = """\
--== OCUDU gNB (commit 404c93d34d) ==--
Cell pci=1, bw=20 MHz, 1T1R, dl_arfcn=368500 (n3)
N2: Connection to AMF on 10.0.0.1:38412 completed
==== gNB started ===
          |--------------------DL---------------------|
 pci rnti | cqi  ri  mcs  brate   ok  nok  (%)  dl_bs |
   1 4601 |  15   1   27    10M  100    0   0%      0 |
   1 4601 |  15   1   27    12M  100    0   0%      0 |
Stopping...
"""


class SummaryTest(unittest.TestCase):
    def test_summarize(self):
        s = summary.summarize(LOG)
        self.assertEqual((s.build_commit, s.build_branch), ("404c93d34d", "main"))
        self.assertEqual((s.first_ts, s.last_ts), ("2026-07-27T15:44:57.314934", "2026-07-27T15:45:05.100000"))
        self.assertEqual((s.ng_setup, s.amf_connected_ts), ("success", "2026-07-27T15:44:58.000000"))
        self.assertEqual(s.cells_created, [("2026-07-27T15:44:58.200000", 1)])
        self.assertEqual(s.ue_creates, [("2026-07-27T15:45:00.100000", "0", "4601")])
        self.assertEqual((len(s.init_ctx_done), len(s.ue_releases)), (1, 1))
        self.assertEqual((s.rrc_reconfigs, s.prach_events, s.crc_fails, s.bearer_setups), (1, 1, 1, 1))
        self.assertEqual((s.benign_warning_count, [w[1] for w in s.warnings], [e[1] for e in s.errors]), (1, ["SCHED"], ["PHY"]))
        self.assertEqual((s.warning_count, s.error_count), (1, 1))
        # The lines kept are the first ones, the counts of all of them.
        many = summary.summarize([f"2026-07-27T15:45:02.{i:06d} [PHY     ] [E] [  12.4] crc=KO\n" for i in range(60)])
        self.assertEqual((len(many.errors), many.error_count), (summary.MAX_KEPT_LINES, 60))
        self.assertEqual((s.ues_seen, s.rntis_seen, s.pcis_seen), (["0"], ["4601"], [1]))
        self.assertEqual(len(s.rrc_msgs), 2)
        self.assertEqual((s.metrics_rows, s.clean_shutdown, s.shutdown_signal_ts), (1, True, "2026-07-27T15:45:05.000000"))

    def test_clean_shutdown(self):
        stop = "2026-10-18T21:03:50.540365 [GNB     ] [I] Stopping...\n"
        end = "(END)\n"
        later = "2026-10-18T21:04:00.000000 [GNB     ] [I] Built in Release mode using commit 52af368 on branch main\n"
        # The closing line of the file sink, of builds that log no workers stopped at warning.
        self.assertTrue(summary.summarize([stop, end]).clean_shutdown)
        # A crash or a hang during shutdown, and a later run appended after the closing line.
        self.assertFalse(summary.summarize([stop]).clean_shutdown)
        self.assertFalse(summary.summarize([stop, end, later]).clean_shutdown)
        # Older builds without the closing line.
        pcaps = "2026-09-29T21:04:56.240740 [GNB     ] [I] PCAP files successfully closed.\n"
        self.assertTrue(summary.summarize([pcaps]).clean_shutdown)

    def test_failures_and_lines_by_logger(self):
        log = [
            "2026-10-18T21:03:20.000000 [OFH     ] [W] Sector#0: missed incoming User-Plane PRACH messages\n",
            "2026-10-18T21:03:21.000000 [OFH     ] [W] Sector#0: late message\n",
            '2026-10-18T21:03:22.000000 [RRC     ] [W] ue=0 c-rnti=0x4601: "RRC Setup Procedure" timed out after 2000ms\n',
            '2026-10-18T21:03:23.000000 [DU-MNG  ] [I] ue=0 rnti=0x4601: RLF detected with cause "RLC max ReTxs reached"\n',
            '2026-10-18T21:03:24.000000 [DU-MNG  ] [I] ue=1 rnti=0x4602: RLF detected with cause "RLC max ReTxs reached"\n',
            "2026-10-18T21:03:25.000000 [RLC     ] [E] du=0 ue=0 DRB1 DL: Failed to enqueue buffer state update\n",
        ]
        s = summary.summarize(log)
        self.assertEqual(s.failures, {"rrc_setup_timeout": 1, "rlf": 2})
        self.assertEqual(s.first_failures["rlf"][:2], ("2026-10-18T21:03:23.000000", "DU-MNG"))
        self.assertEqual(s.warnings_by_logger, {"OFH": 2, "RRC": 1})
        self.assertEqual(s.first_warning_by_logger["OFH"][1], "Sector#0: missed incoming User-Plane PRACH messages")
        self.assertEqual(s.errors_by_logger, {"RLC": 1})

    def test_debug_levels(self):
        log = [
            # Slot events at debug, of a newer build with the pci in the header, and of an older one in the event.
            "2026-07-27T15:44:58.200000 [SCHED   ] [D] [  10.1] Processed slot events pci=2:\n",
            "- Cell creation: idx=0\n",
            "- PRACH: slot=9.19 preamble=1 ssb=0 ra-rnti=0x10b temp_crnti=0x4601 ta_cmd=0\n",
            "2024-04-22T16:03:42.381797 [SCHED   ] [D] [ 176.5] Processed slot events:\n",
            "- Cell creation: idx=1 pci=3\n",
            # Two preambles of one slot at info.
            "2026-07-27T15:45:00.000000 [SCHED   ] [I] [  10.1] Processed slot events pci=2: prach(ra-rnti=0x10f preamble=1 "
            "tc-rnti=0x4602), prach(ra-rnti=0x10f preamble=2 tc-rnti=0x4603)\n",
            # An RRC message at debug, and its JSON, which is no message of its own.
            "2026-07-27T15:45:01.100000 [RRC     ] [D] ue=0 c-rnti=0x4601: Tx SRB1 DCCH DL rrcReconfiguration (90 B)\n",
            "2026-07-27T15:45:01.100001 [RRC     ] [D] ue=0 c-rnti=0x4601: Containerized rrcReconfiguration: [\n",
            '  "rrcReconfiguration": {\n',
        ]
        s = summary.summarize(log)
        self.assertEqual((s.cells_created, s.pcis_seen), ([("2026-07-27T15:44:58.200000", 2), ("2024-04-22T16:03:42.381797", 3)], [2, 3]))
        self.assertEqual((s.prach_events, s.rrc_reconfigs, len(s.rrc_msgs)), (3, 1, 1))

    def test_handovers(self):
        log = [
            "2026-07-27T15:45:01.100000 [RRC     ] [I] ue=0 c-rnti=0x4601: Tx DL-DCCH rrcReconfiguration\n",
            "{\n",
            '  "reconfigurationWithSync": {\n',
            "}\n",
            "2026-07-27T15:45:01.200000 [NGAP    ] [I] Tx PDU ue=0: HandoverRequired\n",
            "2026-07-27T15:45:01.300000 [NGAP    ] [I] Rx PDU ue=1: HandoverRequest\n",
            "2026-07-27T15:45:01.400000 [NGAP    ] [I] Tx PDU ue=1: HandoverRequestAcknowledge\n",
            # One intra-CU handover, whose source side finishes at debug.
            '2026-07-27T15:45:02.000000 [CU-CP   ] [I] ue=2: "Intra CU Handover Target Routine" started...\n',
            '2026-07-27T15:45:02.100000 [CU-CP   ] [I] ue=2: "Intra CU Handover Target Routine" finished '
            "successfully\n",
            '2026-07-27T15:45:02.100001 [CU-CP   ] [D] ue=0: "Intra CU Handover Routine" finished successfully\n',
            # The target side of an NGAP handover.
            "2026-07-27T15:45:03.000000 [NGAP    ] [I] HandoverRequest - extracted target cell. plmn=00101, target "
            "cell_id=6576\n",
            "2026-07-27T15:45:03.100000 [NGAP    ] [I] Tx PDU: HandoverNotify\n",
            # A conditional intra-CU handover, which runs no Intra CU Handover Target Routine.
            "2026-07-27T15:45:04.000000 [CU-CP   ] [I] target_ue=4 source_ue=3: CHO inter-DU completion finalized\n",
        ]
        s = summary.summarize(log)
        self.assertEqual((s.ho_count, s.reconf_with_sync_count, s.ngap_handover_count), (3, 1, 2))

    def test_app(self):
        log = [
            "2026-09-29T21:31:50.592455 [CU      ] [I] Built in Release mode using commit cb9ca3f on branch master\n",
            "2026-09-29T21:31:50.898438 [CU      ] [I] ==== CU started ===\n",
        ]
        s = summary.summarize(log)
        self.assertEqual((s.app, s.build_commit), ("CU", "cb9ca3f"))
        du = summary.summarize(["2026-09-29T21:31:58.240299 [GNB     ] [I] ==== DU started ===\n"])
        self.assertEqual(du.app, "DU")
        # The CU-CP and CU-UP log them under their own logger, DU low under APP.
        for logger, app in (("CU-CP", "CU-CP"), ("CU-UP", "CU-UP"), ("APP", "DU low")):
            s = summary.summarize([
                f"2026-09-29T21:31:50.592455 [{logger:<8}] [I] Built in Release mode using commit cb9ca3f on branch m\n",
                f"2026-09-29T21:31:50.898438 [{logger:<8}] [I] ==== {app} started ===\n",
            ])
            self.assertEqual((s.app, s.build_commit, s.loggers), (app, "cb9ca3f", [logger]))

    def test_console(self):
        c = console.summarize(STDOUT.splitlines(keepends=True))
        self.assertEqual(c.banner_commit, "404c93d34d")
        self.assertEqual(c.cells, ["Cell pci=1, bw=20 MHz, 1T1R, dl_arfcn=368500 (n3)"])
        self.assertEqual((c.amf_connected, c.started, c.stopped, c.metrics_rows), (True, True, True, 2))
        du = console.summarize(["", "--== OCUDU DU (commit 1a2b3c4d) ==--", "", "==== DU started ==="])
        self.assertEqual((du.banner_commit, du.started), ("1a2b3c4d", True))

    def test_metrics_json(self):
        records = [
            {"cells": [{"cell_metrics": {"late_dl_harqs": 1, "msg3_nof_ok": 2, "max_latency": 40, "failed_dl_pdcch": 1,
                                         "failed_common_ul_pdcch": 2},
                        "ue_list": [{"dl_brate": 1e6, "ul_brate": 2e5}], "event_list": [{"event_type": "ue_create"}]}]},
            # Of a build before June 2026.
            {"cells": [{"cell_metrics": {"late_dl_harqs": 2, "msg3_nof_nok": 1, "max_latency": 30, "nof_failed_pdcch_allocs": 4},
                        "ue_list": [{"dl_brate": 3e6, "ul_brate": None}]}]},
        ]
        r = metrics_json.rollup(records)
        self.assertEqual((r.records, r.late_dl_harqs, r.msg3_ok, r.msg3_nok, r.max_latency_us), (2, 3, 2, 1, 40))
        self.assertEqual((r.peak_dl_brate, r.peak_ul_brate, dict(r.event_counts)), (3e6, 2e5, {"ue_create": 1}))
        # Common search spaces are part of the DL and UL counts.
        self.assertEqual((r.failed_pdcch, r.cell_records), (1 + 4, 2))
        # Records of another format, e.g. of srsRAN, have no cell metrics to roll up.
        self.assertEqual(metrics_json.rollup([{"cell_metrics": {}, "ue_container": []}]).cell_records, 0)
        # Nor those of an Amarisoft UE, whose cells are a dict, nor records that are not objects.
        other = metrics_json.rollup([{"message": "stats", "cells": {"0": {"dl_bitrate": 0}}}, "stats", 3, {"cells": ["0"]}])
        self.assertEqual((other.records, other.cell_records), (4, 0))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "metrics.json"
            path.write_text(json.dumps(records))
            self.assertEqual(metrics_json.load_records(path), records)
            # A run killed while writing leaves the array unclosed, its complete lines still read.
            path.write_text("[\n" + ",\n".join(json.dumps(r) for r in records) + ",\n{\"cells\": [")
            self.assertEqual(metrics_json.load_records(path), records)

    def test_metrics_json_rows(self):
        records = [
            {"du": {}, "timestamp": "2026-06-29T14:10:10.000"},
            {"cells": [{"cell_metrics": {"max_latency": 43, "pci": 1},
                        "ue_list": [{"pucch_snr_db": 13.4, "rnti": 17921, "ue": 0, "pci": 1}, "x"]}, 3],
             "timestamp": "2026-06-29T14:10:11.028"},
            # Without a valid timestamp.
            {"cells": [{"cell_metrics": {"pci": 1}}], "timestamp": "never"},
            {"cells": [{"cell_metrics": {"pci": 1}}]},
        ]
        rows = list(metrics_json.rows(records))
        self.assertEqual([(i, r["layer"]) for i, r in rows], [(1, "sched"), (1, "sched_ue")])
        ue = rows[1][1]
        self.assertEqual(ue["timestamp"], datetime(2026, 6, 29, 14, 10, 11, 28000))
        self.assertEqual(ue["rnti"], "0x4601")
        # Context fields first, as in the METRICS lines.
        self.assertEqual(list(ue)[2:5], ["ue", "pci", "rnti"])
        self.assertEqual([r["layer"] for _, r in metrics_json.rows(records, ["sched_ue"])], ["sched_ue"])
        self.assertEqual([metrics_json.unit("sched_ue", f) for f in ("ta_ns", "pucch_snr_db", "avg_crc_delay",
                                                                     "ul_brate", "ul_nof_ok")],
                         ["ns", "dB", "ms", "bps", None])
        self.assertEqual((metrics_json.unit("sched", "max_latency"), metrics_json.unit("sched", "avg_prach_delay")),
                         ("us", "slots"))

    def test_metrics_json_rrc_reestablishments(self):
        def cu_cp(*attempts):
            return {"cu-cp": {"rrcs": {"du": [{"rrc_connection_reestablishment":
                                               {"attempted_rrc_connection_reestablishments": a}} for a in attempts]}}}

        self.assertIsNone(metrics_json.rrc_reestablishments([{"cells": []}, "x"]))
        # Counted since the CU-CP started, so the highest total, not the sum over records.
        self.assertEqual(metrics_json.rrc_reestablishments([cu_cp(0), cu_cp(1, 1), cu_cp(1, 1), {"cells": []}]), 2)
