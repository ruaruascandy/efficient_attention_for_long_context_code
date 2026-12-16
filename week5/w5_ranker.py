"""Week-5 linear evidence ranker with an explicit, separate intercept.

Week 4's ``lcc_ranker.py`` put a constant 1.0 column inside the feature matrix
and then standardised every column.  The constant column became all zeros, so
the logistic intercept was unidentifiable (its gradient was always zero).
Here the four standardised features are fitted normally and the bias is a
separate scalar that receives its own gradient and is not L2-penalised.

    cd week5
    python w5_ranker.py --data results/lcc_rank_data_w5
    python w5_ranker.py --data results/lcc_rank_data_w5 \
        --out results/lcc_ranker_w5.json --report docs/lcc/LCC_Ranker_v2.md

The 30 reviewed rows are a dev/regression set, never training data.  The
primary held-out set is the reused Week-4 internal test split rebuilt by
``w5_rank_data.py``; every source test row is kept, including pool misses, and
an optional non-copy dependency benchmark is evaluated separately.  This split
was already observed in Week 4, so Week-5 test numbers are re-test/diagnostic.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

from w5_common import (BUDGETS, MAIN_BUDGET, W4, W5, line_token_positions,
                       read_jsonl, relpath, write_json)
import w5_candidates as W5C
import w3_core as core
import lcc_coverage as C

METHODS = ("lexical", "lexical_v2", "distance", "learned")


def sigmoid(z):
    z = np.clip(z, -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-z))


def fit_logistic(X: np.ndarray, y: np.ndarray, epochs: int, lr: float, l2: float,
                 class_weight: bool = True) -> W5C.LinearRanker:
    """Full-batch logistic regression; intercept ``b`` is separate from X."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    if X.ndim != 2 or len(X) != len(y) or len(y) == 0:
        raise ValueError("fit_logistic needs a non-empty (n, d) matrix and labels")
    n, d = X.shape
    mean = X.mean(axis=0)
    std = X.std(axis=0)
    std[std < 1e-8] = 1.0
    Z = (X - mean) / std
    if class_weight:
        pos = max(1.0, float(y.sum()))
        neg = max(1.0, float(n - y.sum()))
        weight = np.where(y > 0.5, n / (2.0 * pos), n / (2.0 * neg))
    else:
        weight = np.ones(n, dtype=float)
    w = np.zeros(d, dtype=float)
    # Start at the empirical log-odds so the bias does not need to travel far.
    b = float(math.log((max(float(y.sum()), 1.0)) / max(float(n - y.sum()), 1.0)))
    for _ in range(int(epochs)):
        p = sigmoid(Z @ w + b)
        err = (p - y) * weight
        grad_w = (Z.T @ err) / n + l2 * w
        grad_b = float(err.mean())
        w -= lr * grad_w
        b -= lr * grad_b
    return W5C.LinearRanker(features=list(W5C.FEATURES), mean=mean.tolist(),
                            std=std.tolist(), w=w.tolist(), b=b)


def _features_for_candidates(lines, cand, tnames, tok) -> np.ndarray:
    return np.array([W5C.line_features_v2(lines[i], i, lines, tnames, tok)
                     for i in cand], dtype=float) if cand else np.zeros((0, len(W5C.FEATURES)))


def _sample_record(index: int, source: str, lines: list[str], context: str,
                   candidates: list[int], acceptable: list[int], tnames: set[str],
                   tok, extra: dict | None = None) -> dict:
    cand = [int(i) for i in candidates]
    feats = _features_for_candidates(lines, cand, tnames, tok)
    rec = {
        "index": int(index), "source": source, "context": context, "gt": "",
        "lines": lines, "cand": cand, "feats": feats,
        "acceptable": sorted({int(i) for i in acceptable}),
        "tnames": sorted(tnames),
    }
    if extra:
        rec.update(extra)
    return rec


