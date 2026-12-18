"""Week-5 unit tests (no model inference and no training).

    cd week5
    python -m unittest -v test_week5

Tests that need tokenizer files are skipped when the bundled tokenizer is absent.
Mask tests need torch.
"""
from __future__ import annotations

import json
import shutil
import sys
import unittest
from pathlib import Path

W5 = Path(__file__).resolve().parent
PROJECT = W5.parent
for _p in (W5, PROJECT / "week3", PROJECT / "week4",
           PROJECT / "week2" / "selection", PROJECT / "week1"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

TOKENIZER_DIR = PROJECT / "week3" / "_ref" / "tokenizer"


def tokenizer_available() -> bool:
    try:
        import transformers  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return (TOKENIZER_DIR / "tokenizer.json").exists()


def torch_available() -> bool:
    try:
        import torch  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def get_tok():
    import w5_common

    return w5_common.core.load_tokenizer()


def make_temp(testcase):
    """A workspace-local temporary directory (cleanup predictable)."""
    td = W5 / "_w5_test_tmp"
    if td.exists():
        shutil.rmtree(td)
    td.mkdir()
    testcase.addCleanup(shutil.rmtree, td, True)
    return td


class CandidateTests(unittest.TestCase):
    def test_exact_identifier_matching_drops_substring_false_positive(self):
        import w5_candidates as C5

        ctx = "alphabet = 1\nalpha = 2\ny = alpha + 1\n"
        v2 = C5.lexical_candidates_v2(ctx, {"alpha"})
        self.assertNotIn(0, v2)          # only a substring match
        self.assertIn(1, v2)
        self.assertIn(2, v2)
        import lcc_coverage as C4

        legacy = C4.lexical_candidates(ctx, ["alpha"])
        self.assertIn(0, legacy)

    def test_feature_vector_has_no_constant_column(self):
        if not tokenizer_available():
            self.skipTest("tokenizer unavailable")
        import w5_candidates as C5

        tok = get_tok()
        lines = ["alpha = 1", "beta = alpha + 2"]
        feat = C5.line_features_v2(lines[1], 1, lines, {"alpha"}, tok)
        self.assertEqual(len(feat), len(C5.FEATURES))
        self.assertEqual(C5.FEATURES, ["matches", "defines_match", "distance", "tokens"])
        self.assertEqual(feat[0], 1.0)
        self.assertEqual(feat[1], 0.0)
        self.assertEqual(feat[2], 0.0)
        self.assertGreater(feat[3], 0)

    def test_separate_bias_affects_score_not_order(self):
        import numpy as np
        import w5_candidates as C5

        m1 = C5.LinearRanker(C5.FEATURES, [0, 0, 0, 0], [1, 1, 1, 1],
                             [1, 0, 0, 0], 0.0)
        m2 = C5.LinearRanker(C5.FEATURES, [0, 0, 0, 0], [1, 1, 1, 1],
                             [1, 0, 0, 0], 5.0)
        X = np.array([[1.0, 0, 0, 2], [3.0, 1, 0, 4]])
        self.assertEqual(m1.order_indices(X), m2.order_indices(X))
        self.assertAlmostEqual(float(m2.scores(X)[0] - m1.scores(X)[0]), 5.0)


class MaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not torch_available():
            raise unittest.SkipTest("torch is missing")
        import torch
        import w5_masks

        cls.torch = torch
        cls.M = w5_masks

    def test_evidence_mask_forward_sink_and_back(self):
        n, w, g = 60, 8, 30
        for back in (False, True):
            m = self.M.evidence_mask(n, w, [g], first4=True, back=back)
            audit = self.M.audit_mask(m, first4=4, selected=[g])
            self.assertTrue(audit["ok"], audit)
            self.assertTrue(bool(m[n - 1, g]))
            self.assertEqual(bool(m[g, : g + 1].all()), back)
            for sink in range(4):
                self.assertTrue(bool(m[sink, : sink + 1].all()))
                self.assertTrue(bool(m[sink:, sink].all()))

    def test_spec_parser_and_sink_counterpart(self):
        for spec in ("full", "window=64", "local_global=64:first:4",
                     "analyzer_fwd=64", "analyzer_fwd_first4=64",
                     "cone_back_first4=64", "gold_fwd=64", "random_fwd_first4=64:12"):
            d = self.M.parse_mask_spec(spec)
            self.assertEqual(d["name"], spec)
        self.assertEqual(self.M.mask_without_sink_label("analyzer_fwd_first4=64"),
                         "analyzer_fwd=64")
        self.assertEqual(self.M.mask_without_sink_label("local_global=64:first:4"),
                         "window=64")
        self.assertEqual(self.M.mask_without_sink_label("random_fwd_first4=64:12"),
                         "random_fwd=64:12")
        self.assertIsNone(self.M.mask_without_sink_label("analyzer_fwd=64"))

    def test_random_remote_mask_is_deterministic_and_remote(self):
        a = self.M.random_remote_mask(100, 8, 5, seed=7, first4=True)
        b = self.M.random_remote_mask(100, 8, 5, seed=7, first4=True)
        self.assertTrue(bool((a == b).all()))
        selected = [i for i in range(100) if bool(a[99, i])]
        # Last-8 window is 92..99, sinks 0..3; 5 random positions are remote.
        self.assertEqual(len([i for i in selected if 4 <= i < 92]), 5)


class SyntheticTaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not tokenizer_available():
            raise unittest.SkipTest("tokenizer unavailable")
        cls.tok = get_tok()

    def test_hard_generator_invariants_and_analyzer(self):
        import w5_hard
        import w5_analyze
        import w5_cross_eval

        bases, rows = w5_hard.generate_rows([64], 1, 0.5, self.tok)
        w5_hard.validate(rows, self.tok)
        self.assertEqual(len(rows), 4)
        self.assertEqual(len({r["base_program_id"] for r in rows}), 1)
        # Both remote definitions should be in the analyzer cone.
        row = next(r for r in rows if r["variant"] == "A" and r["twin"] == 0)
        cone = w5_analyze.cone_spans(row["code"])
        self.assertGreaterEqual(len(cone), 2)
        info = w5_cross_eval.prompt_and_evidence(self.tok, row, "completion")
        self.assertFalse(info["analyzer_error"], info["analyzer_error"])
        self.assertTrue(info["gold_tokens"])
        self.assertGreaterEqual(len(info["evidence"]["cone"]), 2)

    def test_v2_two_axes(self):
        import w5_hard_v2 as H

        for layout in ("n", "d"):
            bases, rows = H.generate_rows([450], 4, 0.5, self.tok,
                                          filler_prefix=layout)
            H.validate(rows, self.tok)
            self.assertEqual(len(rows), 32)
            self.assertEqual(len({x["pair_id"] for x in rows}), 16)
            self.assertEqual(len({x["pair_p_id"] for x in rows}), 16)
            self.assertEqual(len({x["query_pair_id"] for x in rows}), 16)
            self.assertEqual(sum(x["split"] == "test" for x in rows), 16)

    def test_v2_pin_and_budget(self):
        import torch
        import w5_masks as M
        import w5_candidates as C

        m = M.evidence_mask(128, 64, [8, 20], first4=True, device="cpu")
        M.pin_context(m, 100, 64)
        self.assertFalse(bool(torch.triu(m, diagonal=1).any()))
        for t in (99, 100, 126):
            self.assertTrue(bool(m[t, 36:100].all()))
            self.assertFalse(bool(m[t, 35]))
            self.assertTrue(bool(m[t, [0, 1, 2, 3, 8, 20]].all()))
        self.assertFalse(bool(m[98, 99]))
        selected, pos = C.select_by_token_positions([0, 1, 2],
                                                   [[33, 34, 35], [], [5]], 3)
        self.assertEqual(selected, [0])
        self.assertEqual(pos, [33, 34, 35])

    def test_lcc_tokenization_and_selection_mask(self):
        import w5_lcc_eval
        import w5_candidates as C5
        import w5_masks
        from w5_common import line_token_positions, local_window_lines
        import w3_core as core
        import lcc_coverage as C4

        ctx = ("alpha = 1\n"
               "beta = 2\n"
               "gamma = alpha + beta\n"
               "delta = gamma + 1\n")
        gt = "result = delta\n"
        ctx_ids, tgt_ids, mismatch = w5_lcc_eval.split_target(self.tok, ctx, gt)
        self.assertFalse(mismatch)
        prep = C5.prepare_context(self.tok, ctx, local_tokens=4)
        self.assertTrue(prep["lines"])
        line_pos = line_token_positions(self.tok, ctx)
        self.assertEqual(len(line_pos), len(ctx.splitlines()))
        selected, tokens = C5.select_by_token_positions(
            prep["candidates"], line_pos, 32)
        self.assertLessEqual(len(tokens), 32)
        n = len(ctx_ids) + len(tgt_ids)
        m = w5_masks.evidence_mask(n, 4, tokens, first4=True, back=False)
        audit = w5_masks.audit_mask(m, first4=4, selected=tokens)
        self.assertTrue(audit["ok"], audit)
        self.assertTrue(all(bool(m[n - len(tgt_ids), t]) for t in tokens) or not tokens)
        # No selected token may lie in the line-expanded local line set.
        local = local_window_lines(self.tok, prep["lines"], 4)
        self.assertFalse(set(selected) & local)

    def test_dependency_benchmark_filters_copyable(self):
        import w5_dep_bench

        ctx_dep = "a = 1\nb = 2\nc = a + b\n"
        ctx_copy = "result = c\nc = 1\n"
        sample = [
            {"index": 1, "context": ctx_dep, "gt": "result = c"},
            {"index": 2, "context": ctx_copy, "gt": "result = c"},
            {"index": 3, "context": ctx_dep, "gt": "result = c"},
        ]
        verdicts = {
            1: {"verdict_target_ok": "yes", "verdict_copyable": "no",
                "evidence_lines": "1;2", "verdict_target_type": "dependency"},
            2: {"verdict_target_ok": "yes", "verdict_copyable": "yes",
                "evidence_lines": "1", "verdict_target_type": "copy"},
            3: {"verdict_target_ok": "yes", "verdict_copyable": "no",
                "evidence_lines": "", "verdict_target_type": "dependency"},
        }
        manifest = w5_dep_bench.build_manifest(sample, verdicts, self.tok, 4)
        self.assertEqual(manifest["n"], 1)
        self.assertEqual(manifest["rows"][0]["index"], 1)
        self.assertEqual(manifest["counts"].get("copyable"), 1)
        self.assertEqual(manifest["counts"].get("no_evidence"), 1)
        audit = w5_dep_bench.audit_manifest(manifest, sample, verdicts, self.tok, 4)
        self.assertTrue(audit["ok"], audit)
        merged = w5_dep_bench.merge_benchmark(manifest, sample)
        self.assertEqual(merged[0]["context"], ctx_dep)


class RankerDataTests(unittest.TestCase):
    def test_load_ranker_accepts_summary_nested_json(self):
        import w5_candidates as C5

        model = C5.LinearRanker(C5.FEATURES, [0, 1, 2, 3], [1, 2, 3, 4],
                                [0.1, 0.2, 0.3, 0.4], 0.75)
        payloads = [
            model.to_dict(),
            {"model": model.to_dict()},
            {"summary": {"model": model.to_dict(), "other": 1}},
        ]
        td = make_temp(self)
        for i, payload in enumerate(payloads):
            path = td / f"ranker_{i}.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            loaded = C5.load_ranker(path)
            self.assertEqual(loaded.to_dict(), model.to_dict())

    def test_week4_reuse_keeps_out_of_pool_test_row(self):
        import w5_candidates as C5
        import w5_ranker
        import w5_rank_data

        tok = get_tok()
        qual = {"index": 1, "source": "u1", "group": "g1",
                "context": "alpha = 1\nalpha = 2\nalpha = 3\nalpha = 4\n",
                "gt": "alpha = 1"}
        nopos = {"index": 2, "source": "u2", "group": "g2",
                 "context": "alpha = 1\nbeta = 2\nbeta = 3\nbeta = 4\n",
                 "gt": "alpha = 1"}
        train_rows, train_counts = w5_rank_data.rebuild_rows(
            [qual, nopos], "train", tok, local_tokens=8)
        self.assertEqual(len(train_rows), 1)
        self.assertEqual(train_rows[0]["index"], 1)
        self.assertEqual(train_counts["no_positive_in_pool"], 1)
        test_rows, test_counts = w5_rank_data.rebuild_rows(
            [qual, nopos], "test", tok, local_tokens=8)
        self.assertEqual(len(test_rows), 2)
        nopos_rec = next(r for r in test_rows if r["index"] == 2)
        self.assertEqual(nopos_rec["acceptable_lines"], [1])
        self.assertNotIn(1, nopos_rec["candidates"])  # line 1 is the target itself
        self.assertEqual(nopos_rec["candidate_version"], "v2_exact")
        self.assertEqual(test_counts["kept"], 2)
        self.assertEqual(test_counts["no_positive_in_pool"], 1)
        td = make_temp(self)
        path = td / "test.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in test_rows),
                        encoding="utf-8")
        loaded = w5_ranker.load_split(path, tok, 8)
        self.assertEqual(len(loaded), 2)
        miss = next(s for s in loaded if s["index"] == 2)
        self.assertEqual(miss["acceptable"], [0])
        self.assertFalse(miss["candidate_coverage"])
        model = C5.LinearRanker(C5.FEATURES, [0, 0, 0, 0], [1, 1, 1, 1],
                                [0, 0, 0, 0], 0.0)
        evaluated = w5_ranker.eval_rows(loaded, tok, model, budgets=[8],
                                        methods=("distance",))
        self.assertEqual(len(evaluated), 2)
        miss_eval = next(r for r in evaluated if r["index"] == 2)
        self.assertFalse(miss_eval["metrics"]["8"]["distance"]["hit"])

    def test_ranker_roundtrip_does_not_need_training(self):
        import w5_candidates as C5
        import w5_ranker

        tok = get_tok()
        lines = ["alpha = 1", "beta = 2", "x = alpha + beta"]
        ctx = "\n".join(lines) + "\n"
        prep = C5.prepare_context(tok, ctx, local_tokens=2)
        cand = prep["candidates"]
        if not cand:
            self.skipTest("no remote candidate in tiny context")
        rec = {"index": 99, "source": "unit", "gt": "x = alpha + beta",
               "context": ctx, "local_lines": [i + 1 for i in prep["local_lines"]],
               "candidates": [i + 1 for i in cand],
               "labels": [0] * len(cand), "candidate_version": "v2_exact",
               "local_tokens": 2, "group": "unit"}
        rec["labels"][0] = 1
        td = make_temp(self)
        path = td / "train.jsonl"
        path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
        loaded = w5_ranker.load_split(path, tok, 2)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["acceptable"], [cand[0]])
        self.assertEqual(loaded[0]["feats"].shape[1], len(C5.FEATURES))


class BudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not tokenizer_available():
            raise unittest.SkipTest("tokenizer unavailable")
        cls.tok = get_tok()

    def test_token_budget_uses_full_context_positions(self):
        import w5_candidates as C5
        import w5_common
        import lcc_coverage as C4

        ctx = "if x == ' ':\n    pass\n"
        line_pos = w5_common.line_token_positions(self.tok, ctx)
        # This concatenation tokenizes the first line with 6 full-context
        # positions but with only 5 tokens when the line is tokenized alone.
        self.assertEqual(C4.line_tokens(self.tok, ctx.splitlines()[0]), 5)
        self.assertEqual(len(line_pos[0]), 6)
        selected, tokens = C5.select_by_token_positions([0], line_pos, 5)
        self.assertEqual((selected, tokens), ([], []))
        selected, tokens = C5.select_by_token_positions([0], line_pos, 6)
        self.assertEqual(selected, [0])
        self.assertEqual(len(tokens), 6)

    def test_budget_charges_new_positions_only(self):
        import w5_candidates as C5

        line_pos = [[0, 1, 2], [1, 2, 3, 4]]
        selected, tokens = C5.select_by_token_positions([0, 1], line_pos, 4)
        self.assertEqual(selected, [0])
        self.assertEqual(tokens, [0, 1, 2])
        selected, tokens = C5.select_by_token_positions([0, 1], line_pos, 5)
        self.assertEqual(selected, [0, 1])
        self.assertEqual(tokens, [0, 1, 2, 3, 4])

    def test_min_acceptable_cost_uses_full_context_positions(self):
        import w5_ranker
        import w5_candidates as C5
        import w5_common

        ctx = "if x == ' ':\n    pass\n"
        lines = ctx.splitlines()
        line_pos = w5_common.line_token_positions(self.tok, ctx)
        self.assertEqual(len(line_pos[0]), 6)
        sample = {
            "index": 1, "source": "unit", "context": ctx, "lines": lines,
            "tnames": ["x"], "cand": [0],
            "feats": [C5.line_features_v2(lines[0], 0, lines, {"x"}, self.tok)],
            "acceptable": [0], "local": set(),
        }
        model = C5.LinearRanker(C5.FEATURES, [0, 0, 0, 0], [1, 1, 1, 1],
                                [0, 0, 0, 0], 0.0)
        rows = w5_ranker.eval_rows([sample], self.tok, model, budgets=[8],
                                   methods=("distance",))
        self.assertEqual(rows[0]["min_acceptable_cost"], 6)

    def test_v2_remote_map_excludes_reserved_and_local(self):
        import w5_lcc_eval_v2 as L2
        import w5_common

        ctx = "alpha = 1\n" + ("beta = 2; " * 50) + "\ngamma = 3\n"
        ctx_ids = w5_common.encode_ids(self.tok, ctx)
        remote = L2.remote_map(self.tok, ctx, len(ctx_ids), 64)
        line_pos = w5_common.line_token_positions(self.tok, ctx)
        cut = max(0, len(ctx_ids) - 64)
        for got, original in zip(remote, line_pos):
            self.assertEqual(got, [t for t in original if 4 <= t < cut])

    def test_v2_conditions_count_and_budget(self):
        import w5_lcc_eval_v2 as L2
        import w5_candidates as C5
        import w5_common

        ctx = ("alpha = 1\n" + ("beta = 2; " * 50) + "\ngamma = 3\n")
        ctx_ids = w5_common.encode_ids(self.tok, ctx)
        remote = L2.remote_map(self.tok, ctx, len(ctx_ids), 64)
        prep = C5.prepare_context(self.tok, ctx, 64, remote_positions=remote)
        ranker = C5.LinearRanker(C5.FEATURES, [0, 0, 0, 0], [1, 1, 1, 1],
                                 [0, 0, 0, 0], 0.0)
        r = {"index": 1, "evidence_lines": [], "copyable": False,
             "has_remote_evidence": False}
        conds = L2.conditions_v2(
            prep, remote, len(ctx_ids), r, ranker,
            ["lexical_v2", "distance", "learned"], [64, 128],
            ["fwd_first4", "fwd"], 64)
        self.assertEqual(len(conds), 31)
        labels = {(c["mask_label"], c["method"], c["budget"], c["variant"])
                  for c in conds}
        self.assertEqual(len(labels), 31)
        for c in conds:
            self.assertLessEqual(len(set(c["selected_tokens"])), int(c["budget"] or 0)
                                 if c["budget"] is not None else 10**9)

    def test_v2_condition_window(self):
        import w5_lcc_eval_v2 as L2

        self.assertEqual(L2.condition_window(
            {"condition": "baseline", "spec": "full"}, 64), "")
        self.assertEqual(L2.condition_window(
            {"condition": "baseline", "spec": "window=128"}, 64), 128)
        self.assertEqual(L2.condition_window(
            {"condition": "baseline", "spec": "local_global=192:first:4"}, 64), 192)
        self.assertEqual(L2.condition_window(
            {"condition": "selected", "spec": "x"}, 64), 64)

    def test_v2_unannotated_conditions_omit_oracle(self):
        import w5_lcc_eval_v2 as L2
        import w5_candidates as C5
        import w5_common

        ctx = ("alpha = 1\n" + ("beta = 2; " * 50) + "\ngamma = 3\n")
        ctx_ids = w5_common.encode_ids(self.tok, ctx)
        remote = L2.remote_map(self.tok, ctx, len(ctx_ids), 64)
        prep = C5.prepare_context(self.tok, ctx, 64, remote_positions=remote)
        ranker = C5.LinearRanker(C5.FEATURES, [0, 0, 0, 0], [1, 1, 1, 1],
                                 [0, 0, 0, 0], 0.0)
        r = {"index": 1, "annotated": False, "evidence_lines": []}
        conds = L2.conditions_v2(
            prep, remote, len(ctx_ids), r, ranker,
            ["lexical_v2", "distance", "learned"], [64, 128],
            ["fwd_first4", "fwd"], 64, annotated=False)
        self.assertEqual(len(conds), 29)
        self.assertFalse(any(c["method"] == "oracle_lines" for c in conds))
        labels = {L2.condition_label(c) for c in conds}
        self.assertEqual(len(labels), 29)
        self.assertIn("baseline:full", labels)
        self.assertIn("distance|b128|fwd_first4", labels)

    def test_v2_random_seed_count_is_configurable(self):
        import w5_lcc_eval_v2 as L2
        import w5_candidates as C5
        import w5_common

        ctx = ("alpha = 1\n" + ("beta = 2; " * 50) + "\ngamma = 3\n")
        ctx_ids = w5_common.encode_ids(self.tok, ctx)
        remote = L2.remote_map(self.tok, ctx, len(ctx_ids), 64)
        prep = C5.prepare_context(self.tok, ctx, 64, remote_positions=remote)
        ranker = C5.LinearRanker(C5.FEATURES, [0, 0, 0, 0], [1, 1, 1, 1],
                                 [0, 0, 0, 0], 0.0)
        r = {"index": 1, "annotated": True, "evidence_lines": []}
        conds = L2.conditions_v2(
            prep, remote, len(ctx_ids), r, ranker,
            ["lexical_v2", "distance", "learned"], [64, 128],
            ["fwd_first4", "fwd"], 64, seeds=(11,))
        self.assertEqual(len(conds), 27)
        random_methods = {c["method"] for c in conds
                          if c["method"].startswith("random_match")}
        self.assertEqual(random_methods, {"random_match_s11"})

    def test_v2_duplicate_sample_preflight(self):
        import w5_lcc_eval_v2 as L2

        rows = [
            {"index": 1, "gt": "x", "context": "a\nb\n"},
            {"index": 1, "gt": "y", "context": "a\nb\n"},
            {"index": 2, "gt": "z", "context": "a\nb\n"},
        ]
        errors = L2._duplicate_sample_errors(rows)
        self.assertTrue(any("duplicate index" in e for e in errors))
        self.assertTrue(any("duplicate context" in e for e in errors))
        self.assertFalse(L2._duplicate_sample_errors(rows[:1]))

    def test_reaggregate_ppl_definitions(self):
        import math
        import w5_reaggregate as R

        rows = [
            {"teacher_nll": "1.0", "n_target_tokens": "2",
             "teacher_token_acc": "0.5", "teacher_exact": "0",
             "teacher_ppl": "10"},
            {"teacher_nll": "2.0", "n_target_tokens": "3",
             "teacher_token_acc": "1.0", "teacher_exact": "1",
             "teacher_ppl": "20"},
        ]
        s = R.score_summary(rows)
        self.assertAlmostEqual(s["mean_nll"], 1.5)
        self.assertAlmostEqual(s["macro_ppl"], math.exp(1.5))
        self.assertAlmostEqual(s["corpus_ppl"], math.exp((2 * 1.0 + 3 * 2.0) / 5))
        self.assertAlmostEqual(s["mean_item_ppl_legacy"], 15.0)
        self.assertEqual(s["target_tokens"], 5)

    def test_axis_stats_complete_axes(self):
        import w5_cross_eval

        rows = []
        for twin in (0, 1):
            for slot in (0, 1):
                for variant in ("A", "B"):
                    gold = twin * 20 + slot * 2 + (variant == "B")
                    rows.append({
                        "source_file": "s", "base_program_id": "b",
                        "pair_id": f"q{variant}_p{slot}",
                        "pair_p_id": f"q{variant}_t{twin}",
                        "query_pair_id": f"p{slot}_t{twin}",
                        "correct": 1, "pred": gold, "gold": gold,
                    })
        for key, prefix in (("pair_id", "d"), ("pair_p_id", "p"),
                            ("query_pair_id", "query")):
            stats = w5_cross_eval.axis_stats(rows, key, prefix)
            self.assertEqual(stats[f"{prefix}_pairs"], 4)
            self.assertEqual(stats[f"{prefix}_both_acc"], 1.0)
            self.assertEqual(stats[f"{prefix}_shift_acc"], 1.0)

    def test_program_paired_stats_units(self):
        import w5_cross_eval

        rows = []
        for prog, (ca, cb) in enumerate(((1, 0), (1, 1))):
            for mode, correct in (("cond", ca), ("full", cb)):
                for item in range(2):
                    rows.append({
                        "source_file": "s", "base_program_id": f"p{prog}",
                        "id": f"{prog}_{item}", "mode": mode,
                        "correct": correct,
                    })
        stats = w5_cross_eval.paired_program_stats(rows, "cond", "full", iters=50)
        self.assertEqual(stats["n_programs"], 2)
        self.assertAlmostEqual(stats["acc_a"], 1.0)
        self.assertAlmostEqual(stats["acc_b"], 0.5)
        self.assertAlmostEqual(stats["mean_diff_a_minus_b"], 0.5)

    def test_layout_pair_stats(self):
        import w5_cross_eval

        rows = []
        for layout, correct in (("n", 1), ("d", 0)):
            for item in range(2):
                rows.append({
                    "dataset": "hard_chain2_v2", "source_file": layout,
                    "base_program_id": f"{layout}_b", "paired_layout_id": "450_1",
                    "mode": "full", "layout": layout, "id": f"{layout}_{item}",
                    "group": "distance_target=450|hops=2", "correct": correct,
                })
        stats = w5_cross_eval.paired_layout_stats(rows, "full", "n", "d", iters=50)
        self.assertEqual(stats["n_pairs"], 1)
        self.assertAlmostEqual(stats["mean_diff_a_minus_b"], 1.0)
        self.assertEqual(stats["a_better"], 1)


