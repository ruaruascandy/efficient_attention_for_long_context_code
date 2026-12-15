"""Week-4 unit tests.

Tokenizer-only tests cover the generator and the paired geometry; the mask tests
need torch. The full frozen run needs weights and is not part of the suite.

    python -m unittest -v test_week4
"""
from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path

W4 = Path(__file__).resolve().parent
PROJECT = W4.parent
sys.path.insert(0, str(W4))
sys.path.insert(0, str(PROJECT / "week3"))
sys.path.insert(0, str(PROJECT / "week1"))

import w4_analyzer  # noqa: E402
import w4_bind  # noqa: E402
import w4_lora  # noqa: E402
import w4_pair  # noqa: E402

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


class PairedDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not tokenizer_available():
            raise unittest.SkipTest("transformers or the bundled tokenizer is missing")
        import w3_core as core

        cls.core = core
        cls.tok = core.load_tokenizer()
        cls.bases, cls.rows = w4_pair.generate_rows([450], 2, 0.5, cls.tok)
        cls.by_pair = {}
        for r in cls.rows:
            cls.by_pair.setdefault(r["pair_id"], []).append(r)
        cls.by_base_twin = {}
        for r in cls.rows:
            cls.by_base_twin.setdefault((r["base_program_id"], r["twin"]), []).append(r)

    def test_twins_differ_in_one_digit(self):
        w4_pair.validate(self.rows)
        for pid, pair in self.by_pair.items():
            t0, t1 = sorted(pair, key=lambda r: r["twin"])
            diff = [k for k, (x, y) in enumerate(zip(t0["code"], t1["code"])) if x != y]
            self.assertEqual(len(diff), 1, pid)
            self.assertEqual(len(t0["code"]), len(t1["code"]), pid)
            self.assertTrue(t0["code"][diff[0]].isdigit() and t1["code"][diff[0]].isdigit())
            self.assertNotEqual(t0["answer"], t1["answer"], pid)

    def test_query_variants_share_everything_but_the_last_line(self):
        for (bid, twin), inst in self.by_base_twin.items():
            self.assertEqual(len(inst), 2, (bid, twin))
            a = next(i for i in inst if i["variant"] == "A")
            b = next(i for i in inst if i["variant"] == "B")
            self.assertEqual(a["code"].splitlines()[:-1], b["code"].splitlines()[:-1], (bid, twin))
            self.assertNotEqual(a["code"].splitlines()[-1], b["code"].splitlines()[-1])

    def test_labels_match_the_interpreter(self):
        from dataset import interpret

        for r in self.rows:
            self.assertEqual(int(interpret(r["code"])), int(r["answer"]), r["id"])
            self.assertTrue(0 <= int(r["answer"]) <= 9, r["id"])

    def test_splits_are_by_base_program(self):
        split_of_base = {}
        for r in self.rows:
            split_of_base.setdefault(r["base_program_id"], set()).add(r["split"])
        for bid, splits in split_of_base.items():
            self.assertEqual(len(splits), 1, bid)
        train = {b for b, s in split_of_base.items() if "train" in s}
        test = {b for b, s in split_of_base.items() if "test" in s}
        self.assertFalse(train & test)
        # The two twins and the two query variants of a base program stay together.
        for r in self.rows:
            self.assertIn(r["split"], split_of_base[r["base_program_id"]], r["id"])

    def test_identifiers_follow_salted_scheme(self):
        import re

        ident = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
        scheme = re.compile(r"^(?:n\d{6}|d\d{6})$")
        for r in self.rows:
            for name in ident.findall(r["code"]):
                if name == "result":
                    continue
                self.assertRegex(name, scheme, f"{r['id']}: {name}")

    def test_n_d_contrast_changes_only_the_filler_prefix(self):
        import re

        _, rows_n = w4_pair.generate_rows([450], 2, 0.5, self.tok, filler_prefix="n")
        _, rows_d = w4_pair.generate_rows([450], 2, 0.5, self.tok, filler_prefix="d")
        by_id_n = {r["id"]: r for r in rows_n}
        by_id_d = {r["id"]: r for r in rows_d}
        self.assertEqual(set(by_id_n), set(by_id_d))
        for rid, rn in by_id_n.items():
            rd = by_id_d[rid]
            self.assertEqual(rd["answer"], rn["answer"], rid)
            # same numbering, only the filler lines changed their first character
            restored = re.sub(r"(?m)^d(?=\d{6} = )", "n", rd["code"])
            self.assertEqual(restored, rn["code"], rid)
            # identical token ids after restoring the prefix
            self.assertEqual(self.tok.encode(restored), self.tok.encode(rn["code"]), rid)

    def test_n_d_contrast_marks_exactly_the_filler_lines(self):
        import re

        _, rows_n = w4_pair.generate_rows([450], 2, 0.5, self.tok, filler_prefix="n")
        _, rows_d = w4_pair.generate_rows([450], 2, 0.5, self.tok, filler_prefix="d")
        for rn, rd in zip(rows_n, rows_d):
            lines_n = rn["code"].splitlines()
            lines_d = rd["code"].splitlines()
            diff_lines = [i for i, (x, y) in enumerate(zip(lines_n, lines_d)) if x != y]
            n = len(lines_n)
            evidence = {n - 3, n - 2, n - 1}
            definition = rn["code"].count("\n", 0, rn["gold_static_spans"][0][0])
            evidence.add(definition)
            for i in diff_lines:
                self.assertNotIn(i, evidence, rn["id"])
                self.assertTrue(lines_d[i].startswith("d"), rn["id"])
                self.assertEqual("n" + lines_d[i][1:], lines_n[i], rn["id"])
            self.assertTrue(diff_lines, rn["id"])

    def test_salt_is_shared_by_twins_and_varies_across_programs(self):
        self.assertGreater(len({r["salt"] for r in self.rows}), 1)
        for pid, pair in self.by_pair.items():
            self.assertEqual(len({r["salt"] for r in pair}), 1, pid)

    def test_gold_span_is_the_definition_and_holds_the_digit(self):
        for r in self.rows:
            (s, e), = r["gold_static_spans"]
            line = r["code"][s:e]
            self.assertRegex(line, r"^[A-Za-z_][A-Za-z_0-9]* = \d$", r["id"])
            ms, me = r["mutated_span"]
            self.assertTrue(s <= ms < me <= e, r["id"])
            self.assertEqual(r["code"][ms:me], str(r["d_value"]), r["id"])

    def test_distance_target_is_met(self):
        for r in self.rows:
            self.assertLessEqual(abs(r["distance_tokens"] - r["distance_target"]),
                                 max(8, 0.02 * r["distance_target"]), r["id"])

    def test_no_fixed_position_shortcut(self):
        for r in self.rows:
            lines = r["code"].splitlines()
            s = r["gold_static_spans"][0][0]
            li = r["code"].count("\n", 0, s)
            self.assertGreaterEqual(li, 1, r["id"])          # never the first line
            self.assertLess(li, len(lines) - 2, r["id"])     # never the last two lines

    def test_twin_token_lengths_are_equal(self):
        for pid, pair in self.by_pair.items():
            t0, t1 = sorted(pair, key=lambda r: r["twin"])
            self.assertEqual(len(self.tok.encode(t0["code"])), len(self.tok.encode(t1["code"])), pid)


