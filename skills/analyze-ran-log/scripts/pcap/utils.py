# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

"""Shared setup of the analyze-ran-log pcap scripts.

The parsing lives in the parsers.pcap package of this repo, imported through scripts/_lib. TSHARK runs tshark with
its staged pcaps and cached extractions in the session cache directory, --cache-dir (see add_cache_dir_arg) or else
derived from CLAUDE_CODE_TMPDIR and CLAUDE_CODE_SESSION_ID, and announces each cache file on stderr.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "_lib"))

from parsers.pcap.tshark import Tshark, TsharkError, readable_by_tshark  # noqa: E402,F401

DEFAULT_CACHE_ROOT = (
    Path(os.environ.get("CLAUDE_CODE_TMPDIR", "/tmp"))
    / f"claude-skills-{os.environ.get('CLAUDE_CODE_SESSION_ID', 'default')}"
)
CACHE_ROOT = DEFAULT_CACHE_ROOT


def _announce_cache(path: Path, hit: bool) -> None:
    # The docs tell the caller to quote this path instead of reconstructing the hash.
    print(f"cache: {path} ({'hit' if hit else 'miss'})", file=sys.stderr)


TSHARK = Tshark(CACHE_ROOT, on_cache=_announce_cache)


def set_cache_dir(path: str | os.PathLike[str]) -> None:
    """Caches extractions in path, and stages pcaps there too when tshark can read it."""
    global CACHE_ROOT, TSHARK
    CACHE_ROOT = Path(path).expanduser()
    stage_dir = None
    if not readable_by_tshark(CACHE_ROOT):
        stage_dir = DEFAULT_CACHE_ROOT / "pcap-stage"
        print(f"cache: {CACHE_ROOT} is unreadable by tshark; staging pcaps in {stage_dir}", file=sys.stderr)
    TSHARK = Tshark(CACHE_ROOT, on_cache=_announce_cache, stage_dir=stage_dir)


class _CacheDirAction(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        set_cache_dir(values)
        setattr(namespace, self.dest, values)


def add_cache_dir_arg(ap: argparse.ArgumentParser) -> None:
    """Adds --cache-dir, applied as soon as it is parsed."""
    ap.add_argument("--cache-dir", action=_CacheDirAction, metavar="DIR",
                    help=f"session cache directory (default {DEFAULT_CACHE_ROOT})")


_handler = logging.StreamHandler(sys.stderr)
_handler.setFormatter(logging.Formatter("warning: %(message)s"))
logging.getLogger("parsers").addHandler(_handler)


def warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)
