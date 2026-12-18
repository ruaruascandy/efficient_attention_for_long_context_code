"""Run the frozen expanded-LCC evaluation configuration on the lab machine.

Stages in ``configs/lcc_expand_v1.json``:
  * ``oracle70``       70 annotated rows, full 31-condition protocol incl. oracle;
  * ``baseline_test200`` 200 unannotated test rows, 29 annotation-free conditions.

Examples (run from week5/):
    export M3="$HOME/models/qwen25coder3b"
    export M7="/scratch/$USER/models/qwen25coder7b"
    export RUN="results/revision_$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$RUN"
    python w5_expand_runner.py --run-dir "$RUN" --models 3b 7b

    # inspect commands/files without loading a model
    python w5_expand_runner.py --run-dir /tmp/check --dry-run --skip-audit
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

W5 = Path(__file__).resolve().parent


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def git_text(args: list[str]) -> str:
    try:
        p = subprocess.run(["git", *args], cwd=W5, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           check=True)
        return p.stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def run_logged(cmd: list[str], log_path: Path | None) -> int:
    print("+", shlex.join(cmd), flush=True)
    if log_path is None:
        return 0
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8", newline="\n") as lf:
        lf.write("$ " + shlex.join(cmd) + "\n")
        lf.flush()
        env = {**os.environ, "PYTHONIOENCODING": "utf-8",
               "PYTHONUNBUFFERED": "1", "TQDM_DISABLE": "1"}
        proc = subprocess.Popen(cmd, cwd=W5, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", bufsize=1,
                                env=env)
        assert proc.stdout is not None
        try:
            for line in proc.stdout:
                print(line, end="", flush=True)
                lf.write(line)
                lf.flush()
            rc = proc.wait()
        finally:
            if proc.poll() is None:
                proc.terminate()
        lf.write(f"[exit {rc}]\n")
        return rc


def parse_model_paths(items: list[str]) -> dict[str, str]:
    out = {}
    for item in items:
        key, sep, value = item.partition("=")
        if not sep or not key.strip() or not value.strip():
            raise SystemExit(f"invalid --model-path {item!r}; expected KEY=PATH")
        out[key.strip()] = value.strip()
    return out


def resolve_model(args, cfg: dict, model_key: str, dry_run: bool,
                  overrides: dict[str, str]) -> str:
    if model_key in overrides:
        return str(Path(overrides[model_key]).expanduser())
    env_name = cfg["models"][model_key]["env"]
    value = os.environ.get(env_name, "")
    if value:
        return value
    # Legacy --m3 / --m7 aliases (kept for the current 3b/7b config).
    legacy_flag = cfg["models"][model_key].get("cli_flag")
    if not legacy_flag:
        stem = model_key[:-1] if model_key.lower().endswith("b") else model_key
        legacy_flag = f"m{stem}"
    if hasattr(args, legacy_flag):
        value = getattr(args, legacy_flag) or ""
        if value:
            return str(Path(value).expanduser())
    if dry_run:
        return f"<${env_name}>"
    raise SystemExit(
        f"missing model for {model_key}: set {env_name} or pass "
        f"--model-path {model_key}=PATH")


def build_eval_cmd(cfg: dict, stage: dict, model_key: str, model_path: str,
                   run_dir: Path, python: str) -> list[str]:
    common = cfg["common"]
    out = run_dir / stage["output_pattern"].format(model=model_key)
    cmd = [python, "w5_lcc_eval_v2.py", "--model", model_path,
           "--sample", str(W5 / stage["sample"]),
           "--tokenizer", str(common["tokenizer"]),
           "--window", str(common["window"]),
           "--local-tokens", str(common["local_tokens"]),
           "--methods", ",".join(common["methods"]),
           "--budgets", *[str(x) for x in common["budgets"]],
           "--variants", *common["variants"],
           "--score", str(common["score"]),
           "--max-tokens", str(common["max_tokens"]),
           "--random-seeds", *[str(x) for x in common.get("random_seeds", [11, 29, 47])],
           "--dtype", str(common["dtype"]),
           "--attn", str(common["attn"]),
           "--out", str(out)]
    if "learned" in common["methods"]:
        cmd += ["--ranker", str(W5 / common["ranker"])]
    if stage.get("no_annotations"):
        cmd += ["--no-annotations"]
    else:
        if not stage.get("annotations"):
            raise SystemExit(f"stage {stage['name']} needs annotations or no_annotations=true")
        cmd += ["--annotations", str(W5 / stage["annotations"])]
        if stage.get("require_annotations"):
            cmd += ["--require-annotations"]
    for pattern in stage.get("condition_include", []):
        cmd += ["--condition-include", pattern]
    for pattern in stage.get("condition_exclude", []):
        cmd += ["--condition-exclude", pattern]
    return cmd


def build_reagg_cmd(cfg: dict, stage: dict, out: Path, python: str) -> list[str]:
    reagg = stage.get("reaggregate", {})
    cmd = [python, "w5_reaggregate.py", str(out / "per_item.csv"),
           str(out / "reports")]
    if reagg.get("no_annotations"):
        cmd += ["--no-annotations"]
    elif reagg.get("allow_missing_annotations"):
        cmd += ["--allow-missing-annotations"]
    if reagg.get("annotations"):
        cmd += ["--annotations", str(W5 / reagg["annotations"])]
    return cmd


def complete(out: Path) -> bool:
    return all((out / p).exists() for p in (
        "metrics.json", "summary.csv", "per_item.csv",
        "reports/summary_by_subset.csv", "reports/paired_nll.csv"))


def per_item_records(out: Path) -> int:
    path = out / "per_item.csv"
    if not path.exists():
        return -1
    with path.open(encoding="utf-8", newline="") as fh:
        return sum(1 for _ in csv.DictReader(fh))


def check_metrics(out: Path, stage: dict) -> dict:
    m = load_json(out / "metrics.json")
    with (out / "per_item.csv").open(encoding="utf-8", newline="") as fh:
        records = sum(1 for _ in csv.DictReader(fh))
    checks = {
        "instances": int(m.get("instances", -1)),
        "conditions": len(m.get("condition_labels", [])),
        "records": records,
        "skipped": len(m.get("skipped", [])),
        "expected_instances": stage.get("expected_instances"),
        "expected_conditions": stage.get("expected_conditions"),
        "expected_records": stage.get("expected_records"),
    }
    for key, exp_key in (("instances", "expected_instances"),
                         ("conditions", "expected_conditions"),
                         ("records", "expected_records")):
        if checks[exp_key] is not None and checks[key] != checks[exp_key]:
            raise SystemExit(
                f"{out}: {key}={checks[key]} but config expects {checks[exp_key]}")
    if checks["skipped"]:
        raise SystemExit(f"{out}: evaluator reported {checks['skipped']} skipped rows")
    return checks


def pack_versions() -> dict:
    out = {"python": sys.version.split()[0], "platform": platform.platform()}
    for name in ("torch", "transformers"):
        if importlib.util.find_spec(name):
            try:
                mod = __import__(name)
                out[name] = getattr(mod, "__version__", "")
            except Exception:  # noqa: BLE001
                pass
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=W5 / "configs" / "lcc_expand_v1.json")
    ap.add_argument("--run-dir", type=Path, default=None)
    ap.add_argument("--models", nargs="+", default=None,
                    help="model keys from config, e.g. 3b 7b")
    ap.add_argument("--stage", nargs="+", default=None,
                    help="stage names from config, or 'all'")
    ap.add_argument("--m3", default="")
    ap.add_argument("--m7", default="")
    ap.add_argument("--model-path", action="append", default=[],
                    metavar="KEY=PATH",
                    help="override a model path, e.g. --model-path 3b=/path")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="re-run stages even if complete outputs exist")
    ap.add_argument("--skip-audit", action="store_true")
    a = ap.parse_args()

    cfg = load_json(a.config)
    stage_by_name = {s["name"]: s for s in cfg["stages"]}
    models = a.models or list(cfg["models"])
    unknown = [m for m in models if m not in cfg["models"]]
    if unknown:
        raise SystemExit(f"unknown model keys: {unknown}")
    if a.stage:
        if "all" in a.stage:
            stages = [s["name"] for s in cfg["stages"]]
        else:
            stages = a.stage
        missing = [s for s in stages if s not in stage_by_name]
        if missing:
            raise SystemExit(f"unknown stages: {missing}")
    else:
        stages = [s["name"] for s in cfg["stages"]]

    run_dir = a.run_dir
    if run_dir is None:
        env_run = os.environ.get("RUN", "")
        if env_run:
            run_dir = Path(env_run)
        else:
            raise SystemExit("set --run-dir or RUN")
    run_dir = run_dir.expanduser().resolve()

    # File and audit preflight.  Audit reads the dev30 sample and the
    # selected_270 sample too, even when only one stage is requested.
    missing_files = []
    for name in stages:
        stage = stage_by_name[name]
        sample = W5 / stage["sample"]
        if not sample.exists():
            missing_files.append(str(sample))
        if stage.get("annotations"):
            ann = W5 / stage["annotations"]
            if not ann.exists():
                missing_files.append(str(ann))
    ranker = W5 / cfg["common"]["ranker"]
    if "learned" in cfg["common"]["methods"] and not ranker.exists():
        missing_files.append(str(ranker))
    audit_ref = W5 / cfg.get("audit_report", "manifests/lcc/LCC_Expand_Audit.json")
    audit_out = run_dir / "audit_report.json"
    audit_required = [W5 / p for p in cfg.get("audit_required_files", [])]
    if not a.skip_audit:
        missing_files.extend(str(p) for p in audit_required if not p.exists())
        if not audit_ref.exists():
            missing_files.append(str(audit_ref))
    if missing_files:
        raise SystemExit("missing required files:\n  " + "\n  ".join(missing_files))

    audit_info = None
    if not a.skip_audit:
        if a.dry_run:
            print("+", shlex.join([a.python, "w5_lcc_audit.py", "--out", str(audit_out)]))
            ref = load_json(audit_ref)
            if ref.get("status") != "ok":
                raise SystemExit("committed audit reference is not ok: " + str(audit_ref))
            audit_info = {"status": ref.get("status"), "mode": "dry_run_reference",
                          "reference": str(audit_ref),
                          "reference_sha256": sha256_file(audit_ref)}
        else:
            rc = run_logged([a.python, "w5_lcc_audit.py", "--out", str(audit_out)],
                            run_dir / "audit.log")
            if rc != 0:
                raise SystemExit(f"audit failed with exit {rc}")
            fresh = load_json(audit_out)
            if fresh.get("status") != "ok":
                raise SystemExit("fresh dedup/annotation audit is not ok; see " + str(audit_out))
            ref = load_json(audit_ref)
            if ref.get("status") != "ok":
                raise SystemExit("committed audit reference is not ok: " + str(audit_ref))
            matches = ref.get("file_sha256") == fresh.get("file_sha256")
            if not matches:
                raise SystemExit(
                    "fresh audit file hashes differ from the committed reference; "
                    "the local raw sample/annotations files do not match the "
                    f"validated dataset. Fresh report: {audit_out}; reference: {audit_ref}")
            audit_info = {"status": fresh.get("status"), "report": str(audit_out),
                          "sha256": sha256_file(audit_out),
                          "reference": str(audit_ref),
                          "reference_sha256": sha256_file(audit_ref),
                          "matches_reference_file_hashes": True}

    model_overrides = parse_model_paths(a.model_path)
    models_resolved = {m: resolve_model(a, cfg, m, a.dry_run, model_overrides)
                       for m in models}
    plans = []
    for name in stages:
        stage = stage_by_name[name]
        for model_key in models:
            out = run_dir / stage["output_pattern"].format(model=model_key)
            eval_cmd = build_eval_cmd(cfg, stage, model_key,
                                      models_resolved[model_key], run_dir, a.python)
            reagg_cmd = build_reagg_cmd(cfg, stage, out, a.python)
            preflight_out = run_dir / f"preflight_{name}.json"
            preflight_cmd = eval_cmd + ["--preflight-only", "--preflight-out",
                                        str(preflight_out)]
            plans.append({"stage": name, "model": model_key, "out": str(out),
                          "eval_cmd": eval_cmd, "reagg_cmd": reagg_cmd,
                          "finalize_cmd": eval_cmd + ["--finalize-only"],
                          "preflight_cmd": preflight_cmd,
                          "preflight_out": str(preflight_out)})
    if a.dry_run:
        print(json.dumps({
            "config": str(a.config), "config_id": cfg["config_id"],
            "models": models_resolved, "plans": plans,
        }, ensure_ascii=False, indent=2))
        return 0

    run_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = run_dir / "run_manifest.json"
    history = []
    if manifest_path.exists():
        old = load_json(manifest_path)
        history = list(old.get("history", []))
        snapshot = {k: v for k, v in old.items() if k != "history"}
        if snapshot.get("plans") or snapshot.get("executed"):
            history.append(snapshot)
    manifest = {
        "runner": "week5/w5_expand_runner.py",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "config_path": str(a.config.resolve()),
        "config_id": cfg["config_id"],
        "config_sha256": sha256_file(a.config),
        "config": cfg,
        "models": models_resolved,
        "model_overrides": model_overrides,
        "git_commit": git_text(["rev-parse", "HEAD"]),
        "git_status": git_text(["status", "--short"]),
        "versions": pack_versions(),
        "audit": audit_info,
        "preflight": {},
        "history": history,
        "plans": plans,
        "executed": [],
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")

    # CPU preflight before any GPU work.  This uses the evaluator's exact row
    # admission and condition construction, so boundary/remote_map/annotation
    # problems fail now instead of after hours of inference.
    preflight_results = {}
    for name in stages:
        stage = stage_by_name[name]
        plan0 = next(p for p in plans if p["stage"] == name)
        pf_path = Path(plan0["preflight_out"])
        rc = run_logged(plan0["preflight_cmd"], run_dir / f"preflight_{name}.log")
        if rc != 0:
            manifest["preflight"] = preflight_results
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
            raise SystemExit(f"preflight failed for stage {name}: exit {rc}")
        pf = load_json(pf_path)
        pf_errors = []
        if not pf.get("ok"):
            pf_errors.append("preflight ok != true")
        if pf.get("skipped"):
            pf_errors.append(f"skipped rows: {pf.get('skipped')}")
        if stage.get("expected_instances") is not None and int(pf.get("n_rows", -1)) != int(stage["expected_instances"]):
            pf_errors.append(f"n_rows={pf.get('n_rows')} expected {stage['expected_instances']}")
        if stage.get("expected_conditions") is not None:
            exp = int(stage["expected_conditions"])
            dist = {int(k) for k in pf.get("condition_count_distribution", {})}
            if dist != {exp}:
                pf_errors.append(f"condition count distribution {pf.get('condition_count_distribution')} expected {exp}")
            if len(pf.get("condition_labels", [])) != exp:
                pf_errors.append(f"{len(pf.get('condition_labels', []))} condition labels expected {exp}")
        if pf_errors:
            manifest["preflight"][name] = {
                "ok": False, "errors": pf_errors, "report": str(pf_path),
                "skipped": pf.get("skipped", []),
            }
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
            raise SystemExit(f"preflight check failed for {name}: " + "; ".join(pf_errors))
        preflight_results[name] = {
            "ok": True, "report": str(pf_path),
            "n_rows": pf.get("n_rows"),
            "n_annotated": pf.get("n_annotated"),
            "n_unannotated": pf.get("n_unannotated"),
            "condition_count_distribution": pf.get("condition_count_distribution"),
            "n_condition_labels": len(pf.get("condition_labels", [])),
            "random_seeds": pf.get("random_seeds"),
        }
    manifest["preflight"] = preflight_results
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")

    for name in stages:
        stage = stage_by_name[name]
        for model_key in models:
            plan = next(p for p in plans if p["stage"] == name and p["model"] == model_key)
            out = Path(plan["out"])
            if out.exists() and not a.force:
                if complete(out):
                    print(f"[skip] {out} already complete")
                    manifest["executed"].append({**plan, "status": "skipped_complete"})
                    manifest_path.write_text(
                        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
                    continue
                if not ((out / "metrics.json").exists() and (out / "summary.csv").exists()):
                    expected = stage.get("expected_records")
                    got = per_item_records(out)
                    if expected is None or got != int(expected):
                        raise SystemExit(
                            f"partial/incomplete output exists: {out} "
                            f"(per_item records={got}, expected={expected}); "
                            "use a new RUN or --force")
                    print(f"[finalize] {out / 'per_item.csv'} contains {got} records; "
                          "rebuilding metrics.json/summary.csv")
            if out.exists() and a.force:
                shutil.rmtree(out)

            log_path = out / "run.log"
            if (out / "metrics.json").exists() and (out / "summary.csv").exists() and not a.force:
                print(f"[reuse eval] {out / 'metrics.json'} exists")
                eval_rc = 0
            elif (out / "per_item.csv").exists() and stage.get("expected_records") is not None \
                    and per_item_records(out) == int(stage["expected_records"]):
                eval_rc = run_logged(plan["finalize_cmd"], log_path)
            else:
                eval_rc = run_logged(plan["eval_cmd"], log_path)
            if eval_rc != 0:
                manifest["executed"].append({**plan, "status": f"eval_exit_{eval_rc}"})
                manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
                raise SystemExit(f"evaluation failed for {name}/{model_key}: exit {eval_rc}")
            checks = check_metrics(out, stage)

            reports = out / "reports"
            if reports.exists():
                shutil.rmtree(reports)
            reagg_rc = run_logged(plan["reagg_cmd"], log_path)
            if reagg_rc != 0:
                manifest["executed"].append({**plan, "status": f"reagg_exit_{reagg_rc}"})
                manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
                raise SystemExit(f"reaggregation failed for {name}/{model_key}: exit {reagg_rc}")
            if not complete(out):
                raise SystemExit(f"post-run completeness check failed: {out}")
            manifest["executed"].append({**plan, "status": "ok", "checks": checks})
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    print(f"all requested stages complete: {run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