class AnalyzerTests(unittest.TestCase):
    """The deployable analyzer must select the same evidence as the gold spans."""

    @classmethod
    def setUpClass(cls):
        if not tokenizer_available():
            raise unittest.SkipTest("transformers or the bundled tokenizer is missing")
        cls.tok = __import__("w3_core").load_tokenizer()
        _, cls.rows = w4_pair.generate_rows([450], 2, 0.5, cls.tok)

    def test_analyzer_spans_match_gold(self):
        for row in self.rows:
            gold = [(int(a), int(b)) for a, b in row["gold_static_spans"]]
            self.assertEqual(w4_analyzer.analyzer_spans(row["code"]), gold)

    def test_analyzer_tokens_match_gold(self):
        for row in self.rows:
            item = w4_lora.encode_instance(self.tok, row)
            self.assertEqual(item["analyzer"], item["gold"])


class LoraSplitTests(unittest.TestCase):
    """The train/validation split must be deterministic and keep base groups intact."""

    @classmethod
    def setUpClass(cls):
        if not tokenizer_available():
            raise unittest.SkipTest("transformers or the bundled tokenizer is missing")
        cls.tok = __import__("w3_core").load_tokenizer()
        _, cls.rows = w4_pair.generate_rows([450], 2, 0.5, cls.tok)

    def test_split_is_deterministic_and_grouped(self):
        train, val = w4_lora.split_bases(self.rows, [450], 1, 1)
        self.assertEqual(len(train), 1)
        self.assertEqual(len(val), 1)
        self.assertFalse(train & val)
        self.assertEqual(len(w4_lora.select_rows(self.rows, train, [450])), 4)
        self.assertEqual(len(w4_lora.select_rows(self.rows, val, [450])), 4)