def load_split(path: Path, tok, local_tokens: int = 64) -> list[dict]:
    out = []
    if not Path(path).exists():
        return out
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        local_tokens_r = int(r.get("local_tokens", local_tokens))
        prep = W5C.prepare_context(tok, r["context"], local_tokens_r)
        lines = prep["lines"]
        cand = [int(i) - 1 for i in r["candidates"]]
        labels = r["labels"]
        if len(cand) != len(labels):
            raise ValueError(f"row {r.get('index')}: candidates/labels length mismatch")
        if "acceptable_lines" in r:
            # Week-5 records keep all remote whole-line copies here even when
            # the Week-5 pool missed them (important for the original test set).
            accept = [int(i) - 1 for i in r["acceptable_lines"]]
        else:
            accept = [i for i, y in zip(cand, labels) if int(y)]
        feats = _features_for_candidates(lines, cand, set(prep["query_names"]), tok)
        out.append(_sample_record(
            r["index"], r.get("source", ""), lines, r["context"], cand, accept,
            set(prep["query_names"]), tok, extra={
                "gt": r.get("gt", ""), "group": r.get("group", ""),
                "local": set(i - 1 for i in r.get("local_lines", [])),
                "candidate_coverage": bool(set(cand) & set(accept)),
                "stored_candidate_version": r.get("candidate_version", ""),
            }))
        # Use the feature matrix computed in stored candidate order.
        out[-1]["feats"] = feats
    return out


def load_reviewed(sample_path: Path, csv_path: Path, tok,
                  local_tokens: int = 64) -> list[dict]:
    rows = read_jsonl(sample_path)
    with Path(csv_path).open(encoding="utf-8-sig", newline="") as fh:
        verdicts = {int(r["index"]): r for r in csv.DictReader(fh)}
    out = []
    for r in rows:
        idx = int(r["index"])
        verdict = verdicts.get(idx)
        if verdict is None:
            continue
        prep = W5C.prepare_context(tok, r["context"], local_tokens)
        acceptable = W5C.acceptable_for_dev(r, verdict, set(prep["local_lines"]), prep["lines"])
        if not acceptable:
            continue
        out.append(_sample_record(
            idx, verdict.get("verdict_target_type", ""), prep["lines"], r["context"],
            prep["candidates"], acceptable, set(prep["query_names"]), tok,
            extra={"gt": r["gt"], "local": set(prep["local_lines"]),
                   "copyable": verdict.get("verdict_copyable", "").strip().lower() == "yes",
                   "evidence_lines": verdict.get("evidence_lines", ""),
                   "candidate_coverage": bool(set(prep["candidates"]) & set(acceptable))}))
    return out


def load_dep_benchmark(manifest_path: Path, sample_path: Path, tok,
                       local_tokens_default: int = 64) -> list[dict]:
    import w5_dep_bench as B

    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    merged = B.merge_benchmark(manifest, read_jsonl(sample_path))
    local_tokens = int(manifest.get("local_tokens", local_tokens_default))
    out = []
    for r in merged:
        prep = W5C.prepare_context(tok, r["context"], local_tokens)
        local = set(prep["local_lines"])
        acceptable = [int(x) - 1 for x in r.get("remote_evidence_lines", r.get("evidence_lines", []))
                      if (int(x) - 1) not in local]
        if not acceptable:
            continue
        out.append(_sample_record(
            r["index"], "dependency", prep["lines"], r["context"], prep["candidates"],
            acceptable, set(prep["query_names"]), tok, extra={
                "gt": r["gt"], "local": local, "copyable": False,
                "evidence_lines": r.get("evidence_lines", []),
                "candidate_coverage": bool(set(prep["candidates"]) & set(acceptable)),
            }))
    return out


