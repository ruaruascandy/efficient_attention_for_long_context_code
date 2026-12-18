"""Re-aggregate an existing Week-5 LCC per-item CSV without model inference.

The original ``w5_lcc_eval.py`` summary averaged per-row perplexities.  This
script follows the Week-5 correction guide: mean NLL is primary, macro PPL is
``exp(mean_nll)``, corpus PPL is the token-weighted geometric mean, and the old
mean of per-row PPL is retained only as ``mean_item_ppl_legacy``.

It also checks duplicated/missing conditions, annotation IDs, and target-length
consistency before writing subset summaries and all-pairs paired NLL tests.
"""
from __future__ import annotations

import argparse
import csv
import math
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import fmean


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"empty output: {path}")
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def sign_p(w, l):
    n = w + l
    if not n:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(w, l) + 1))
    return min(1.0, 2 * tail / (2 ** n))


def score_summary(rows):
    nll = [float(r["teacher_nll"]) for r in rows]
    nt = [int(r["n_target_tokens"]) for r in rows]
    if any(n <= 0 for n in nt) or not all(
            math.isfinite(v) and v >= 0 for v in nll):
        raise ValueError("invalid target length or NLL")
    avg = fmean(nll)
    micro = math.fsum(n * v for n, v in zip(nt, nll)) / sum(nt)
    return dict(n=len(rows), target_tokens=sum(nt), mean_nll=avg,
                macro_ppl=math.exp(avg), corpus_ppl=math.exp(micro),
                mean_token_acc=fmean(float(r["teacher_token_acc"]) for r in rows),
                tf_exact_rate=fmean(float(r["teacher_exact"]) for r in rows),
                mean_item_ppl_legacy=fmean(float(r["teacher_ppl"]) for r in rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--annotations", type=Path, default=Path(
        "../week4/annotations/lcc/LCC_Sample_Verification_ZH.csv"))
    ap.add_argument("--no-annotations", action="store_true",
                    help="aggregate an unannotated split (e.g. Test 200)")
    ap.add_argument("--allow-missing-annotations", action="store_true",
                    help="allow rows without an annotation; only the 'all' subset is reported")
    args = ap.parse_args()
    ann = {}
    if args.no_annotations:
        pass
    elif not args.annotations.exists():
        if not args.allow_missing_annotations:
            raise SystemExit(f"annotations not found: {args.annotations}; "
                             "pass --no-annotations or --allow-missing-annotations")
    else:
        for a in read_csv(args.annotations):
            i = int(a["index"])
            if i in ann:
                raise ValueError(f"duplicate annotation {i}")
            ann[i] = a
    methods = defaultdict(dict)
    subsets = defaultdict(set)
    meta = {}
    for r in read_csv(args.source):
        i, name = int(r["index"]), r["condition_label"]
        if i in methods[name]:
            raise ValueError(f"duplicate: {i}, {name}")
        a = ann.get(i)
        if a is None and not (args.allow_missing_annotations or args.no_annotations):
            raise ValueError(f"missing annotation: {i}, {name}")
        if a is not None:
            kind = a["verdict_target_type"].strip().lower()
            copy = a["verdict_copyable"].strip().lower()
            remote = r["has_remote_evidence"].strip().lower()
            if (kind not in {"code", "docstring"} or copy not in {"yes", "no"}
                    or remote not in {"true", "false"}):
                raise ValueError(f"check labels for {i}")
        else:
            kind = copy = ""
            remote = r["has_remote_evidence"].strip().lower()
        identity = (int(r["n_target_tokens"]), int(r["n_ctx_tokens"]), remote)
        if meta.setdefault(i, identity) != identity:
            raise ValueError(f"condition mismatch {i}")
        methods[name][i] = r
        subsets["all"].add(i)
        if a is not None:
            if remote == "true":
                subsets["remote"].add(i)
            tag = ("docstring" if kind == "docstring" else
                   "copy" if copy == "yes" else "noncopy_code")
            subsets[tag].add(i)
            strength = str(a.get("evidence_strength", "")).strip().lower()
            if strength:
                # Oracle70 annotations carry strong/partial/copy/docstring.
                subsets[f"strength_{strength}"].add(i)
    if len(methods) < 2 or any(set(d) != subsets["all"] for d in methods.values()):
        raise ValueError("need at least two conditions with identical item IDs")
    summaries, pairs = [], []
    for sub, indices in subsets.items():
        ids = sorted(indices)
        for name, d in sorted(methods.items()):
            summaries.append(dict(subset=sub, condition=name,
                                  **score_summary([d[i] for i in ids])))
        for a, b in combinations(sorted(methods), 2):
            delta = [float(methods[a][i]["teacher_nll"]) -
                     float(methods[b][i]["teacher_nll"]) for i in ids]
            wins = sum(d < 0 for d in delta)
            losses = sum(d > 0 for d in delta)
            pairs.append(dict(subset=sub, method_a=a, method_b=b, n=len(ids),
                              delta_nll_a_minus_b=fmean(delta), wins_a=wins,
                              losses_a=losses, ties=len(ids)-wins-losses,
                              p_sign_raw=sign_p(wins, losses)))
    args.out.mkdir(parents=True, exist_ok=False)
    write_csv(args.out / "summary_by_subset.csv", summaries)
    write_csv(args.out / "paired_nll.csv", pairs)
    print({k: len(v) for k, v in subsets.items()})


if __name__ == "__main__":
    main()
