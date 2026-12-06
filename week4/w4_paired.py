"""Week-4 paired analysis of the frozen baseline.

The unit of evidence is the twin pair: two programs that differ only in one
remote digit, with different answers. A model that cannot read the remote digit
must give the same answer to both twins, so it can be right on at most one of
them. "pair accuracy" (both twins correct) is therefore the cleanest measure of
whether a visibility pattern kept the evidence usable.

    python w4_paired.py --per-item results/frozen_3b/per_item.csv --out results/frozen_3b

Outputs
    pair_summary.csv  one row per (mode, distance) and per mode overall
    mcnemar.csv       paired exact McNemar between every pair of modes
    pairs.csv         per (pair, mode) twin correctness, for inspection
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import sys
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(PROJECT / "week3"))
import w3_core as core  # noqa: E402


def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-item", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    out = a.out or a.per_item.parent
    out.mkdir(parents=True, exist_ok=True)

    rows = read_rows(a.per_item)
    modes = list(dict.fromkeys(r["mode"] for r in rows))
    distances = sorted({int(r["distance_target"]) for r in rows})

    # (mode, pair_id) -> {twin: row}
    pairs: dict[tuple[str, str], dict[int, dict]] = collections.defaultdict(dict)
    for r in rows:
        pairs[(r["mode"], r["pair_id"])][int(r["twin"])] = r

    # per (mode, distance) and per mode -----------------------------------------
    groups: dict[tuple[str, str], dict] = collections.defaultdict(
        lambda: {"n_inst": 0, "correct": 0, "pairs": 0, "both": 0, "flip": 0, "same": 0})
    pair_rows = []
    incomplete = 0
    for (mode, pid), twins in pairs.items():
        if len(twins) != 2:
            incomplete += 1
            continue
        t0, t1 = twins[0], twins[1]
        c0, c1 = int(t0["correct"]), int(t1["correct"])
        p0, p1 = int(t0["pred"]), int(t1["pred"])
        both = int(c0 and c1)
        flip = int(p0 != p1)
        same = int(p0 == p1)
        key_dist = str(t0["distance_target"])
        for key in ((mode, "all"), (mode, key_dist)):
            g = groups[key]
            g["n_inst"] += 2
            g["correct"] += c0 + c1
            g["pairs"] += 1
            g["both"] += both
            g["flip"] += flip
            g["same"] += same
        pair_rows.append({"mode": mode, "pair_id": pid,
                          "distance_target": t0["distance_target"],
                          "variant": t0["variant"], "base_program_id": t0["base_program_id"],
                          "answer0": t0["gold"], "answer1": t1["gold"],
                          "pred0": p0, "pred1": p1, "correct0": c0, "correct1": c1,
                          "both_correct": both, "pred_flip": flip})

    summary_rows = []
    for (mode, dist), g in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        lo, hi = core.wilson(g["correct"], g["n_inst"])
        plo, phi = core.wilson(g["both"], g["pairs"])
        summary_rows.append({
            "mode": mode, "distance": dist, "n_instances": g["n_inst"],
            "accuracy": g["correct"] / g["n_inst"], "acc_lo": lo, "acc_hi": hi,
            "n_pairs": g["pairs"], "pair_accuracy": g["both"] / g["pairs"],
            "pair_lo": plo, "pair_hi": phi,
            "pred_flip_rate": g["flip"] / g["pairs"],
            "same_pred_rate": g["same"] / g["pairs"],
        })

    with (out / "pair_summary.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys()))
        wr.writeheader()
        for r in summary_rows:
            wr.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})

    # paired McNemar between modes, on instances --------------------------------
    by_inst: dict[str, dict[str, int]] = collections.defaultdict(dict)
    for r in rows:
        by_inst[r["id"]][r["mode"]] = int(r["correct"])
    mcn = []
    for i, ma in enumerate(modes):
        for mb in modes[i + 1:]:
            b = c = 0
            for inst, vals in by_inst.items():
                if ma not in vals or mb not in vals:
                    continue
                if vals[ma] and not vals[mb]:
                    b += 1
                elif vals[mb] and not vals[ma]:
                    c += 1
            p = core.mcnemar_exact(b, c)
            mcn.append({"mode_a": ma, "mode_b": mb, "n": b + c, "a_only": b,
                        "b_only": c, "p_exact": p})
    with (out / "mcnemar.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=["mode_a", "mode_b", "n", "a_only", "b_only", "p_exact"])
        wr.writeheader()
        for r in mcn:
            wr.writerow({**r, "p_exact": f"{r['p_exact']:.3e}"})

    with (out / "pairs.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(pair_rows[0].keys()))
        wr.writeheader()
        wr.writerows(pair_rows)

    # one-screen table ----------------------------------------------------------
    print(f"{'mode':26s} {'n':>5s} {'acc':>6s} {'pair':>6s} {'flip':>6s} {'same':>6s}")
    for r in summary_rows:
        if r["distance"] != "all":
            continue
        print(f"{r['mode']:26s} {r['n_instances']:5d} {r['accuracy']:6.3f} "
              f"{r['pair_accuracy']:6.3f} {r['pred_flip_rate']:6.3f} {r['same_pred_rate']:6.3f}")
    print()
    for dist in distances:
        print(f"-- distance {dist} --")
        for r in summary_rows:
            if r["distance"] != str(dist):
                continue
            print(f"  {r['mode']:26s} n={r['n_instances']:4d} acc={r['accuracy']:.3f} "
                  f"pair={r['pair_accuracy']:.3f} flip={r['pred_flip_rate']:.3f}")
    print()
    print(f"{'mode A':24s} {'mode B':24s} {'a only':>6s} {'b only':>6s} {'p':>9s}")
    for r in mcn:
        print(f"{r['mode_a']:24s} {r['mode_b']:24s} {r['a_only']:6d} {r['b_only']:6d} "
              f"{r['p_exact']:9.2e}")

    if incomplete:
        print(f"note: skipped {incomplete} incomplete twin pairs (use no --limit for the full run)")
    manifest = {
        "per_item": a.per_item.as_posix(), "modes": modes, "incomplete_pairs_skipped": incomplete,
        "distances": distances, "pairs": len(pairs) // max(1, len(modes)),
        "definitions": {
            "accuracy": "fraction of single instances correct",
            "pair_accuracy": "fraction of twin pairs where BOTH are correct; a model blind to the "
                             "remote digit gives the same answer to both twins and scores at most 0.5 "
                             "on single accuracy but 0 on pair accuracy",
            "pred_flip_rate": "fraction of twins where the predicted digit differs",
            "same_pred_rate": "fraction of twins where the prediction is identical",
        },
    }
    (out / "pair_meta.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("\nwrote", out / "pair_summary.csv", ", mcnemar.csv , pairs.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
