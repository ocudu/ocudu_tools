# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

"""UE procedures of an OCUDU log that start and do not finish: CU-CP UEs never removed, RRC setups without Initial
Context Setup.

The CU-CP reuses a UE index soon after its UE is removed, so a start is paired with the first finish of its index
before the index starts again.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from .preamble import TIMESTAMP_PATTERN

# RRCSetupComplete of a UE, as RRC logs it at info or debug, not its JSON entry at debug.
RRC_SETUP_COMPLETE_RE = re.compile(
    r"\[RRC\s*\] \[[ID]\] ue=(\d+) c-rnti=0x\w+: (?:Rx (?:SRB\d+ )?)?DCCH UL rrcSetupComplete\b")
ICS_DONE_RE = re.compile(r"\[CU-CP\s*\] \[[ID]\] ue=(\d+): \"Initial Context Setup Routine\" finished successfully")
# CU-CP only: the CU-UP logs "UE created" too, with indexes of its own.
_CU_CP_UE_CREATED_RE = re.compile(r"\[CU-CP\s*\] \[I\] ue=(\d+) c-rnti=0x\w+: UE created\b")
_UE_REMOVED_RE = re.compile(r"\[CU-CP\s*\] \[I\] ue=(\d+): \"UE Removal Routine\" finished successfully")
_TIMESTAMP_RE = re.compile(TIMESTAMP_PATTERN)


@dataclass(frozen=True)
class Pairing:
    """Start and finish lines of a UE procedure, each with the UE index as group 1."""

    start: re.Pattern
    finish: re.Pattern
    # Texts that every start or finish line holds, which skip the regexes on the other lines.
    start_text: str
    finish_text: str


PAIRINGS = {
    # CU-CP UEs created and never removed.
    "release": Pairing(_CU_CP_UE_CREATED_RE, _UE_REMOVED_RE, ": UE created", '"UE Removal Routine"'),
    # RRC setups without Initial Context Setup. Handover, reestablishment and resume UEs run none.
    "ics": Pairing(RRC_SETUP_COMPLETE_RE, ICS_DONE_RE, "rrcSetupComplete", '"Initial Context Setup Routine"'),
}


def unpaired(lines: Iterable[str], pairing: Pairing) -> list[tuple[str, str]]:
    """(timestamp, UE index) of each start of a log without a finish of its index before the index starts again or
    the log ends, in log order.
    """
    # Unfinished start of each index, as (line number, timestamp).
    pending: dict[str, tuple[int, str]] = {}
    found: list[tuple[int, str, str]] = []
    for line_no, line in enumerate(lines):
        if pairing.start_text in line and (m := pairing.start.search(line)):
            ue = m.group(1)
            if ue in pending:
                found.append((*pending[ue], ue))
            ts = tm.group(0) if (tm := _TIMESTAMP_RE.match(line)) else "?"
            pending[ue] = (line_no, ts)
        elif pairing.finish_text in line and (m := pairing.finish.search(line)):
            pending.pop(m.group(1), None)
    found += [(*start, ue) for ue, start in pending.items()]
    found.sort()
    return [(ts, ue) for _, ts, ue in found]