def eval_rows(samples: list[dict], tok, model: W5C.LinearRanker,
              budgets=BUDGETS, methods=METHODS) -> list[dict]:
    out = []
    for s in samples:
        m = {}
        acceptable = set(s["acceptable"])
        prepared = {"lines": s["lines"], "candidates": s["cand"], "features": s["feats"],
                    "legacy_candidates": [i for i in C.lexical_candidates(
                        s["context"], sorted(s["tnames"]))
                        if i not in set(s.get("local", []))]}
        line_positions = line_token_positions(tok, s["context"])
        for b in budgets:
            m[str(b)] = {}
            for method in methods:
                order = W5C.order_for_method(prepared, method, model)
                selected, selected_tokens = W5C.select_by_token_positions(
                    order, line_positions, int(b))
                cost = len(selected_tokens)
                sel = set(selected)
                rank = None
                for pos, line in enumerate(order, 1):
                    if line in acceptable:
                        rank = pos
                        break
                m[str(b)][method] = {
                    "selected": sorted(i + 1 for i in sel), "cost": int(cost),
                    "hit": bool(sel & acceptable),
                    "recall": len(sel & acceptable) / len(acceptable) if acceptable else 0.0,
                    "rank": rank,
                }
        # Use the full-context token positions, not standalone line tokenization.
        acc_costs = [len(line_positions[i]) for i in acceptable
                     if i in set(s["cand"])]
        out.append({"index": s["index"], "source": s.get("source"),
                    "copyable": s.get("copyable"),
                    "acceptable": [i + 1 for i in sorted(acceptable)],
                    "candidate_coverage": bool(set(s["cand"]) & acceptable),
                    "n_candidates": len(s["cand"]),
                    "min_acceptable_cost": min(acc_costs) if acc_costs else None,
                    "metrics": m})
    return out


def aggregate(rows: list[dict], budget: int, method: str) -> dict:
    vals = [r["metrics"][str(budget)][method] for r in rows]
    n = len(vals)
    return {
        "n": n,
        "hit_rate": sum(1 for v in vals if v["hit"]) / n if n else 0.0,
        "line_recall": sum(v["recall"] for v in vals) / n if n else 0.0,
        "mean_cost": sum(v["cost"] for v in vals) / n if n else 0.0,
    }


