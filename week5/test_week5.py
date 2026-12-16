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


if __name__ == "__main__":
    unittest.main()
