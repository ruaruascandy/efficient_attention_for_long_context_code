"""CPU linear ranker over a frozen prefix-only lexical candidate pool.

The 30 LCC validation samples are a development/regression set and are never used
for training. Training data comes from the internal split of the official LCC
test split, built by lcc_rank_data.py; the current v2 split groups rows by shared
normalized 20-line shingles before splitting. The candidate pool is frozen from
results/lcc_coverage.json (dev) or from the internal train file; the model only
permutes it. All methods call the same select() with a 64-token remote budget
(other budgets are supplementary).

    cd week4
    python lcc_rank_data.py --n 10000 --split test --start 0 --batch 100 --sleep 2 \
      --out results/lcc_rank_data_v2
    python lcc_ranker.py

Features: full-identifier matches with the last-64-token code, distance to the
completion point, whether the line defines a matched name, and line token cost.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

W4 = Path(__file__).resolve().parent
sys.path.insert(0, str(W4))
import lcc_coverage as C  # noqa: E402
import w3_core as core  # noqa: E402

BUDGETS = C.BUDGETS
MAIN_BUDGET = 64
IDENT = re.compile(r"[A-Za-z_]\w*")


def tail_names(tok, ctx: str) -> list[str]:
    ids = tok.encode(ctx, add_special_tokens=False)
    if isinstance(ids, dict):
        ids = ids["input_ids"]
    return C.names(tok.decode(ids[-64:]))


def line_features(line: str, i: int, lines: list[str], tnames: set[str], tok) -> list[float]:
    ids = set(IDENT.findall(line))
    matches = len(ids & tnames)
    m = C.ASSIGN.match(line) or C.DEF.match(line) or C.CLASS.match(line)
    defines = 1.0 if (m and m.group(1) in tnames) else 0.0
    last = max(1, len(lines) - 1)
    return [1.0, float(matches), defines, (last - i) / last,
            float(C.line_tokens(tok, line))]


def fit_logistic(X: np.ndarray, y: np.ndarray, epochs: int, lr: float, l2: float):
    mean = X.mean(axis=0); std = X.std(axis=0); std[std < 1e-6] = 1.0
    Z = (X - mean) / std
    n = len(Z); pos = max(1, int(y.sum())); neg = max(1, n - pos)
    weight = np.where(y > 0.5, n / (2.0 * pos), n / (2.0 * neg))
    w = np.zeros(Z.shape[1])
    for _ in range(epochs):
        p = 1.0 / (1.0 + np.exp(-(Z @ w)))
        w -= lr * ((Z.T @ ((p - y) * weight)) / n + l2 * w)
    return w, mean, std


def order_learned(feats: np.ndarray, w, mean, std) -> list[int]:
    score = ((feats - mean) / std) @ w
    return sorted(range(len(feats)), key=lambda k: (-score[k], k))


def order_distance(feats: np.ndarray) -> list[int]:
    # feature index 3 is (last - i) / last; nearer completion is smaller
    return sorted(range(len(feats)), key=lambda k: (feats[k][3], k))


def mcnemar_exact(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))


def evaluate(s: dict, lines: list[str], tok, w, mean, std, budget: int) -> dict:
    cand = s["cand"]  # 0-based
    acc = set(s["acceptable"])
    feats = s["feats"]
    out = {}
    orders = {
        "lexical": list(range(len(cand))),
        "distance": order_distance(feats),
        "learned": order_learned(feats, w, mean, std),
    }
    for name, order in orders.items():
        sel, cost = C.select([cand[k] for k in order], tok, lines, budget)
        sel = set(sel)
        hit = bool(sel & acc)
        recall = len(sel & acc) / len(acc) if acc else 0.0
        out[name] = {"selected": sorted(i + 1 for i in sel), "cost": cost,
                     "hit": hit, "recall": recall}
    return out


def load_dev(args, tok):
    rows = [json.loads(l) for l in args.sample.read_text(encoding="utf-8").splitlines()]
    sample = {r["index"]: r for r in rows}
    verdicts = {r["index"]: r for r in csv.DictReader(io.StringIO(args.csv.read_text(encoding="utf-8-sig")))}
    cov = {r["index"]: r for r in json.loads(args.coverage.read_text(encoding="utf-8"))["rows"]}
    out = []
    for idx, r in sample.items():
        c = cov.get(idx)
        if not c:
            continue
        lines = r["context"].splitlines()
        local = set(i - 1 for i in c["local_lines"])
        cand = [i - 1 for i in c["lex_candidates"]]
        v = verdicts[str(idx)]
        gold = [i - 1 for i in C.parse_evidence(v["evidence_lines"]) if 1 <= i <= len(lines)]
        copy_lines = [i for i, ln in enumerate(lines) if ln.strip() == r["gt"].strip()]
        if v["verdict_copyable"] == "yes" and copy_lines:
            acceptable = [i for i in copy_lines if i not in local]
        else:
            acceptable = [i for i in gold if i not in local]
        tnames = set(tail_names(tok, r["context"]))
        feats = np.array([line_features(lines[i], i, lines, tnames, tok) for i in cand])
        out.append({"index": idx, "lines": lines, "gt": r["gt"], "cand": cand,
                    "local": local, "acceptable": acceptable, "feats": feats})
    return out


def load_split(path: Path, tok):
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        lines = r["context"].splitlines()
        cand = [i - 1 for i in r["candidates"]]
        local = set(i - 1 for i in r.get("local_lines", []))
        labels = r["labels"]
        acc = [i for i, y in zip(cand, labels) if y]
        tnames = set(tail_names(tok, r["context"]))
        feats = np.array([line_features(lines[i], i, lines, tnames, tok) for i in cand])
        out.append({"index": r["index"], "source": r["source"], "lines": lines,
                    "gt": r["gt"], "cand": cand, "local": local,
                    "acceptable": acc, "feats": feats})
    return out


def build_train(samples, neg_cap: int):
    X, y = [], []
    for s in samples:
        pos = [k for k, i in enumerate(s["cand"]) if i in set(s["acceptable"])]
        neg = [k for k, i in enumerate(s["cand"]) if i not in set(s["acceptable"])]
        if not pos or not neg:
            continue
        if len(neg) > neg_cap:
            rng = np.random.default_rng(20261207 + s["index"])
            neg = rng.choice(neg, size=neg_cap, replace=False).tolist()
        for k in pos:
            X.append(s["feats"][k]); y.append(1.0)
        for k in neg:
            X.append(s["feats"][k]); y.append(0.0)
    return np.array(X), np.array(y)


def aggregate(rows, budget: int, key: str):
    vals = [r["metrics"][str(budget)][key] for r in rows]
    n = len(vals)
    return {"n": n, "hit_rate": sum(1 for v in vals if v["hit"]) / n if n else 0.0,
            "line_recall": sum(v["recall"] for v in vals) / n if n else 0.0,
            "mean_cost": sum(v["cost"] for v in vals) / n if n else 0.0}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=Path, default=W4 / "results" / "lcc_sample_30" / "sample.jsonl")
    ap.add_argument("--csv", type=Path, default=W4 / "annotations" / "lcc" / "LCC_Sample_Verification_ZH.csv")
    ap.add_argument("--coverage", type=Path, default=W4 / "results" / "lcc_coverage.json")
    ap.add_argument("--data", type=Path, default=W4 / "results" / "lcc_rank_data_v2")
    ap.add_argument("--out", type=Path, default=W4 / "results" / "lcc_ranker.json")
    ap.add_argument("--report", type=Path, default=W4 / "docs" / "lcc" / "LCC_Ranker_Report.md")
    ap.add_argument("--epochs", type=int, default=400)
    ap.add_argument("--lr", type=float, default=0.05)
    ap.add_argument("--l2", type=float, default=1e-3)
    ap.add_argument("--neg-cap", type=int, default=50)
    a = ap.parse_args()

    tok = core.load_tokenizer()
    train = load_split(a.data / "train.jsonl", tok)
    val = load_split(a.data / "val.jsonl", tok)
    test = load_split(a.data / "test.jsonl", tok)
    dev = load_dev(a, tok)
    if not train:
        raise SystemExit("no training rows; run: python lcc_rank_data.py --n 400")

    def local_billed(s):
        return sum(C.line_tokens(tok, s["lines"][i]) for i in s["local"])
    local_costs = [local_billed(s) for s in train + val + test + dev if s.get("local")]
    local_min = min(local_costs) if local_costs else None
    local_max = max(local_costs) if local_costs else None

    X, y = build_train(train, a.neg_cap)
    if not len(y) or y.sum() == 0:
        raise SystemExit("training labels are empty")
    w, mean, std = fit_logistic(X, y, a.epochs, a.lr, a.l2)

    def eval_rows(samples):
        out = []
        for s in samples:
            if not s["acceptable"]:
                continue
            m = {}
            for b in BUDGETS:
                m[str(b)] = evaluate(s, s["lines"], tok, w, mean, std, b)
            acc_costs = [C.line_tokens(tok, s["lines"][i])
                         for i in s["acceptable"] if i in set(s["cand"])]
            out.append({"index": s["index"], "source": s.get("source"),
                        "acceptable": [i + 1 for i in s["acceptable"]],
                        "candidate_coverage": bool(set(s["acceptable"]) & set(s["cand"])),
                        "min_acceptable_cost": min(acc_costs) if acc_costs else None,
                        "metrics": m})
        return out

    dev_rows = eval_rows(dev)
    test_rows = eval_rows(test)
    val_rows = eval_rows(val)

    def val_diag(s):
        acc = set(s["acceptable"])
        orders = {"lexical": list(range(len(s["cand"]))),
                  "distance": order_distance(s["feats"]),
                  "learned": order_learned(s["feats"], w, mean, std)}
        out = {"index": s["index"], "acceptable": [i + 1 for i in acc]}
        for name, order in orders.items():
            sel, cost = C.select([s["cand"][k] for k in order], tok, s["lines"], MAIN_BUDGET)
            ss = set(sel)
            rank = next((pos for pos, k in enumerate(order, 1) if s["cand"][k] in acc), None)
            out[name] = {"selected": [[s["cand"][k] + 1, round(float(s["feats"][k][3]), 3)]
                                      for k in order if s["cand"][k] in ss],
                         "cost": cost, "hit": bool(ss & acc), "rank": rank}
        return out
    val_disagreements = []
    for s in val:
        if s["acceptable"] and s["cand"]:
            d = val_diag(s)
            if d["distance"]["hit"] != d["learned"]["hit"]:
                val_disagreements.append(d)

    def per_budget(rows, b, method):
        return aggregate(rows, b, method)

    summary = {"train": len(train), "val": len(val), "test": len(test),
               "dev": len(dev_rows), "data": str(a.data),
               "command": " ".join([Path(sys.executable).name] + sys.argv),
               "local_billed_min": local_min, "local_billed_max": local_max,
               "features": ["intercept", "matches", "defines_match", "distance", "tokens"],
               "weights": dict(zip(["intercept", "matches", "defines_match", "distance", "tokens"], w.tolist())),
               "main_budget": MAIN_BUDGET, "budgets": {}}
    for split_name, rows in (("dev", dev_rows), ("val", val_rows), ("test", test_rows)):
        summary["budgets"][split_name] = {}
        for b in BUDGETS:
            summary["budgets"][split_name][str(b)] = {
                m: per_budget(rows, b, m) for m in ("lexical", "distance", "learned")}

    # per-question wins/losses at the main budget
    wins = losses = ties = 0
    for r in dev_rows:
        a64 = r["metrics"][str(MAIN_BUDGET)]["lexical"]
        b64 = r["metrics"][str(MAIN_BUDGET)]["learned"]
        if b64["hit"] and not a64["hit"]:
            wins += 1
        elif a64["hit"] and not b64["hit"]:
            losses += 1
        elif a64["hit"] and b64["hit"]:
            if b64["recall"] > a64["recall"] + 1e-9:
                wins += 1
            elif a64["recall"] > b64["recall"] + 1e-9:
                losses += 1
            else:
                ties += 1
        else:
            ties += 1
    summary["wins_losses_ties_vs_lexical"] = {"win": wins, "loss": losses, "tie": ties}

    def paired_hit(rows, a, b):
        w = l = t = 0
        for r in rows:
            ah = r["metrics"][str(MAIN_BUDGET)][a]["hit"]
            bh = r["metrics"][str(MAIN_BUDGET)][b]["hit"]
            if bh and not ah:
                w += 1
            elif ah and not bh:
                l += 1
            else:
                t += 1
        return {"wins": w, "losses": l, "ties": t, "p": mcnemar_exact(w, l)}

    summary["paired_hit"] = {}
    for split_name, rows in (("dev", dev_rows), ("test", test_rows)):
        summary["paired_hit"][split_name] = {
            "learned_vs_lexical": paired_hit(rows, "lexical", "learned"),
            "learned_vs_distance": paired_hit(rows, "distance", "learned"),
            "distance_vs_lexical": paired_hit(rows, "lexical", "distance"),
        }

    out = {"summary": summary, "dev": dev_rows, "val": val_rows, "test": test_rows,
           "val_disagreements": val_disagreements}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lrange = (f"{local_min}-{local_max}" if local_min is not None else "n/a")
    lines_md = ["# LCC ranker: lexical vs distance vs learned", "",
                f"Data: {a.data}; command: {summary['command']}.", "",
                f"Frozen prefix-only lexical pool; main remote budget {MAIN_BUDGET} tokens; "
                f"free local window is line-expanded ({lrange} line-billed tokens, same for all methods).", "",
                f"Train rows: {len(train)}; val: {len(val)}; test: {len(test)}; dev: {len(dev_rows)}.", "",
                "## Dev set at the main budget (64)", "",
                "| method | hit rate | line recall | mean cost |", "|---|---:|---:|---:|"]
    for m in ("lexical", "distance", "learned"):
        s = summary["budgets"]["dev"][str(MAIN_BUDGET)][m]
        lines_md.append(f"| {m} | {s['hit_rate']:.3f} | {s['line_recall']:.3f} | {s['mean_cost']:.1f} |")
    lines_md += ["", f"Learned vs lexical at 64 (hit, then line recall): win {wins}, loss {losses}, tie {ties}.", "",
                 "## Supplementary budgets (dev)", "",
                 "| budget | method | hit rate | line recall | mean cost |",
                 "|---:|---|---:|---:|---:|"]
    for b in BUDGETS:
        for m in ("lexical", "distance", "learned"):
            s = summary["budgets"]["dev"][str(b)][m]
            lines_md.append(f"| {b} | {m} | {s['hit_rate']:.3f} | {s['line_recall']:.3f} | {s['mean_cost']:.1f} |")
    lines_md += ["", f"## Internal held-out set ({len(test_rows)} rows from LCC test split)", "",
                 "| method | hit rate | line recall | mean cost |", "|---|---:|---:|---:|"]
    if test_rows:
        for m in ("lexical", "distance", "learned"):
            s = summary["budgets"]["test"][str(MAIN_BUDGET)][m]
            lines_md.append(f"| {m} | {s['hit_rate']:.3f} | {s['line_recall']:.3f} | {s['mean_cost']:.1f} |")
    else:
        lines_md.append("| no test rows | - | - | - |")
    fit64 = sum(1 for r in test_rows
                if r["min_acceptable_cost"] is not None and r["min_acceptable_cost"] <= MAIN_BUDGET)
    max_cost = max((r["min_acceptable_cost"] for r in test_rows
                    if r["min_acceptable_cost"] is not None), default=None)
    lines_md += ["", f"Correct candidate fits {MAIN_BUDGET} tokens: {fit64}/{len(test_rows)}; "
                      f"largest minimum cost: {max_cost}.", "",
                 "## Paired sample-hit comparisons at 64", "",
                 "| split | comparison | wins | losses | ties | exact p |",
                 "|---|---|---:|---:|---:|---:|"]
    for split_name in ("dev", "test"):
        for comp, label in (("learned_vs_lexical", "learned vs lexical"),
                            ("learned_vs_distance", "learned vs distance"),
                            ("distance_vs_lexical", "distance vs lexical")):
            d = summary["paired_hit"][split_name][comp]
            lines_md.append(f"| {split_name} | {label} | {d['wins']} | {d['losses']} | {d['ties']} | {d['p']:.4f} |")
    lines_md += ["", "## Internal validation disagreements at 64", "",
                 "Selected lines are shown as line number @ distance; lower distance is nearer completion.", "",
                 "| index | acceptable | distance selected | learned selected | distance rank | learned rank |",
                 "|---:|---|---|---|---:|---:|"]
    for d in val_disagreements:
        ds = "; ".join(f"{x[0]}@{x[1]}" for x in d["distance"]["selected"])
        ls = "; ".join(f"{x[0]}@{x[1]}" for x in d["learned"]["selected"])
        lines_md.append(f"| {d['index']} | {d['acceptable']} | {ds} | {ls} | "
                        f"{d['distance']['rank']} | {d['learned']['rank']} |")
    lines_md += ["", "## Acceptance-style rows (dev)", "",
                 "| index | acceptable | candidate coverage | lexical 64 | distance 64 | learned 64 |",
                 "|---:|---|---|---:|---:|---:|"]
    for r in dev_rows:
        if r["index"] in (2340, 3277, 5224):
            m = r["metrics"]["64"]
            lines_md.append(f"| {r['index']} | {r['acceptable']} | {r['candidate_coverage']} | "
                            f"{m['lexical']['hit']} | {m['distance']['hit']} | {m['learned']['hit']} |")
    lines_md += ["", "## Notes", "",
                 "- The 30 validation samples are development/regression data; they are not used for training.",
                 "- Training rows are automatic copyable cases from the LCC test split; rows are grouped by shared normalized 20-line shingles and split by group hash.",
                 "- The earlier 2,000-row run used only a first-40-line hash; its audit is in docs/lcc/history/LCC_Ranker_2000_Audit.md.",
                 "- Internal held-out rows were filtered for a remote whole-line copy, a positive in the lexical pool, and at least one negative; the fit count above is computed on the current rows.",
                 "- Features are computable before completion: tail identifier matches, definition-of-match, distance, line token cost.",
                 f"- The local window is free but line-expanded; the {lrange} token range is a line-billing convention, not a token-exact window.",
                 "- This is a small pilot; use the internal held-out set as the primary check, not the dev wins/losses."]
    md = "\n".join(lines_md)
    dev_start = md.find("## Dev set")
    int_start = md.find("## Internal held-out")
    paired_start = md.find("## Paired sample-hit")
    if 0 <= dev_start < int_start < paired_start:
        dev_block = md[dev_start:int_start]
        int_block = md[int_start:paired_start].replace(
            "## Internal held-out", "## Primary result: internal held-out", 1)
        md = md[:dev_start] + int_block + dev_block + md[paired_start:]
    a.report.write_text(md + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"train": len(train), "val": len(val), "test": len(test), "dev": len(dev_rows),
                      "dev64": {m: summary["budgets"]["dev"]["64"][m] for m in ("lexical", "distance", "learned")},
                      "wins_losses": summary["wins_losses_ties_vs_lexical"]}, indent=2))
    print("wrote", a.out, "and", a.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
