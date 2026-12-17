# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

import unittest

from parsers.schedtrace import enums, harq, timeline

from .test_harq import RNTI, SPF, WRAP, ack, crc, pdcch, pdsch, pucch, pusch, slot

TC_RNTI = 0x4602
OTHER = 0x4700


def rar(tc_rnti=TC_RNTI):
    return {"rnti": 0x10B, "grants": [{"temp_crnti": tc_rnti, "rapid": 7, "ta": 4, "time_resource_assignment": 2,
                                       "mcs": 0, "grant_type": 0}]}


def sr(rnti=RNTI):
    return {"type": "SrEvent", "slot_rx": 0, "ue_idx": 1, "rnti": rnti}


def run(events, rntis=(RNTI,)):
    return list(timeline.entries(events, SPF, rntis))


def kinds(entries):
    return [(e.kind, e.dir, e.rnti) for e in entries]


class EnumsTest(unittest.TestCase):
    def test_names(self):
        self.assertEqual(enums.aggregation_level(2), 4)
        self.assertIsNone(enums.aggregation_level(5))
        self.assertEqual(enums.dci_type(enums.C_RNTI_F1_1, "DL"), "c-rnti 1_1")
        self.assertEqual(enums.dci_type(enums.C_RNTI_F0_0, "UL"), "c-rnti 0_0")
        self.assertEqual(enums.dci_type(9, "UL"), "dci_type 9")
        self.assertEqual(enums.crc_status(1), "Ko")
        self.assertEqual(enums.crc_status("Ok"), "Ok")
        self.assertEqual(enums.harq_ack_status(2), "Dtx")
        self.assertEqual(enums.harq_ack_status(7), "Status7")


class TimelineTest(unittest.TestCase):
    def test_event_order_and_outcomes(self):
        entries = run([
            slot(100, [sr()], ul_pdcchs=[pdcch(harq_id=1, ndi=False, dci_type=enums.C_RNTI_F0_0)],
                 dl_pdcchs=[pdcch()], ue_pdschs=[pdsch(k1=4)]),
            slot(104, [ack(104, status="Nack")], puschs=[pusch(k2=4)], pucchs=[pucch()]),
            slot(108, [crc(104, status=1)]),
        ])
        self.assertEqual(kinds(entries), [
            (timeline.SR, "UL", "0x4601"), (harq.PDCCH, "DL", "0x4601"), (harq.PDCCH, "UL", "0x4601"),
            (harq.PDSCH, "DL", "0x4601"), (harq.HARQ_ACK, "DL", "0x4601"), (harq.PUSCH, "UL", "0x4601"),
            (harq.PUCCH, "UL", "0x4601"), (harq.CRC, "UL", "0x4601")])
        pdcch_dl, pdcch_ul, grant_dl, grant_ul = entries[1], entries[2], entries[3], entries[5]
        self.assertEqual((pdcch_dl.params["dci"], pdcch_dl.params["al"]), ("c-rnti 1_1", 4))
        self.assertEqual(pdcch_ul.params["dci"], "c-rnti 0_0")
        self.assertEqual((grant_dl.params["dci"], grant_dl.params["ss"], grant_dl.params["ack"]), ("c-rnti 1_1", 2, "Nack"))
        self.assertEqual({k: grant_ul.params[k] for k in ("dci", "ss", "mcs", "ndi", "crc")},
                         {"dci": "c-rnti 0_0", "ss": 2, "mcs": 20, "ndi": False, "crc": "Ko"})
        # The quality of the CRC, as on its row.
        crc_row = entries[7]
        self.assertEqual({k: grant_ul.params[k] for k in ("snr", "rsrp_dbfs", "ta")},
                         {k: crc_row.params[k] for k in ("snr", "rsrp_dbfs", "ta")})
        self.assertEqual((grant_ul.params["snr"], grant_ul.params["rsrp_dbfs"]), (20.5, None))
        self.assertAlmostEqual(grant_ul.params["ta"], 16 * timeline.TC_S)
        self.assertEqual(entries[7].params["slot_rx"], "5.4")

    def test_outcomes_across_sfn_wrap(self):
        last = WRAP - 2
        entries = run([slot(last, dl_pdcchs=[pdcch()], ue_pdschs=[pdsch(k1=4)]), slot(last + 4, [ack(last + 4)])])
        self.assertEqual(entries[1].params["ack"], "Ack")

    def test_rnti_filter_ta_and_rar(self):
        entries = run([
            slot(100, ue_pdschs=[{**pdsch(), "ta_cmds": [{"tag_id": 0, "ta_cmd": 33}]}, pdsch(rnti=OTHER)],
                 rar_pdschs=[rar()]),
            slot(104, ul_pdcchs=[pdcch(rnti=TC_RNTI, dci_type=enums.TC_RNTI_F0_0)],
                 puschs=[{**pusch(rnti=TC_RNTI), "ue_index": 8192}, pusch(rnti=OTHER)]),
            slot(108, [crc(104, rnti=TC_RNTI)], dl_pdcchs=[pdcch(rnti=TC_RNTI)]),
        ])
        self.assertEqual(kinds(entries), [
            (timeline.RAR, "DL", "0x4602"), (harq.PDSCH, "DL", "0x4601"), (timeline.TA, "DL", "0x4601"),
            (harq.PDCCH, "UL", "0x4602"), (harq.PUSCH, "UL", "0x4602")])
        self.assertEqual(entries[0].params, {"ra_rnti": "0x010b", "rapid": 7, "ta": 4, "mcs": 0, "tdra": 2})
        self.assertEqual(entries[2].params, {"ta_cmd": 33, "tag": 0})
        self.assertEqual((entries[4].params["msg3"], entries[4].params["crc"]), (True, "untraced"))

    def test_transitions(self):
        entries = run([
            slot(100, ul_pdcchs=[pdcch(dci_type=enums.C_RNTI_F0_1)]),
            slot(101, [sr()], ul_pdcchs=[pdcch(harq_id=1, ndi=False, dci_type=enums.C_RNTI_F0_1)]),
            slot(102, dl_pdcchs=[pdcch()]),
            slot(103, ul_pdcchs=[{**pdcch(dci_type=enums.C_RNTI_F0_0), "ss_id": 1}]),
            slot(104, ul_pdcchs=[{**pdcch(dci_type=enums.C_RNTI_F0_0), "ss_id": 1, "aggr_lvl": 3}]),
            slot(105, ul_pdcchs=[{**pdcch(dci_type=enums.C_RNTI_F0_0), "ss_id": 1, "aggr_lvl": 3}]),
        ])
        kept = list(timeline.transitions(entries))
        self.assertEqual([(e.kind, e.dir, e.slot_tx) for e in kept], [
            (harq.PDCCH, "UL", 100), (timeline.SR, "UL", 101), (harq.PDCCH, "DL", 102), (harq.PDCCH, "UL", 103),
            (harq.PDCCH, "UL", 104)])
        self.assertEqual((kept[3].params["dci"], kept[4].params["al"]), ("c-rnti 0_0", 8))


if __name__ == "__main__":
    unittest.main()