class BindingRenameTests(unittest.TestCase):
    """The rename used by w4_bind must be a pure 3-token change."""

    @classmethod
    def setUpClass(cls):
        if not tokenizer_available():
            raise unittest.SkipTest("transformers or the bundled tokenizer is missing")
        import w3_core as core

        cls.core = core
        cls.tok = core.load_tokenizer()
        _, cls.rows = w4_pair.generate_rows([450], 2, 0.5, cls.tok)

    def test_rename_preserves_answer_offsets_and_remote_digit(self):
        from dataset import interpret

        for r in self.rows:
            a, b = w4_bind.parse_candidates(r["code"])
            renamed = w4_bind.rename_candidates(r["code"], a, b, "x", "y")
            self.assertEqual(interpret(renamed), int(r["answer"]), r["id"])
            old, pos = self.core.encode_prompt(
                self.tok, self.core.build_prompt(self.tok, r["code"], "completion"))
            new, new_pos = self.core.encode_prompt(
                self.tok, self.core.build_prompt(self.tok, renamed, "completion"))
            self.assertEqual(pos, new_pos, r["id"])
            self.assertEqual(sum(i != j for i, j in zip(old, new)), 3, r["id"])
            remote, = self.core.span_token_positions(pos, 0, [r["mutated_span"]])[0]
            self.assertEqual(old[remote], new[remote], r["id"])

    def test_rename_keeps_definition_and_fillers(self):
        for r in self.rows:
            a, b = w4_bind.parse_candidates(r["code"])
            renamed = w4_bind.rename_candidates(r["code"], a, b, "x", "y")
            definition = r["code"][r["gold_static_spans"][0][0]:
                                   r["gold_static_spans"][0][1]].split(" = ")[0]
            self.assertIn(definition + " = ", renamed, r["id"])
            self.assertIn("x" + a[1:] + " = ", renamed, r["id"])
            self.assertIn("y" + b[1:] + " = ", renamed, r["id"])

    def test_non_n_prefixed_candidate_is_rejected(self):
        with self.assertRaises(ValueError):
            w4_bind.rename_candidates("x000001 = 1\ny000002 = 2\nresult = x000001\n",
                                      "x000001", "y000002", "a", "b")


class MaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not torch_available():
            raise unittest.SkipTest("torch is missing")
        import torch

        cls.torch = torch
        sys.path.insert(0, str(PROJECT / "week3"))
        import w3_run

        cls.w3 = w3_run

    def test_modes_are_causal_and_shaped(self):
        n = 40
        line_starts = [0, 10, 20, 30]
        gold = [5, 6]
        modes = ["full", "window=8", "local_global=8:first:4", "block=2", "gold_union=8"]
        for spec in modes:
            recipe = self.w3.parse_mode(spec)
            m = self.w3.build_mask(recipe, n, line_starts, gold, None)
            self.assertEqual(tuple(m.shape), (n, n), spec)
            self.assertEqual(int(self.torch.triu(m, diagonal=1).sum()), 0, f"{spec} is not causal")
            self.assertTrue(bool(m.diagonal().all()), f"{spec} hides the diagonal")

    def test_window_budget_and_gold_union_superset(self):
        n = 40
        w = 8
        win = self.w3.build_mask(self.w3.parse_mode(f"window={w}"), n, [0], [5, 6], None)
        gold = self.w3.build_mask(self.w3.parse_mode(f"gold_union={w}"), n, [0], [5, 6], None)
        self.assertTrue(bool((win & ~gold).eq(False).all()), "gold_union is not a superset of window")
        # every row sees at most w keys under the window
        self.assertLessEqual(int(win.sum(dim=1).max()), w)
        # the gold tokens became global
        for g in (5, 6):
            self.assertTrue(bool(gold[g, :g + 1].all()), "gold token does not read all earlier tokens")
            self.assertTrue(bool(gold[g:, g].all()), "gold token is not read by later tokens")

    def test_line_block_is_a_real_cutoff(self):
        n = 40
        m = self.w3.build_mask(self.w3.parse_mode("block=2"), n, [0, 10, 20, 30], [5], None)
        # block 0 = lines 0-1 = rows 0..19; block 1 = lines 2-3 = rows 20..39
        self.assertTrue(bool(m[19, 0]))
        self.assertFalse(bool(m[20, 19]))
        self.assertFalse(bool(m[21, 0]))
        self.assertTrue(bool(m[37, 20]))


