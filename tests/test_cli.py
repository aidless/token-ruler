"""Unit tests for token-ruler (stdlib unittest only)."""
from __future__ import annotations

import contextlib
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from typing import ClassVar
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from token_ruler.cli import main

EXAMPLES = os.path.join(ROOT, "examples")
BEFORE = os.path.join(EXAMPLES, "before_sample.txt")
AFTER = os.path.join(EXAMPLES, "after_sample.txt")


def run_cli(argv: list[str]) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(argv)
    return code, out.getvalue()


def read(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


class MeasureTests(unittest.TestCase):
    def test_measure_example_numbers(self):
        code, output = run_cli(["measure", "--before", BEFORE, "--after", AFTER])
        result = json.loads(output)
        before_tokens = math.ceil(len(read(BEFORE)) / 4)
        after_tokens = math.ceil(len(read(AFTER)) / 4)
        self.assertEqual(code, 0)
        self.assertEqual(result["before_tokens"], before_tokens)
        self.assertEqual(result["after_tokens"], after_tokens)
        self.assertEqual(result["saved"], before_tokens - after_tokens)
        self.assertEqual(result["saved_pct"], round(result["saved"] / before_tokens * 100, 2))
        self.assertEqual(result["method"], "char4")

    def test_saved_pct_formula(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = os.path.join(tmp, "before.txt")
            after = os.path.join(tmp, "after.txt")
            with open(before, "w", encoding="utf-8") as handle:
                handle.write("x" * 400)  # 100 tokens
            with open(after, "w", encoding="utf-8") as handle:
                handle.write("y" * 100)  # 25 tokens
            _, output = run_cli(["measure", "--before", before, "--after", after])
            result = json.loads(output)
        self.assertEqual(result["before_tokens"], 100)
        self.assertEqual(result["after_tokens"], 25)
        self.assertEqual(result["saved"], 75)
        self.assertEqual(result["saved_pct"], 75.0)

    def test_empty_before_reports_no_percentage(self):
        """before=0 时百分比无定义：必须是 null，不是 0.0。

        2026-12-04 五问第 3 条实测：空 before + 非空 after 输出
        {"saved": -87, "saved_pct": 0.0}——负节省被读成「没有变化」。
        """
        with tempfile.TemporaryDirectory() as tmp:
            before = os.path.join(tmp, "before.txt")
            after = os.path.join(tmp, "after.txt")
            open(before, "w", encoding="utf-8").close()
            with open(after, "w", encoding="utf-8") as handle:
                handle.write("x" * 400)  # 100 tokens
            _, output = run_cli(["measure", "--before", before, "--after", after])
            result = json.loads(output)
        self.assertEqual(result["before_tokens"], 0)
        self.assertEqual(result["saved"], -100)
        self.assertIsNone(result["saved_pct"])

    def test_bench_renders_undefined_pct_as_na(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "before_empty.txt"), "w", encoding="utf-8") as handle:
                handle.write("")
            with open(os.path.join(tmp, "after_empty.txt"), "w", encoding="utf-8") as handle:
                handle.write("x" * 40)
            with open(os.path.join(tmp, "before_ok.txt"), "w", encoding="utf-8") as handle:
                handle.write("x" * 400)
            with open(os.path.join(tmp, "after_ok.txt"), "w", encoding="utf-8") as handle:
                handle.write("x" * 100)
            code, output = run_cli(["bench", "--cases", tmp])
        self.assertEqual(code, 0)
        self.assertIn("| empty | 0 | 10 | -10 | n/a | char4 |", output)
        self.assertIn("| **均值 (n=2)** | 50.0 | 17.5 | 32.5 | 75.0 | char4 |", output)

    def test_word_method(self):
        _, output = run_cli(["measure", "--before", BEFORE, "--after", AFTER, "--method", "word"])
        result = json.loads(output)
        self.assertEqual(result["before_tokens"], len(read(BEFORE).split()))
        self.assertEqual(result["after_tokens"], len(read(AFTER).split()))
        self.assertEqual(result["method"], "word")

    def test_tiktoken_missing_falls_back_to_char4(self):
        with patch.dict(sys.modules, {"tiktoken": None}):
            code, output = run_cli(["measure", "--before", BEFORE, "--after", AFTER, "--method", "tiktoken"])
        result = json.loads(output)
        self.assertEqual(code, 0)
        self.assertEqual(result["method"], "char4")
        self.assertEqual(result["before_tokens"], math.ceil(len(read(BEFORE)) / 4))

    def test_main_forces_utf8_on_output_streams(self):
        class FakeStream(io.StringIO):
            def __init__(self):
                super().__init__()
                self.reconfigured = None

            def reconfigure(self, **kwargs):
                self.reconfigured = kwargs

        out, err = FakeStream(), FakeStream()
        with patch.object(sys, "stdout", out), patch.object(sys, "stderr", err):
            code = main(["measure", "--before", BEFORE, "--after", AFTER])
        self.assertEqual(code, 0)
        self.assertEqual(out.reconfigured, {"encoding": "utf-8"})
        self.assertEqual(err.reconfigured, {"encoding": "utf-8"})

    def test_missing_file_returns_nonzero(self):
        proc = subprocess.run(
            [sys.executable, "-m", "token_ruler", "measure", "--before", "/no/such/before.txt",
             "--after", AFTER],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(proc.returncode, 0)


class BenchTests(unittest.TestCase):
    def test_bench_table_and_mean(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, before_text, after_text in (
                ("a", "x" * 400, "x" * 100),
                ("b", "x" * 200, "x" * 160),
            ):
                with open(os.path.join(tmp, "before_" + name + ".txt"), "w", encoding="utf-8") as handle:
                    handle.write(before_text)
                with open(os.path.join(tmp, "after_" + name + ".txt"), "w", encoding="utf-8") as handle:
                    handle.write(after_text)
            code, output = run_cli(["bench", "--cases", tmp])
        self.assertEqual(code, 0)
        self.assertIn("| case | before_tokens | after_tokens | saved | saved_pct | method |", output)
        self.assertIn("| a | 100 | 25 | 75 | 75.0 | char4 |", output)
        self.assertIn("| b | 50 | 40 | 10 | 20.0 | char4 |", output)
        self.assertIn("**均值 (n=2)**", output)
        self.assertIn("| 75.0 | 32.5 | 42.5 | 47.5 | char4 |", output)


class AiClubCorpusTests(unittest.TestCase):
    """ai-club 真实正文 fixture：bench 的输入/输出必须可复算。"""
    CASES = os.path.join(EXAMPLES, "ai-club-cases")
    EXPECTED: ClassVar[dict] = {
        "trunc_65563": (921, 125),
        "long_65564": (4348, 103),
        "slogan_65578": (228, 67),
        "deep_65559": (6776, 51),
        "byline_65577": (5134, 76),
    }

    def test_fixture_pairs_complete(self):
        self.assertTrue(os.path.isdir(self.CASES))
        for name in self.EXPECTED:
            self.assertTrue(os.path.isfile(os.path.join(self.CASES, f"before_{name}.txt")))
            self.assertTrue(os.path.isfile(os.path.join(self.CASES, f"after_{name}.txt")))

    def test_char_counts_match_recorded(self):
        for name, (b, a) in self.EXPECTED.items():
            with self.subTest(name=name):
                self.assertEqual(len(read(os.path.join(self.CASES, f"before_{name}.txt")).strip()), b)
                self.assertEqual(len(read(os.path.join(self.CASES, f"after_{name}.txt")).strip()), a)

    def test_bench_recomputes_from_fixture(self):
        code, output = run_cli(["bench", "--cases", self.CASES, "--method", "char4"])
        self.assertEqual(code, 0)
        self.assertIn("**均值 (n=5)**", output)
        for name in self.EXPECTED:
            # 按磁盘实际字节长度复算（fixture 末尾有换行），不是 strip 后长度
            actual = len(read(os.path.join(self.CASES, f"before_{name}.txt")))
            self.assertIn(f"| {name} | {math.ceil(actual/4)} |", output)
        self.assertIn("| 90.42 | char4 |", output)

    def test_mutation_missing_after_is_red(self):
        # 注入反证：删掉 after 配对必须 exit≠0（cli 抛 SystemExit）
        with tempfile.TemporaryDirectory() as tmp:
            import shutil
            shutil.copy(os.path.join(self.CASES, "before_trunc_65563.txt"),
                        os.path.join(tmp, "before_a.txt"))
            with self.assertRaises(SystemExit) as ctx:
                run_cli(["bench", "--cases", tmp])
            self.assertNotEqual(ctx.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