class CrossEvalTests(unittest.TestCase):
    def test_source_labels_disambiguate_same_basename(self):
        import w5_cross_eval

        p1 = W5 / "data_hard" / "hard_test.jsonl"
        p2 = W5 / "data_hard_d" / "hard_test.jsonl"
        labels = w5_cross_eval.source_labels([p1, p2, p1])
        self.assertEqual(len(set(labels)), 3)
        self.assertNotEqual(labels[0], labels[1])
        self.assertTrue(labels[2].endswith("#2"))

    def test_summary_key_and_pairing_separate_sources(self):
        import w5_cross_eval

        def row(source, mode, correct):
            return {"dataset": "hard_chain2", "source_file": source,
                    "group": "distance_target=450", "mode": mode, "id": "same",
                    "correct": correct, "n_tokens": 10, "connections": 10,
                    "pair_id": "pair", "gold_direct_frac": ""}

        rows = [row("a", "full", 1), row("a", "cond", 0),
                row("b", "full", 0), row("b", "cond", 1)]
        groups = w5_cross_eval.aggregate(rows, w5_cross_eval.summary_group_key)
        self.assertEqual(len(groups), 4)
        self.assertEqual(len({tuple(g["group"][:2]) for g in groups}), 2)
        paired = w5_cross_eval.paired_correct(rows, "cond", "full")
        self.assertEqual(paired["n"], 2)
        self.assertEqual(paired["a_wins"], 1)
        self.assertEqual(paired["b_wins"], 1)


