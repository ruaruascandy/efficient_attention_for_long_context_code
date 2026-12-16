"""Shared constants and tokenization helpers for Week 5.

Nothing in this module downloads weights or loads a model.  The tokenizer is
resolved lazily by the scripts that need it.
"""
from __future__ import annotations

import bisect
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Iterable, Sequence

W5 = Path(__file__).resolve().parent
PROJECT = W5.parent
W4 = PROJECT / "week4"
W3 = PROJECT / "week3"

for _p in (W5, W4, W3, PROJECT / "week2" / "selection", PROJECT / "week1"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import w3_core as core  # noqa: E402

BUDGETS = (32, 64, 128, 256)
MAIN_BUDGET = 64
LOCAL_TOKENS = 64
DIGITS = tuple("0123456789")


# --------------------------------------------------------------------------- io
def read_jsonl(path: Path | str) -> list[dict]:
    with Path(path).open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_jsonl(path: Path | str, rows: Iterable[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: Path | str, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def relpath(path: Path | str, root: Path = PROJECT) -> str:
    try:
        return Path(path).resolve().relative_to(root.resolve()).as_posix()
    except Exception:
        return Path(path).as_posix()


# --------------------------------------------------------------- tokenization
def encode_ids(tok, text: str) -> list[int]:
    """Encode without special tokens, accepting both list and BatchEncoding."""
    enc = tok.encode(text, add_special_tokens=False)
    if isinstance(enc, dict):
        enc = enc["input_ids"]
    return [int(x) for x in enc]


def encode_with_offsets(tok, text: str) -> tuple[list[int], list[tuple[int, int]]]:
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    ids = [int(x) for x in enc["input_ids"]]
    offsets = [(int(a), int(b)) for a, b in enc["offset_mapping"]]
    return ids, offsets


def line_char_spans(text: str) -> list[tuple[int, int]]:
    """Character spans of ``text.splitlines()`` without line endings."""
    spans: list[tuple[int, int]] = []
    pos = 0
    for raw in text.splitlines(keepends=True):
        content = raw.rstrip("\r\n")
        spans.append((pos, pos + len(content)))
        pos += len(raw)
    return spans


def line_token_positions(tok, text: str) -> list[list[int]]:
    """Token positions for each line of ``text`` (0-based line index).

    Uses offsets from a single offset-aware tokenization of the whole text, so
    returned positions are positions in that encoding, not re-tokenized lines.
    Tokens that fall only on a newline are not assigned to a line.
    """
    spans = line_char_spans(text)
    if not spans:
        return []
    ids, offsets = encode_with_offsets(tok, text)
    starts = [s for s, _ in spans]
    out: list[list[int]] = [[] for _ in spans]
    for pos, (a, b) in enumerate(offsets):
        if b <= a:
            continue
        k = bisect.bisect_right(starts, a) - 1
        for j in (k, k + 1):
            if 0 <= j < len(spans):
                s, e = spans[j]
                if b > s and a < e:
                    out[j].append(pos)
                    break
    return out


def tokens_for_line_positions(line_positions: Sequence[Sequence[int]],
                              lines: Iterable[int]) -> list[int]:
    """Union of token positions for 0-based line indices."""
    out: set[int] = set()
    for i in lines:
        out.update(int(x) for x in line_positions[i])
    return sorted(out)


def local_window_lines(tok, lines: list[str], n_tokens: int = LOCAL_TOKENS) -> set[int]:
    """Line-expanded local window, matching Week 4's billing convention."""
    import lcc_coverage as C

    return C.local_window(tok, lines, n_tokens)


def prefix_names(tok, context: str, n_tokens: int = LOCAL_TOKENS) -> list[str]:
    import lcc_coverage as C

    return C.prefix_names(tok, context, n_tokens)


def count_line_tokens(tok, line: str) -> int:
    import lcc_coverage as C

    return C.line_tokens(tok, line)


# ----------------------------------------------------------------------- stats
def mcnemar_p(wins: int, losses: int) -> float:
    return core.mcnemar_exact(int(wins), int(losses))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    return core.wilson(int(k), int(n), z)


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else float("nan")


def safe_div(a: float, b: float, default: float = 0.0) -> float:
    return a / b if b else default


def log_odds(rate: float, eps: float = 1e-6) -> float:
    r = min(1.0 - eps, max(eps, rate))
    return math.log(r / (1.0 - r))