def paired_hit(rows: list[dict], a: str, b: str, budget: int = MAIN_BUDGET) -> dict:
    wins = losses = ties = 0
    for r in rows:
        ah = r["metrics"][str(budget)][a]["hit"]
        bh = r["metrics"][str(budget)][b]["hit"]
        if bh and not ah:
            wins += 1
        elif ah and not bh:
            losses += 1
        else:
            ties += 1
    return {"wins": wins, "losses": losses, "ties": ties,
            "p": core.mcnemar_exact(wins, losses)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=W5 / "results" / "lcc_rank_data_w5")
    ap.add_argument("--sample", type=Path,
                    default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--csv", type=Path,
                    default=W4 / "annotations" / "lcc" / "LCC_Sample_Verification_ZH.csv")
    ap.add_argument("--dep-manifest", type=Path,
                    default=W5 / "manifests" / "lcc" / "W5_Dependency_Benchmark_Dev.json")
    ap.add_argument("--dep-sample", type=Path,
                    default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--out", type=Path, default=W5 / "results" / "lcc_ranker_w5.json")
    ap.add_argument("--report", type=Path, default=W5 / "docs" / "lcc" / "LCC_Ranker_v2.md")
    ap.add_argument("--epochs", type=int, default=400)
    ap.add_argument("--lr", type=float, default=0.05)
    ap.add_argument("--l2", type=float, default=1e-3)
    ap.add_argument("--neg-cap", type=int, default=50)
    ap.add_argument("--no-class-weight", action="store_true")
    ap.add_argument("--local-tokens", type=int, default=64)
    a = ap.parse_args()

    tok = core.load_tokenizer()
    train = load_split(a.data / "train.jsonl", tok, a.local_tokens)
    val = load_split(a.data / "val.jsonl", tok, a.local_tokens)
    test = load_split(a.data / "test.jsonl", tok, a.local_tokens)
    if not train:
        raise SystemExit("no training rows; run: python w5_rank_data.py "
                         "--week4-data ../week4/results/lcc_rank_data_v2 "
                         "--out results/lcc_rank_data_w5")
    dev = load_reviewed(a.sample, a.csv, tok, a.local_tokens) if a.sample.exists() and a.csv.exists() else []
    dep = (load_dep_benchmark(a.dep_manifest, a.dep_sample, tok, a.local_tokens)
           if a.dep_manifest.exists() and a.dep_sample.exists() else [])

    def build_train(samples, neg_cap):
        X, y = [], []
        for s in samples:
            accept = set(s["acceptable"])
            pos = [k for k, i in enumerate(s["cand"]) if i in accept]
            neg = [k for k, i in enumerate(s["cand"]) if i not in accept]
            if not pos or not neg:
                continue
            if len(neg) > neg_cap:
                rng = np.random.default_rng(20261216 + int(s["index"]))
                neg = rng.choice(neg, size=neg_cap, replace=False).tolist()
            for k in pos:
                X.append(s["feats"][k]); y.append(1.0)
            for k in neg:
                X.append(s["feats"][k]); y.append(0.0)
        return np.asarray(X, dtype=float), np.asarray(y, dtype=float)

    X, y = build_train(train, a.neg_cap)
    if len(y) == 0 or y.sum() == 0:
        raise SystemExit("training labels are empty")
    model = fit_logistic(X, y, a.epochs, a.lr, a.l2,
                         class_weight=not a.no_class_weight)

    splits = {"train": train, "val": val, "test": test, "dev": dev, "dep": dep}
    eval_splits = {name: eval_rows(rows, tok, model) for name, rows in splits.items() if rows}

    summary = {
        "data": relpath(a.data), "train_rows": len(train), "val_rows": len(val),
        "test_rows": len(test), "dev_rows": len(dev), "dep_rows": len(dep),
        "main_budget": MAIN_BUDGET, "budgets": {},
        "model": model.to_dict(),
        "features": list(W5C.FEATURES),
        "intercept_design": "separate scalar bias; standardised feature matrix contains no constant column",
        "candidate_version": "v2_exact",
        "reuse_note": ("Week-5 ranking data reuses the observed Week-4 split; test metrics "
                       "are re-test/diagnostic and keep all source test rows."),
        "candidate_coverage": {
            name: (sum(1 for r in rows if r["candidate_coverage"]) / len(rows) if rows else None)
            for name, rows in eval_splits.items()},
        "command": " ".join([Path(sys.executable).name] + sys.argv),
    }
    for split_name, rows in eval_splits.items():
        summary["budgets"][split_name] = {}
        for b in BUDGETS:
            summary["budgets"][split_name][str(b)] = {
                m: aggregate(rows, b, m) for m in METHODS}

    summary["paired_hit"] = {}
    for split_name, rows in eval_splits.items():
        summary["paired_hit"][split_name] = {
            "learned_vs_lexical_v2": paired_hit(rows, "lexical_v2", "learned"),
            "learned_vs_distance": paired_hit(rows, "distance", "learned"),
            "distance_vs_lexical_v2": paired_hit(rows, "lexical_v2", "distance"),
            "lexical_v2_vs_legacy_lexical": paired_hit(rows, "lexical", "lexical_v2"),
        }

    out = {"summary": summary, **{name: rows for name, rows in eval_splits.items()}}
    write_json(a.out, out)

    def pct(x):
        return f"{x:.3f}"

    lines_md = ["# LCC v2 ranker: exact lexical pool + separate intercept", "",
                f"Data: `{relpath(a.data)}`; command: `{summary['command']}`.", "",
                "Features: exact identifier matches, definition-of-match, normalised distance, line token cost; "
                "bias is a separate, unpenalised scalar (Week-4's constant feature column bug is fixed).", "",
                f"Train rows: {len(train)}; val: {len(val)}; test: {len(test)}; "
                f"reviewed dev: {len(dev)}; dependency benchmark: {len(dep)}.", ""]
    for title, split_name in (("Re-test held-out (reused Week-4 internal test split; pool misses included)", "test"),
                              ("Reviewed dev (30-row sheet, remote evidence rows)", "dev"),
                              ("Non-copy dependency benchmark", "dep")):
        lines_md += ["", f"## {title}", ""]
        if split_name not in eval_splits:
            lines_md.append("(not available)")
            continue
        cover = summary["candidate_coverage"].get(split_name)
        if cover is not None:
            lines_md += [
                f"Pool coverage: {pct(cover)} "
                f"({sum(1 for r in eval_splits[split_name] if r['candidate_coverage'])}/"
                f"{len(eval_splits[split_name])}).", ""]
        lines_md += ["| method | hit rate | line recall | mean cost |",
                     "|---|---:|---:|---:|"]
        for m in METHODS:
            s = summary["budgets"][split_name][str(MAIN_BUDGET)][m]
            lines_md.append(f"| {m} | {pct(s['hit_rate'])} | {pct(s['line_recall'])} | {s['mean_cost']:.1f} |")
    lines_md += ["", "## Supplementary budgets (internal held-out test)", "",
                 "| budget | method | hit rate | line recall | mean cost |",
                 "|---:|---|---:|---:|---:|"]
    for b in BUDGETS:
        for m in METHODS:
            if "test" not in eval_splits:
                continue
            s = summary["budgets"]["test"][str(b)][m]
            lines_md.append(f"| {b} | {m} | {pct(s['hit_rate'])} | {pct(s['line_recall'])} | {s['mean_cost']:.1f} |")
    lines_md += ["", "## Paired sample-hit comparisons at 64", "",
                 "| split | comparison | wins | losses | ties | exact p |",
                 "|---|---|---:|---:|---:|---:|"]
    for split_name in eval_splits:
        for comp, label in (
                ("learned_vs_lexical_v2", "learned vs lexical_v2"),
                ("learned_vs_distance", "learned vs distance"),
                ("distance_vs_lexical_v2", "distance vs lexical_v2"),
                ("lexical_v2_vs_legacy_lexical", "lexical_v2 vs legacy lexical")):
            d = summary["paired_hit"][split_name][comp]
            lines_md.append(f"| {split_name} | {label} | {d['wins']} | {d['losses']} | "
                            f"{d['ties']} | {d['p']:.4g} |")
    lines_md += ["", "## Notes", "",
                 "- Training/validation rows are kept only when the Week-5 pool has at least one positive "
                 "and one negative candidate; the test split keeps every Week-4 test row, including rows "
                 "whose correct evidence does not enter the pool (they remain misses in the denominator).",
                 "- Week 5 reuses the already-observed Week-4 row split; test numbers are a re-test/diagnostic "
                 "comparison, not a new independent test set.",
                 "- The 30 reviewed rows are development/regression data, never training data.",
                 "- `lexical` is the Week-4 substring-matching baseline and is retained for comparison; "
                 "`lexical_v2` is the exact-identifier pool used by the learned ranker.",
                 "- Budgets charge actual token positions from the full-context tokenization; selected "
                 "line token positions are never allowed to exceed the declared budget.",
                 "- The dependency benchmark contains reviewed non-copy rows and is used only for evaluation."]
    a.report.parent.mkdir(parents=True, exist_ok=True)
    a.report.write_text("\n".join(lines_md) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"train": len(train), "val": len(val), "test": len(test),
                      "dev": len(dev), "dep": len(dep),
                      "weights": dict(zip(W5C.FEATURES, model.w)), "bias": model.b,
                      "test64": (summary["budgets"].get("test", {}).get(str(MAIN_BUDGET)) if "test" in eval_splits else None)},
                     indent=2))
    print("wrote", a.out, "and", a.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
