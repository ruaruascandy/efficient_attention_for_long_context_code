"""Week-5 real-code evidence candidates, features, and selector ordering.

The Week-4 lexical pool matched query identifiers as substrings of candidate
lines (``n in line``).  Here matching is exact-identifier-set matching.  The
line-feature vector keeps the four interpretable features used by Week 4
without putting a constant inside the standardised feature matrix; a separate
bias term belongs to the linear ranker (see ``w5_ranker.py``).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

from w5_common import W4, W5, core
import lcc_coverage as C

IDENT = re.compile(r"[A-Za-z_]\w*")
FEATURES = ["matches", "defines_match", "distance", "tokens"]


def line_identifiers(line: str) -> set[str]:
    return set(IDENT.findall(line))


def defining_name(line: str) -> str | None:
    m = C.ASSIGN.match(line) or C.DEF.match(line) or C.CLASS.match(line)
    return m.group(1) if m else None


def line_features_v2(line: str, i: int, lines: list[str], tnames: set[str], tok) -> list[float]:
    ids = IDENT.findall(line)
    matched = len(set(ids) & tnames)
    defines = 1.0 if defining_name(line) in tnames else 0.0
    last = max(1, len(lines) - 1)
    return [float(matched), float(defines), float((last - i) / last),
            float(C.line_tokens(tok, line))]


def lexical_candidates_v2(context: str, tnames: Iterable[str]) -> list[int]:
    """Exact-identifier candidate lines, ordered by a lexical baseline score."""
    tnames = set(tnames)
    if not tnames:
        return []
    lines = context.splitlines()
    scored: list[tuple] = []
    for i, line in enumerate(lines):
        ids = IDENT.findall(line)
        names = set(ids)
        matched = names & tnames
        if not matched:
            continue
        m = C.ASSIGN.match(line) or C.DEF.match(line) or C.CLASS.match(line)
        defines = int(m is not None and m.group(1) in tnames)
        occurrences = sum(1 for x in ids if x in tnames)
        score = (-len(matched), -defines, -occurrences, len(lines) - 1 - i, i)
        scored.append((score, i))
    scored.sort()
    return [i for _, i in scored]


def prepare_context(tok, context: str, local_tokens: int = 64,
                    remote_positions=None) -> dict:
    """One tokenization pass producing the v2 pool, features, and legacy order.

    ``remote_positions`` is the optional v2 line -> eligible remote token list
    mapping.  When supplied, a line is treated as locally visible/excluded if
    it has no eligible remote positions; the old ``local_tokens`` line-expanded
    rule remains the default for reproducing earlier results.
    """
    lines = context.splitlines()
    if remote_positions is None:
        local = set(C.local_window(tok, lines, local_tokens))
    else:
        if len(remote_positions) != len(lines):
            raise ValueError("line/token mapping mismatch")
        local = {i for i, positions in enumerate(remote_positions) if not positions}
    tnames = set(C.prefix_names(tok, context, local_tokens))
    candidates = [i for i in lexical_candidates_v2(context, tnames) if i not in local]
    feats = np.array([line_features_v2(lines[i], i, lines, tnames, tok)
                      for i in candidates], dtype=float)
    if len(candidates) == 0:
        feats = np.zeros((0, len(FEATURES)), dtype=float)
    legacy = [i for i in C.lexical_candidates(context, sorted(tnames)) if i not in local]
    return {
        "lines": lines,
        "local_lines": sorted(local),
        "query_names": sorted(tnames),
        "candidates": candidates,
        "features": feats,
        "legacy_candidates": legacy,
        "local_tokens": int(local_tokens),
    }


def candidate_labels(prepared: dict, acceptable_lines: Iterable[int]) -> list[int]:
    accept = set(int(x) for x in acceptable_lines)
    return [1 if int(line) in accept else 0 for line in prepared["candidates"]]


@dataclass
class LinearRanker:
    features: list[str]
    mean: list[float]
    std: list[float]
    w: list[float]
    b: float

    def __post_init__(self):
        if list(self.features) != FEATURES:
            raise ValueError(f"ranker features {self.features} != expected {FEATURES}")
        self.mean = [float(x) for x in self.mean]
        self.std = [float(x) if abs(float(x)) > 1e-12 else 1.0 for x in self.std]
        self.w = [float(x) for x in self.w]
        self.b = float(self.b)
        if not (len(self.mean) == len(self.std) == len(self.w) == len(FEATURES)):
            raise ValueError("ranker parameter length mismatch")

    def scores(self, X) -> np.ndarray:
        X = np.asarray(X, dtype=float)
        if X.size == 0:
            return np.zeros(0, dtype=float)
        z = (X - np.asarray(self.mean)) / np.asarray(self.std)
        return z @ np.asarray(self.w) + self.b

    def order_indices(self, X) -> list[int]:
        score = self.scores(X)
        return sorted(range(len(score)), key=lambda k: (-float(score[k]), k))

    def to_dict(self) -> dict:
        return {"type": "linear_logistic_v2", "features": list(FEATURES),
                "mean": list(self.mean), "std": list(self.std),
                "w": list(self.w), "b": float(self.b)}

    @classmethod
    def from_dict(cls, d: dict) -> "LinearRanker":
        return cls(features=list(d.get("features", [])),
                   mean=d.get("mean", []), std=d.get("std", []),
                   w=d.get("w", []), b=d.get("b", 0.0))


def load_ranker(path: Path | str) -> LinearRanker:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    summary = data.get("summary", data)
    model = summary.get("model", summary)
    return LinearRanker.from_dict(model)


def order_for_method(prepared: dict, method: str, ranker: LinearRanker | None = None) -> list[int]:
    """Line indices in selection order for a named method.

    ``lexical`` is the Week-4 substring baseline; ``lexical_v2`` is exact-id
    matching; ``distance`` is nearest-first over the v2 pool; ``learned`` is the
    fitted linear ranker.
    """
    candidates = list(prepared["candidates"])
    if method == "lexical_v2":
        return candidates
    if method == "lexical":
        return list(prepared["legacy_candidates"])
    if method == "distance":
        feats = prepared["features"]
        if len(candidates) == 0:
            return []
        order = sorted(range(len(candidates)),
                       key=lambda k: (float(feats[k][2]), candidates[k]))
        return [candidates[k] for k in order]
    if method == "learned":
        if ranker is None:
            raise ValueError("method 'learned' needs a fitted ranker JSON")
        order = ranker.order_indices(prepared["features"])
        return [candidates[k] for k in order]
    raise ValueError(f"unknown method: {method}")


def order_to_lines(prepared: dict, method: str, ranker: LinearRanker | None = None) -> list[int]:
    """Alias kept explicit for API users: every method returns line indices."""
    return order_for_method(prepared, method, ranker)


def select_from_prepared(prepared: dict, tok, method: str, budget: int,
                         ranker: LinearRanker | None = None) -> dict:
    lines = prepared["lines"]
    order = order_for_method(prepared, method, ranker)
    selected, cost = C.select(order, tok, lines, int(budget))
    return {"method": method, "budget": int(budget), "order": order,
            "selected": selected, "cost": int(cost),
            "n_candidates": len(prepared["candidates"])}


def selected_tokens(line_positions: Sequence[Sequence[int]],
                    selected_lines: Sequence[int]) -> list[int]:
    out: set[int] = set()
    for i in selected_lines:
        out.update(int(x) for x in line_positions[int(i)])
    return sorted(out)


def select_by_token_positions(order: Sequence[int],
                              line_positions: Sequence[Sequence[int]],
                              budget: int) -> tuple[list[int], list[int]]:
    """Budgeted line selection using token positions from the full context.

    Week 4 billed a line with its standalone tokenization.  That can differ
    from the number of positions the line actually occupies in the full-context
    tokenization.  For Week-5 masks we charge the union of real positions in
    the already-encoded context, so ``len(selected_tokens) <= budget`` holds
    exactly.  Lines that do not fit are skipped, not treated as a stop.
    """
    budget = int(budget)
    selected: list[int] = []
    used: set[int] = set()
    for line in order:
        line = int(line)
        if line < 0 or line >= len(line_positions):
            continue
        new_tokens = set(int(x) for x in line_positions[line]) - used
        if not new_tokens:
            continue
        if len(used) + len(new_tokens) <= budget:
            selected.append(line)
            used.update(new_tokens)
    return selected, sorted(used)


def acceptable_for_dev(row: dict, verdict: dict, local: set[int], lines: list[str]) -> list[int]:
    """Reviewed dev acceptability: full-line copies or manual remote evidence."""
    def parse_evidence(s: str) -> list[int]:
        return C.parse_evidence(s)

    evidence = [i - 1 for i in parse_evidence(verdict.get("evidence_lines", ""))
                if 1 <= i <= len(lines)]
    if verdict.get("verdict_copyable", "").strip().lower() == "yes":
        target = row["gt"].strip()
        copy_lines = [i for i, ln in enumerate(lines) if ln.strip() == target]
        return sorted({i for i in copy_lines if i not in local})
    return sorted({i for i in evidence if i not in local})
