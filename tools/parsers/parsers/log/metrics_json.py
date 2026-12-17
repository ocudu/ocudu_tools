# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

"""The metrics.json that OCUDU applications write, a JSON array of metric records: a rollup of its scheduler cell
metrics (peaks, HARQ and allocation failures, Msg3 outcomes and events), and its scheduler cell and UE metrics as rows
like the records of parsers.log.metrics.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Iterable, Iterator
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


# Cell metrics of the failed DL and UL PDCCH allocations, of which those of common search spaces are a part, and of
# builds before June 2026 the one of both.
_FAILED_PDCCH_KEYS = ("failed_dl_pdcch", "failed_ul_pdcch")
_FAILED_PDCCH_OLD_KEY = "nof_failed_pdcch_allocs"
# Layers of rows(), named as the METRICS layers of parsers.log.metrics that print the same metrics.
ROW_LAYERS = ("sched", "sched_ue")
# Context fields of the rows of each layer, first in rows() as in the METRICS lines; metrics.json sorts its keys.
_CONTEXT = {"sched": ("pci", "nci"), "sched_ue": ("ue", "pci", "rnti")}
# Units of the fields of rows() that their names do not carry.
_UNITS = {
    "sched": {"average_latency": "us", "max_latency": "us", "avg_prach_delay": "slots"},
    "sched_ue": {"dl_brate": "bps", "ul_brate": "bps", "max_pdsch_distance": "ms", "max_pusch_distance": "ms"},
}


@dataclass
class MetricsRollup:
    """Rollup of the cell metrics of the records of a metrics.json."""

    records: int = 0
    # Records with scheduler cell metrics, none for a metrics.json of another format, e.g. of srsRAN.
    cell_records: int = 0
    # Highest bitrate of any UE in any record, in bps.
    peak_dl_brate: float = 0.0
    peak_ul_brate: float = 0.0
    max_latency_us: float = 0.0
    late_dl_harqs: int = 0
    late_ul_harqs: int = 0
    # Failed DL and UL PDCCH allocations.
    failed_pdcch: int = 0
    failed_uci: int = 0
    # Error indications.
    errors: int = 0
    msg3_ok: int = 0
    msg3_nok: int = 0
    # Events of the event lists, by type.
    event_counts: Counter = field(default_factory=Counter)


def load_records(path: str | os.PathLike[str]) -> list[Any]:
    """The records of a metrics.json, or those of its complete lines when the array is malformed, e.g. unclosed by a
    run killed while writing it.
    """
    text = Path(path).read_text(errors="replace").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
        return data if isinstance(data, list) else [data]
    except json.JSONDecodeError:
        pass
    records = []
    for line in text.lstrip("[").rstrip("]").splitlines():
        line = line.strip().rstrip(",")
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def rollup(records: Iterable[Any]) -> MetricsRollup:
    """The rollup of the cell metrics of metrics records."""
    out = MetricsRollup()
    for obj in records:
        out.records += 1
        # Other formats have records of other shapes, e.g. the "cells" of an Amarisoft UE are a dict by cell index.
        cells = obj.get("cells") if isinstance(obj, dict) else None
        cells = [cell for cell in cells if isinstance(cell, dict)] if isinstance(cells, list) else []
        out.cell_records += bool(cells)
        for cell in cells:
            cm = cell.get("cell_metrics", {})
            out.late_dl_harqs += cm.get("late_dl_harqs", 0) or 0
            out.late_ul_harqs += cm.get("late_ul_harqs", 0) or 0
            if any(k in cm for k in _FAILED_PDCCH_KEYS):
                out.failed_pdcch += sum(cm.get(k, 0) or 0 for k in _FAILED_PDCCH_KEYS)
            else:
                out.failed_pdcch += cm.get(_FAILED_PDCCH_OLD_KEY, 0) or 0
            out.failed_uci += cm.get("nof_failed_uci_allocs", 0) or 0
            out.errors += cm.get("error_indication_count", 0) or 0
            out.msg3_ok += cm.get("msg3_nof_ok", 0) or 0
            out.msg3_nok += cm.get("msg3_nof_nok", 0) or 0
            for ue in cell.get("ue_list", []) or []:
                out.peak_dl_brate = max(out.peak_dl_brate, ue.get("dl_brate", 0) or 0)
                out.peak_ul_brate = max(out.peak_ul_brate, ue.get("ul_brate", 0) or 0)
            out.max_latency_us = max(out.max_latency_us, cm.get("max_latency", 0) or 0)
            for ev in cell.get("event_list", []) or []:
                if t := ev.get("event_type"):
                    out.event_counts[t] += 1
    return out


def rows(records: Iterable[Any], layers: Iterable[str] | None = None) -> Iterator[tuple[int, dict[str, Any]]]:
    """The scheduler metrics of metrics records as (record index, row): a row of layer "sched" per cell, of its
    cell_metrics, and of layer "sched_ue" per entry of its ue_list, each with the timestamp of its record and its fields
    under their metrics.json names, RNTIs as 0x hex text. Records without a valid timestamp are skipped.
    """
    wanted = set(layers or ROW_LAYERS)
    for index, obj in enumerate(records):
        cells = obj.get("cells") if isinstance(obj, dict) else None
        if not isinstance(cells, list):
            continue
        try:
            ts = datetime.fromisoformat(obj.get("timestamp") or "")
        except (TypeError, ValueError):
            continue
        for cell in cells:
            if not isinstance(cell, dict):
                continue
            if "sched" in wanted and isinstance(cm := cell.get("cell_metrics"), dict):
                yield index, {"timestamp": ts, "layer": "sched", **_context_first("sched", cm)}
            if "sched_ue" not in wanted:
                continue
            for ue in cell.get("ue_list") or []:
                if isinstance(ue, dict):
                    row = {"timestamp": ts, "layer": "sched_ue", **_context_first("sched_ue", ue)}
                    if isinstance(rnti := ue.get("rnti"), int):
                        row["rnti"] = f"{rnti:#06x}"
                    yield index, row


def rrc_reestablishments(records: Iterable[Any]) -> int | None:
    """The RRC reestablishments the CU-CP of metrics records attempted, over all its DUs, or None without CU-CP RRC
    metrics.
    """
    best = None
    for obj in records:
        cu_cp = obj.get("cu-cp") if isinstance(obj, dict) else None
        dus = cu_cp.get("rrcs", {}).get("du") if isinstance(cu_cp, dict) else None
        if not isinstance(dus, list):
            continue
        # The counters count since the CU-CP started, not per period.
        total = sum((du.get("rrc_connection_reestablishment") or {}).get("attempted_rrc_connection_reestablishments")
                    or 0 for du in dus if isinstance(du, dict))
        best = total if best is None else max(best, total)
    return best


def _context_first(layer: str, fields: dict[str, Any]) -> dict[str, Any]:
    return {**{k: fields[k] for k in _CONTEXT[layer] if k in fields}, **fields}


def unit(layer: str, name: str) -> str | None:
    """The unit of a field of a row of rows(), or None for a count, an index or a value without one."""
    if u := _UNITS.get(layer, {}).get(name):
        return u
    if name.endswith("_ns"):
        return "ns"
    if name.endswith("_db"):
        return "dB"
    if layer == "sched_ue" and name.endswith("_delay"):
        return "ms"
    return None
