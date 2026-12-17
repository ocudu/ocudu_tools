# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

"""Names of the coded fields of schedtrace events. The schemas hold DCI types, aggregation levels and RAR grant types as
plain integers, the values of the OCUDU types they are cast from, so the decoder gives them as codes; it names the
HARQ-ACK and CRC statuses, which events built by hand may still hold as codes.
"""

from __future__ import annotations

# DlPdcch.dci_type values, dci_dl_rnti_config_type of OCUDU; all but C_RNTI_F1_1 are DCI format 1_0.
SI_F1_0, RA_F1_0, C_RNTI_F1_0, TC_RNTI_F1_0, P_RNTI_F1_0, C_RNTI_F1_1 = range(6)
# UlPdcch.dci_type values, dci_ul_rnti_config_type of OCUDU.
TC_RNTI_F0_0, C_RNTI_F0_0, C_RNTI_F0_1, CS_RNTI_F0_1 = range(4)
DL_DCI_TYPES = ("si-rnti 1_0", "ra-rnti 1_0", "c-rnti 1_0", "tc-rnti 1_0", "p-rnti 1_0", "c-rnti 1_1")
UL_DCI_TYPES = ("tc-rnti 0_0", "c-rnti 0_0", "c-rnti 0_1", "cs-rnti 0_1")
# Highest DlPdcch.aggr_lvl and UlPdcch.aggr_lvl, aggregation_level of OCUDU: the index of aggregation level 16.
MAX_AGGR_LVL_INDEX = 4
# HarqAckReportStatus and CrcStatus values.
HARQ_ACK_STATUSES = ("Nack", "Ack", "Dtx")
CRC_STATUSES = ("Ok", "Ko", "Dtx")
# RarUlGrant.grant_type values, the alternatives of rar_ul_grant::type of OCUDU.
RAR_GRANT_TYPES = ("4-step", "2-step success", "2-step fallback")


def dci_type(code: int, direction: str) -> str:
    """Name of the dci_type of a DlPdcch ("DL") or UlPdcch ("UL"), e.g. "c-rnti 0_1"."""
    names = DL_DCI_TYPES if direction == "DL" else UL_DCI_TYPES
    return names[code] if 0 <= code < len(names) else f"dci_type {code}"


def aggregation_level(index: int) -> int | None:
    """CCEs of the aggr_lvl of a PDCCH, written as its index (2 is AL4), or None out of range."""
    return 1 << index if 0 <= index <= MAX_AGGR_LVL_INDEX else None


def harq_ack_status(status: int | str) -> str:
    """Name of the status of a HarqAckEvent."""
    return _name(status, HARQ_ACK_STATUSES)


def crc_status(status: int | str) -> str:
    """Name of the status of a CrcEvent."""
    return _name(status, CRC_STATUSES)


def rar_grant_type(code: int) -> str:
    return RAR_GRANT_TYPES[code] if 0 <= code < len(RAR_GRANT_TYPES) else f"type {code}"


def _name(status: int | str, names: tuple[str, ...]) -> str:
    if isinstance(status, str):
        return status
    return names[status] if 0 <= status < len(names) else f"Status{status}"
