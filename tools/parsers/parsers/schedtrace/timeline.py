# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

"""Timeline of the scheduler events of UEs in a schedtrace: their PDCCHs, PDSCHs, PUSCHs, PUCCHs, Timing Advance
Commands, HARQ-ACK reports, UL CRCs, SRs and CSI reports in event order, with the parameters of the rows of
schedtrace.harq, and every RAR grant, under its TC-RNTI.

Grants carry what the trace links to them, matched as schedtrace.harq matches them: a PDSCH the DCI type and search
space of its PDCCH and the status of its HARQ-ACK report ("ack"), a PUSCH the DCI type, search space, MCS and NDI of
the PDCCH k2 slots before it and the status, SNR, RSRP and TA of its UL CRC ("crc", "snr", "rsrp_dbfs", "ta"). Reports arrive in later slot events, which fill in
the entries of earlier ones.

Rows of the TC-RNTI of a RAR grant are kept for its Msg3 PUSCHs, of OCUDU's invalid DU UE index, and its TC-RNTI
PDCCHs, so that a UE in contention-based random access with its C-RNTI can be followed. OCUDU does not trace the CRCs
of Msg3 PUSCHs, whose UE does not exist yet, nor RACH indications, so Msg3 PUSCHs have a "crc" of "untraced"; whether
one decoded shows in what the scheduler does next, e.g. a PDCCH to the C-RNTI of its MAC CE. SR events have no slot.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Collection, Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from ..ran.rnti import normalize
from .enums import TC_RNTI_F0_0, TC_RNTI_F1_0, crc_status, harq_ack_status, rar_grant_type
from .harq import CRC, HARQ_ACK, NOF_SFNS, PDCCH, PDSCH, PUCCH, PUSCH, pdcch_params, rb_params, sym_text
from .ue_metrics import TC_S, finite, ue_index

SR, CSI, RAR, TA = "SR", "CSI", "RAR", "TA"
# Kinds of entries by their lower-case names.
KINDS = {k.lower(): k for k in (PDCCH, PDSCH, PUSCH, PUCCH, TA, HARQ_ACK, CRC, SR, CSI, RAR)}
# PDCCH parameters whose change transitions() keeps.
TRANSITION_PARAMS = ("dci", "ss", "coreset", "al")
# Seconds a grant waits for the PDCCH or report it is matched with, beyond the largest k1, k2 and report delays.
_PENDING_S = 0.1


@dataclass
class Entry:
    """An event of a UE: its time in seconds, the slot_tx of its slot event, its RNTI as OCUDU logs print it, its
    direction ("DL" or "UL"), kind and parameters.
    """

    t: float
    slot_tx: int
    rnti: str
    dir: str
    kind: str
    params: dict[str, Any]


class Timeline:
    """The entries of the slot events added so far, of the RNTIs given, or of all if None."""

    def __init__(self, slots_per_frame: int, rntis: Collection[int] | None = None):
        self._wrap = NOF_SFNS * slots_per_frame
        self._rntis = None if rntis is None else set(rntis)
        # TC-RNTIs of the RAR grants so far.
        self._tc_rntis: set[int] = set()
        # Entries awaiting their report or PUSCH, by (RNTI, HARQ id, slot), in the order added, with their time.
        self._acks: OrderedDict[tuple[int, int, int], tuple[float, Entry]] = OrderedDict()
        self._crcs: OrderedDict[tuple[int, int, int], tuple[float, Entry]] = OrderedDict()
        self._ul_pdcchs: OrderedDict[tuple[int, int, int], tuple[float, dict[str, Any]]] = OrderedDict()

    def add(self, event: dict[str, Any]) -> list[Entry]:
        """The entries of a CellSlotEvent, none for other events."""
        if event.get("type") != "CellSlotEvent":
            return []
        slot = event["slot_tx"]
        t = event["timestamp_us"] / 1e6
        for pending in (self._acks, self._crcs, self._ul_pdcchs):
            while pending and next(iter(pending.values()))[0] < t - _PENDING_S:
                pending.popitem(last=False)
        out: list[Entry] = []

        def entry(rnti: int, direction: str, kind: str, params: dict[str, Any]) -> Entry:
            e = Entry(t, slot, normalize(rnti), direction, kind, params)
            out.append(e)
            return e

        for inp in event.get("inputs") or []:
            kind = inp and inp.get("type")
            if kind not in ("HarqAckEvent", "CrcEvent", "SrEvent", "CsiReportEvent") or not self._kept(inp["rnti"]):
                continue
            rnti = inp["rnti"]
            if kind == "HarqAckEvent":
                status = harq_ack_status(inp["status"])
                entry(rnti, "DL", HARQ_ACK, {"harq_id": inp["harq_id"], "status": status, "tbs": inp.get("tbs"),
                                             "slot_rx": self._sfn_slot(inp["slot_rx"])})
                grant = self._acks.pop((rnti, inp["harq_id"], inp["slot_rx"]), None)
                if grant is not None:
                    grant[1].params["ack"] = status
            elif kind == "CrcEvent":
                ta = inp.get("time_advance")
                quality = {"snr": finite(inp.get("ul_sinr_db")), "rsrp_dbfs": finite(inp.get("ul_rsrp_dbfs")),
                           "ta": None if ta is None else ta * TC_S}
                status = crc_status(inp["status"])
                entry(rnti, "UL", CRC, {"harq_id": inp["harq_id"], "status": status, "tbs": inp.get("tbs"), **quality,
                                        "slot_rx": self._sfn_slot(inp["slot_rx"])})
                grant = self._crcs.pop((rnti, inp["harq_id"], inp["slot_rx"]), None)
                if grant is not None:
                    grant[1].params.update(crc=status, **quality)
            elif kind == "SrEvent":
                entry(rnti, "UL", SR, {})
            else:
                rsrp = inp.get("rsrp_dbm") or []
                entry(rnti, "UL", CSI, {"cqi": inp.get("first_tb_wb_cqi"), "ri": inp.get("ri"),
                                        "rsrp": rsrp[0] if rsrp else None,
                                        "valid": None if inp.get("valid", True) else False,
                                        "slot_rx": self._sfn_slot(inp["slot_rx"])})

        decision = event.get("decision") or {}
        for rar in decision.get("rar_pdschs") or []:
            for g in rar.get("grants") or []:
                self._tc_rntis.add(g["temp_crnti"])
                params = {"ra_rnti": normalize(rar["rnti"]), "rapid": g["rapid"], "ta": g["ta"], "mcs": g["mcs"],
                          "tdra": g["time_resource_assignment"]}
                if g.get("grant_type"):
                    params["type"] = rar_grant_type(g["grant_type"])
                entry(g["temp_crnti"], "DL", RAR, params)

        dl_pdcchs = {}
        for p in decision.get("dl_pdcchs") or []:
            if self._kept(p["rnti"]) or (p["rnti"] in self._tc_rntis and p["dci_type"] == TC_RNTI_F1_0):
                entry(p["rnti"], "DL", PDCCH, pdcch_params(p, "DL"))
                dl_pdcchs[(p["rnti"], p["harq_id"])] = p
        for p in decision.get("ul_pdcchs") or []:
            if self._kept(p["rnti"]) or (p["rnti"] in self._tc_rntis and p["dci_type"] == TC_RNTI_F0_0):
                entry(p["rnti"], "UL", PDCCH, pdcch_params(p, "UL"))
                self._ul_pdcchs[(p["rnti"], p["harq_id"], slot)] = (t, p)

        for p in decision.get("ue_pdschs") or []:
            if not self._kept(p["rnti"]):
                continue
            cws = p.get("codewords") or [{}]
            params = {"harq_id": p["harq_id"], "mcs": cws[0].get("mcs_index"), "rv": cws[0].get("rv_index"),
                      "tbs": sum(c.get("tb_size_bytes") or 0 for c in cws), "new_data": cws[0].get("new_data"),
                      "k1": p["k1"], "retx": p["nof_retxs"], **rb_params(p), "sym": sym_text(p)}
            if len(cws) > 1:
                params["mcs2"] = cws[1].get("mcs_index")
            pdcch = dl_pdcchs.get((p["rnti"], p["harq_id"]))
            if pdcch is not None:
                params.update(_dci(pdcch, "DL"))
            grant = entry(p["rnti"], "DL", PDSCH, params)
            self._acks[(p["rnti"], p["harq_id"], (slot + p["k1"]) % self._wrap)] = (t, grant)
            for cmd in p.get("ta_cmds") or []:
                entry(p["rnti"], "DL", TA, {"ta_cmd": cmd["ta_cmd"], "tag": cmd["tag_id"]})

        for p in decision.get("puschs") or []:
            msg3 = ue_index(p.get("ue_index")) is None
            if not (self._kept(p["rnti"]) or (msg3 and p["rnti"] in self._tc_rntis)):
                continue
            params = {"harq_id": p["harq_id"], "tbs": p["tb_size_bytes"], "rv": p["rv_index"], "k2": p["k2"],
                      "retx": p["nof_retxs"], "layers": p.get("nof_layers"), **rb_params(p), "sym": sym_text(p)}
            pdcch = self._ul_pdcchs.pop((p["rnti"], p["harq_id"], (slot - p["k2"]) % self._wrap), None)
            if pdcch is not None:
                params.update(_dci(pdcch[1], "UL"), mcs=pdcch[1]["mcs"], ndi=pdcch[1]["ndi"])
            if msg3:
                params.update(msg3=True, crc="untraced")
            grant = entry(p["rnti"], "UL", PUSCH, params)
            if not msg3:
                self._crcs[(p["rnti"], p["harq_id"], slot)] = (t, grant)

        for p in decision.get("pucchs") or []:
            if self._kept(p["rnti"]):
                fmt = (p.get("format_params") or {}).get("type") or ""
                entry(p["rnti"], "UL", PUCCH, {"harq_bits": p.get("nof_bits_harq_ack"), "sr_bits": p.get("nof_bits_sr"),
                                               "csi_bits": p.get("nof_bits_csi1"), "res": p.get("res_idx"),
                                               "format": fmt.removeprefix("PucchTx") or None})
        return out

    def _kept(self, rnti: int) -> bool:
        return self._rntis is None or rnti in self._rntis

    def _sfn_slot(self, slot: int | None) -> str | None:
        return None if slot is None else "{}.{}".format(*divmod(slot, self._wrap // NOF_SFNS))


def entries(events: Iterable[dict[str, Any]], slots_per_frame: int,
            rntis: Collection[int] | None = None) -> Iterator[Entry]:
    """The entries of the events of schedtrace.read(), see Timeline."""
    timeline = Timeline(slots_per_frame, rntis)
    for event in events:
        yield from timeline.add(event)


def transitions(rows: Iterable[Entry]) -> Iterator[Entry]:
    """The entries but the PDCCHs whose TRANSITION_PARAMS equal those of the previous PDCCH of their RNTI and
    direction.
    """
    last: dict[tuple[str, str], tuple] = {}
    for e in rows:
        if e.kind == PDCCH:
            key, value = (e.rnti, e.dir), tuple(e.params.get(k) for k in TRANSITION_PARAMS)
            if last.get(key) == value:
                continue
            last[key] = value
        yield e


def _dci(pdcch: dict[str, Any], direction: str) -> dict[str, Any]:
    p = pdcch_params(pdcch, direction)
    return {"dci": p["dci"], "ss": p["ss"]}
