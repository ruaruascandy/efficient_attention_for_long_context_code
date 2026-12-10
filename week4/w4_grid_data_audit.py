"""Audit the two-batch numbering grid before any GPU run.

Checks:
  * b1 and b2 original bases have disjoint generator-seed sets;
  * every defslot/permuted directory has the same 1,440 ids as its original;
  * slot, answer, token length, actual gap and gold span are unchanged;
  * numbering manifests point at the corresponding original data hash.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def slot(row: dict) -> int:
    start = int(row["gold_static_spans"][0][0])
    return row["code"][:start].count("\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, default=Path("results/grid"))
    ap.add_argument("--batches", nargs="+", default=["b1", "b2"])
    ap.add_argument("--namings", nargs="+", default=["n", "d"])
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    failures = []
    seeds = {}
    reports = {}
    for batch in a.batches:
        for naming in a.namings:
            root = a.data_root / batch / naming
            src_path = root / "original" / "layout_test.jsonl"
            if not src_path.exists():
                failures.append({"where": str(src_path), "error": "missing original"})
                continue
            src_rows = rows(src_path)
            src = {r["id"]: r for r in src_rows}
            seeds[(batch, naming)] = {int(r["seed"]) for r in src_rows}
            for numbering in ("defslot", "permuted"):
                d = root / numbering
                path = d / "layout_test.jsonl"
                man_path = d / "manifest.json"
                if not path.exists() or not man_path.exists():
                    failures.append({"where": str(path), "error": "missing variant"})
                    continue
                man = json.loads(man_path.read_text(encoding="utf-8"))
                if man.get("source_sha256") != hashlib.sha256(src_path.read_bytes()).hexdigest():
                    failures.append({"where": str(man_path), "error": "source hash mismatch"})
                vr = rows(path)
                if len(vr) != len(src_rows):
                    failures.append({"where": str(path), "error": f"rows {len(vr)} != {len(src_rows)}"})
                for r in vr:
                    s = src.get(r["id"])
                    if s is None:
                        failures.append({"where": str(path), "id": r["id"], "error": "new id"})
                        continue
                    for key in ("answer", "n_tokens", "distance_tokens"):
                        if r[key] != s[key]:
                            failures.append({"where": str(path), "id": r["id"], "key": key,
                                             "variant": r[key], "source": s[key]})
                    if slot(r) != slot(s):
                        failures.append({"where": str(path), "id": r["id"], "error": "slot changed"})
                    if r["gold_static_spans"] != s["gold_static_spans"]:
                        failures.append({"where": str(path), "id": r["id"], "error": "gold span changed"})
                    if r["source_id"] != s["id"]:
                        failures.append({"where": str(path), "id": r["id"], "error": "source_id"})
            reports[f"{batch}/{naming}"] = {"rows": len(src_rows),
                                            "bases": len({r["base_program_id"] for r in src_rows}),
                                            "seeds": len(seeds[(batch, naming)])}
    # n/d originals: same programs, slot, answer, tokens and gap; only prefixes differ.
    for batch in a.batches:
        npath = a.data_root / batch / "n" / "original" / "layout_test.jsonl"
        dpath = a.data_root / batch / "d" / "original" / "layout_test.jsonl"
        if npath.exists() and dpath.exists():
            nr = {r["id"]: r for r in rows(npath)}
            dr = {r["id"]: r for r in rows(dpath)}
            if set(nr) != set(dr):
                failures.append({"where": str(batch), "error": "n/d id sets differ"})
            for rid in set(nr) & set(dr):
                for key in ("answer", "n_tokens", "distance_tokens"):
                    if nr[rid][key] != dr[rid][key]:
                        failures.append({"where": f"{batch}/n-d", "id": rid, "key": key})
                if slot(nr[rid]) != slot(dr[rid]):
                    failures.append({"where": f"{batch}/n-d", "id": rid, "error": "slot"})

    # zero generator-seed overlap between every pair of batches (same naming)
    for naming in a.namings:
        present = [b for b in a.batches if (b, naming) in seeds]
        for i, b1 in enumerate(present):
            for b2 in present[i + 1:]:
                inter = seeds[(b1, naming)] & seeds[(b2, naming)]
                if inter:
                    failures.append({"where": f"seed overlap {b1}/{b2}/{naming}",
                                     "n": len(inter), "examples": sorted(inter)[:5]})
    overlap = {}
    for naming in a.namings:
        present = [b for b in a.batches if (b, naming) in seeds]
        for i, b1 in enumerate(present):
            for b2 in present[i + 1:]:
                inter = seeds[(b1, naming)] & seeds[(b2, naming)]
                overlap[f"{b1}/{b2}/{naming}"] = sorted(inter)
    result = {"passed": not failures, "reports": reports,
              "seed_overlap": overlap, "failures": failures[:100]}
    out = a.out or (a.data_root / "data_audit.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
