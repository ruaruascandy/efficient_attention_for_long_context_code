"""Mask variants for the Week-4 mask/definition-backtracking experiment.

Four analyzer masks independently toggle:
  * first4       -- the first four prompt tokens are global
  * back         -- analyzer definition tokens may read all earlier tokens

The existing analyzer_union=64 is analyzer_back (back=True, first4=False).
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT / "week3") not in sys.path:
    sys.path.insert(0, str(PROJECT / "week3"))


def analyzer_mask(n: int, w: int, analyzer_tokens, first4: bool = False,
                  back: bool = False, device=None):
    import w3_core as core

    m = core.mask_window(n, w, device).clone()
    if first4:
        for g in range(min(4, n)):
            m[g, : g + 1] = True
            m[g:, g] = True
    for g in sorted({int(x) for x in analyzer_tokens if 0 <= int(x) < n}):
        m[g:, g] = True              # later positions can read the definition
        if back:
            m[g, : g + 1] = True      # definition can read all earlier context
    return m


def variants() -> list[tuple[str, bool, bool]]:
    return [
        ("analyzer_fwd", False, False),
        ("analyzer_back", False, True),
        ("analyzer_fwd_first4", True, False),
        ("analyzer_back_first4", True, True),
    ]