class ExpansionEvalTests(unittest.TestCase):
    def test_reaggregate_unannotated_rows(self):
        import csv
        import sys
        import w5_reaggregate as R
        from unittest import mock

        td = make_temp(self)
        src = td / "per_item.csv"
        fields = ["index", "condition_label", "teacher_nll", "n_target_tokens",
                  "teacher_token_acc", "teacher_exact", "teacher_ppl",
                  "n_ctx_tokens", "has_remote_evidence"]
        rows = []
        for idx, base in ((1, 1.0), (2, 2.0)):
            for name, delta in (("full", 0.0), ("selected_fwd", 0.5)):
                rows.append({
                    "index": idx, "condition_label": name,
                    "teacher_nll": base + delta, "n_target_tokens": 2,
                    "teacher_token_acc": 0.5, "teacher_exact": 0,
                    "teacher_ppl": 10.0, "n_ctx_tokens": 100,
                    "has_remote_evidence": "",
                })
        with src.open("w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=fields)
            wr.writeheader()
            wr.writerows(rows)
        out = td / "reports"
        argv = ["w5_reaggregate.py", str(src), str(out), "--no-annotations"]
        with mock.patch.object(sys, "argv", argv):
            R.main()
        with (out / "summary_by_subset.csv").open(encoding="utf-8") as fh:
            summary = list(csv.DictReader(fh))
        self.assertEqual({r["subset"] for r in summary}, {"all"})
        self.assertEqual(len(summary), 2)
        with (out / "paired_nll.csv").open(encoding="utf-8") as fh:
            paired = list(csv.DictReader(fh))
        self.assertEqual(len(paired), 1)
        self.assertEqual(int(paired[0]["wins_a"]), 2)

    def test_reaggregate_strength_subsets(self):
        import csv
        import sys
        import w5_reaggregate as R
        from unittest import mock

        td = make_temp(self)
        src = td / "per_item.csv"
        fields = ["index", "condition_label", "teacher_nll", "n_target_tokens",
                  "teacher_token_acc", "teacher_exact", "teacher_ppl",
                  "n_ctx_tokens", "has_remote_evidence"]
        rows = []
        for idx in (1, 2):
            for name in ("full", "selected"):
                rows.append({
                    "index": idx, "condition_label": name,
                    "teacher_nll": 1.0, "n_target_tokens": 2,
                    "teacher_token_acc": 1.0, "teacher_exact": 1,
                    "teacher_ppl": 2.7, "n_ctx_tokens": 100,
                    "has_remote_evidence": "false",
                })
        with src.open("w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=fields)
            wr.writeheader()
            wr.writerows(rows)
        ann = td / "ann.csv"
        with ann.open("w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=[
                "index", "verdict_target_type", "verdict_copyable",
                "evidence_strength"])
            wr.writeheader()
            wr.writerow({"index": 1, "verdict_target_type": "code",
                         "verdict_copyable": "no", "evidence_strength": "strong"})
            wr.writerow({"index": 2, "verdict_target_type": "code",
                         "verdict_copyable": "no", "evidence_strength": "partial"})
        out = td / "reports"
        argv = ["w5_reaggregate.py", str(src), str(out), "--annotations", str(ann)]
        with mock.patch.object(sys, "argv", argv):
            R.main()
        with (out / "summary_by_subset.csv").open(encoding="utf-8") as fh:
            subsets = {r["subset"] for r in csv.DictReader(fh)}
        self.assertIn("strength_strong", subsets)
        self.assertIn("strength_partial", subsets)

    def test_runner_csv_row_count_handles_quoted_newlines(self):
        import w5_expand_runner as RUN

        td = make_temp(self)
        (td / "per_item.csv").write_text(
            'index,condition_label,pred_text\n'
            '1,a,"line1\nline2"\n'
            '2,b,"single"\n', encoding="utf-8")
        (td / "metrics.json").write_text(json.dumps({
            "instances": 2, "condition_labels": ["a", "b"], "skipped": [],
        }), encoding="utf-8")
        checks = RUN.check_metrics(td, {
            "expected_instances": 2, "expected_conditions": 2,
            "expected_records": 2})
        self.assertEqual(checks["records"], 2)
        self.assertEqual(RUN.parse_model_paths(["3b=/tmp/model"]),
                         {"3b": "/tmp/model"})


if __name__ == "__main__":
    unittest.main()
