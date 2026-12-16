"""Analyzer evidence spans used by Week 5.

Week 4 only needed the deepest definition leaf (the local chain was in the
window).  The Week-5 two-hop task also needs intermediate remote definitions, so
``cone_spans`` exposes the complete dependency cone needed for the target.
"""
from __future__ import annotations

from w5_common import core


def deepest_spans(code: str) -> list[tuple[int, int]]:
    """Week-4 analyzer: deepest leaf/leaves of the target dependency cone."""
    import w4_analyzer

    return w4_analyzer.analyzer_spans(code)


def cone_spans(code: str, include_target: bool = False) -> list[tuple[int, int]]:
    """All dependency-cone node spans, optionally including the target node."""
    import week2_mvp as w2

    a = w2.analyze(code)
    spans = []
    for name, node in a.nodes.items():
        if name not in a.distances:
            continue
        if not include_target and name == a.target:
            continue
        spans.append((int(node.start), int(node.end)))
    return sorted(set(spans))


def spans_to_tokens(offsets, prompt_code_start: int, spans) -> list[int]:
    hits = core.span_token_positions(offsets, prompt_code_start, spans)
    return sorted({int(t) for ts in hits for t in ts})


def analyzer_token_positions(tok, code: str, offsets, code_start: int,
                             mode: str = "deepest") -> list[int]:
    """Map analyzer spans to positions in the already-encoded prompt."""
    spans = cone_spans(code) if mode == "cone" else deepest_spans(code)
    return spans_to_tokens(offsets, code_start, spans)
