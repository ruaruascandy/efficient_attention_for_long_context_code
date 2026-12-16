"""Week-5 attention masks.

The evidence masks implement the Week-4 ``analyzer_fwd_first4`` geometry:

* a causal sliding window of ``w`` keys per row;
* optionally the first four prompt tokens as bidirectional attention sinks;
* optionally evidence tokens visible to every later token (``fwd``), and
  optionally the evidence tokens themselves reading all earlier tokens
  (``back``).

Only visibility changes; input ids never change.
"""
from __future__ import annotations

import random
import re
from typing import Iterable, Sequence

from w5_common import core


def full_mask(n: int, device=None):
    return core.mask_full(n, device)


def window_mask(n: int, w: int, device=None):
    return core.mask_window(n, w, device)


def local_global_mask(n: int, w: int, globals_idx: Sequence[int], device=None):
    return core.mask_local_global(n, w, globals_idx, device)


def evidence_mask(n: int, w: int, tokens: Iterable[int], first4: bool = False,
                  back: bool = False, device=None):
    """Window plus forward (and optionally backward) evidence tokens."""
    m = core.mask_window(n, w, device).clone()
    if first4:
        for g in range(min(4, n)):
            m[g, : g + 1] = True
            m[g:, g] = True
    for g in sorted({int(x) for x in tokens if 0 <= int(x) < n}):
        m[g:, g] = True
        if back:
            m[g, : g + 1] = True
    return m


def random_remote_mask(n: int, w: int, count: int, seed: int,
                       first4: bool = False, device=None):
    """Window + sinks + ``count`` random remote token positions."""
    remote_limit = max(0, n - w)
    pool = [i for i in range(remote_limit) if i >= 4] if first4 else list(range(remote_limit))
    if count > len(pool):
        count = len(pool)
    rng = random.Random(int(seed))
    chosen = sorted(rng.sample(pool, count)) if count > 0 else []
    return evidence_mask(n, w, chosen, first4=first4, back=False, device=device)


def pin_context(mask, ctx_len, width=64):
    """Pin the last ``width`` context keys for every prediction position.

    The mask is modified in place.  This implements the Week-5 v2 fixed
    completion prefix: when predicting token k of the target, the local visible
    context no longer shrinks as the generated prefix grows.
    """
    n = mask.shape[0]
    if not (1 <= ctx_len <= n and width > 0 and mask.shape == (n, n)):
        raise ValueError("invalid causal mask / context boundary")
    start = max(0, ctx_len - width)
    mask[ctx_len - 1:, start:ctx_len] = True
    return mask


_EVIDENCE_RE = re.compile(r"(analyzer|cone|gold)_(fwd|back)(_first4)?")


def parse_mask_spec(spec: str) -> dict:
    """Parse a Week-5 evaluation mask spec.

    Supported specs:
      full
      window=64
      local_global=64:first:4
      (analyzer|cone|gold)_(fwd|back)[_first4]=64
      random_fwd[_first4]=64:12
    """
    spec = spec.strip()
    if spec == "full":
        return {"name": spec, "kind": "full"}
    name, sep, rest = spec.partition("=")
    if not sep:
        raise ValueError(f"invalid mask spec: {spec}")
    if name == "window":
        return {"name": spec, "kind": "window", "w": int(rest)}
    if name == "local_global":
        w, kind, val = rest.split(":")
        if kind != "first":
            raise ValueError(f"unsupported local_global spec: {spec}")
        return {"name": spec, "kind": "local_global", "w": int(w), "first": int(val)}
    if name in ("random_fwd", "random_fwd_first4"):
        w, count = rest.split(":")
        return {"name": spec, "kind": "random", "w": int(w), "count": int(count),
                "first4": name.endswith("_first4")}
    m = _EVIDENCE_RE.fullmatch(name)
    if m:
        return {"name": spec, "kind": "evidence", "evidence": m.group(1),
                "direction": m.group(2), "first4": bool(m.group(3)), "w": int(rest)}
    raise ValueError(f"unknown mask spec: {spec}")


def build_spec_mask(spec: str, n: int, evidence: dict | None = None, device=None,
                    seed: int = 0):
    """Build a parsed mask spec.

    ``evidence`` maps ``analyzer`` / ``cone`` / ``gold`` to token-position lists.
    It is unused for full/window/local_global/random specs.
    """
    d = parse_mask_spec(spec)
    if d["kind"] == "full":
        return full_mask(n, device)
    if d["kind"] == "window":
        return window_mask(n, d["w"], device)
    if d["kind"] == "local_global":
        return local_global_mask(n, d["w"], list(range(min(d["first"], n))), device)
    if d["kind"] == "random":
        return random_remote_mask(n, d["w"], d["count"], seed, d["first4"], device)
    tokens = (evidence or {}).get(d["evidence"], [])
    return evidence_mask(n, d["w"], tokens, first4=d["first4"],
                         back=d["direction"] == "back", device=device)


def mask_without_sink_label(spec: str) -> str | None:
    """Return the same mask spec without first-4 sinks, or None if impossible."""
    d = parse_mask_spec(spec)
    if d["kind"] == "local_global":
        return f"window={d['w']}" if d.get("first", 0) > 0 else None
    if d["kind"] == "evidence":
        if not d.get("first4"):
            return None
        name = f"{d['evidence']}_{d['direction']}"
        return f"{name}={d['w']}"
    if d["kind"] == "random":
        if not d.get("first4"):
            return None
        return f"random_fwd={d['w']}:{d['count']}"
    return None


def audit_mask(mask, first4: int = 0, selected: Sequence[int] = ()) -> dict:
    """Causality / diagonal / sink / forward-visibility audit (needs torch)."""
    import torch

    checks = {
        "causal": not bool(torch.triu(mask, diagonal=1).any().item()),
        "diagonal": bool(mask.diagonal().all().item()),
    }
    for g in range(min(int(first4), int(mask.shape[0]))):
        checks[f"sink_{g}_reads"] = bool(mask[g, : g + 1].all().item())
        checks[f"sink_{g}_read_by"] = bool(mask[g:, g].all().item())
    for t in selected:
        t = int(t)
        if 0 <= t < mask.shape[0]:
            checks[f"evidence_{t}_fwd"] = bool(mask[t:, t].all().item())
    checks["ok"] = all(checks.values())
    return checks
