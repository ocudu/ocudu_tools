# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

import unittest

from parsers.log import unpaired

RELEASE = unpaired.PAIRINGS["release"]
ICS = unpaired.PAIRINGS["ics"]

LOG = """\
2026-07-27T15:45:01.000000 [CU-CP   ] [I] ue=0 c-rnti=0x4601: UE created
2026-07-27T15:45:01.000100 [CU-UP   ] [I] ue=0: UE created
2026-07-27T15:45:01.010000 [RRC     ] [I] ue=0 c-rnti=0x4601: Rx SRB1 DCCH UL rrcSetupComplete (120 B)
2026-07-27T15:45:01.010001 [RRC     ] [D] ue=0 c-rnti=0x4601: Containerized rrcSetupComplete: [
2026-07-27T15:45:01.050000 [CU-CP   ] [I] ue=0: "Initial Context Setup Routine" finished successfully
2026-07-27T15:45:02.000000 [CU-CP   ] [I] ue=0: "UE Removal Routine" finished successfully
2026-07-27T15:45:03.000000 [CU-CP   ] [I] ue=0 c-rnti=0x4602: UE created
2026-07-27T15:45:03.010000 [RRC     ] [I] ue=0 c-rnti=0x4602: DCCH UL rrcSetupComplete
2026-07-27T15:45:04.000000 [CU-CP   ] [I] ue=0 c-rnti=0x4603: UE created (RRC Resume)
2026-07-27T15:45:04.000100 [CU-UP   ] [I] ue=1: UE created
2026-07-27T15:45:04.010000 [RRC     ] [I] ue=0 c-rnti=0x4603: Rx SRB1 DCCH UL rrcSetupComplete (120 B)
2026-07-27T15:45:04.050000 [CU-CP   ] [I] ue=0: "Initial Context Setup Routine" finished successfully
2026-07-27T15:45:05.000000 [CU-CP   ] [I] ue=1 c-rnti=0x4604: UE created
2026-07-27T15:45:05.010000 [RRC     ] [I] ue=1 c-rnti=0x4604: Rx SRB1 DCCH UL rrcSetupComplete (120 B)
""".splitlines(keepends=True)


class UnpairedTest(unittest.TestCase):
    def test_release_pairs_per_creation_of_a_reused_index(self):
        # The first ue=0 is removed; the second is created again before removal; the third and ue=1 are cut off by
        # the log end. CU-UP UEs are not CU-CP ones.
        self.assertEqual(unpaired.unpaired(LOG, RELEASE), [
            ("2026-07-27T15:45:03.000000", "0"),
            ("2026-07-27T15:45:04.000000", "0"),
            ("2026-07-27T15:45:05.000000", "1"),
        ])

    def test_ics_pairs_per_rrc_setup(self):
        self.assertEqual(unpaired.unpaired(LOG, ICS), [
            ("2026-07-27T15:45:03.010000", "0"),
            ("2026-07-27T15:45:05.010000", "1"),
        ])

    def test_log_order(self):
        # ue=1 pending from before ue=0 is reused must come first.
        log = [
            "2026-07-27T15:45:01.000000 [CU-CP   ] [I] ue=1 c-rnti=0x4601: UE created\n",
            "2026-07-27T15:45:02.000000 [CU-CP   ] [I] ue=0 c-rnti=0x4602: UE created\n",
            "2026-07-27T15:45:03.000000 [CU-CP   ] [I] ue=0 c-rnti=0x4603: UE created\n",
        ]
        self.assertEqual([ts[17:19] for ts, _ in unpaired.unpaired(log, RELEASE)], ["01", "02", "03"])

    def test_no_start(self):
        self.assertEqual(unpaired.unpaired(LOG[4:6], RELEASE), [])


if __name__ == "__main__":
    unittest.main()