class PairedAnalysisTests(unittest.TestCase):
    def test_pair_accuracy_counts_both_twins(self):
        w4_paired = __import__("w4_paired")
        rows = []
        # full: pair 0 both correct; pair 1 one correct. window: a blind model that
        # gives the same answer to both twins, so it can never get a pair right.
        for mode, preds in (("full", ((5, 4), (3, 4))), ("window=64", ((5, 5), (9, 9)))):
            for pid, (p0, p1) in enumerate(preds):
                for twin, pred in enumerate((p0, p1)):
                    gold = (5, 4)[twin]
                    rows.append({
                        "id": f"{mode}_{pid}_t{twin}", "base_program_id": f"b{pid}",
                        "pair_id": f"b{pid}_qA", "twin": str(twin), "variant": "A",
                        "split": "test", "distance_target": "450", "distance_tokens": "450",
                        "family": "paired", "group": "450", "style": "completion",
                        "mode": mode, "n_tokens": "100", "n_code_tokens": "90",
                        "connections": "1", "conn_frac": "0.1", "layers": "2",
                        "gold_n": "3", "gold_gap": "400", "gold_visible_frac": "1",
                        "gold_direct_frac": "1", "gold_min_hops": "1", "gold_max_hops": "1",
                        "pred": str(pred), "gold": str(gold),
                        "correct": str(int(pred == gold)), "p_gold": "0.5",
                        "margin": "0.1", "entropy": "1.0", "sec": "0.1",
                    })
        td = W4 / "_pair_test_tmp"
        td.mkdir(exist_ok=True)
        self.addCleanup(lambda: __import__("shutil").rmtree(td, ignore_errors=True))
        src = td / "per_item.csv"
        with src.open("w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            wr.writeheader()
            wr.writerows(rows)
        sys.argv = ["w4_paired.py", "--per-item", str(src)]
        w4_paired.main()
        with (td / "pair_summary.csv").open(encoding="utf-8") as fh:
            summary = {(r["mode"], r["distance"]): r for r in csv.DictReader(fh)}
            full = summary[("full", "all")]
            win = summary[("window=64", "all")]
            self.assertAlmostEqual(float(full["pair_accuracy"]), 0.5)   # one pair both correct
            self.assertAlmostEqual(float(full["accuracy"]), 0.75)       # 3 of 4 single answers
            self.assertAlmostEqual(float(full["pred_flip_rate"]), 1.0)  # 1 of 2 pairs flips
            self.assertAlmostEqual(float(win["pair_accuracy"]), 0.0)
            self.assertAlmostEqual(float(win["pred_flip_rate"]), 0.0)


class GridStatsTests(unittest.TestCase):
    def test_incomplete_twin_is_not_both_correct(self):
        t = __import__("w4_layout_tables")
        rows = [{"base_program_id": "b0", "variant": "A", "twin": "0", "correct": "1"}]
        self.assertEqual(t.pair_counts(rows), (0, 0, 1))
        rows.append({"base_program_id": "b0", "variant": "A", "twin": "1", "correct": "1"})
        self.assertEqual(t.pair_counts(rows), (1, 1, 0))
        rows[1]["correct"] = "0"
        self.assertEqual(t.pair_counts(rows), (0, 1, 0))


if __name__ == "__main__":
    unittest.main()
