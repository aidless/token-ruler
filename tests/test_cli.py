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
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from token_ruler.cli import main  # noqa: E402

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

    def test_missing_file_returns_nonzero(self):
        proc = subprocess.run(
            [sys.executable, "-m", "token_ruler", "measure", "--before", "/no/such/before.txt",
             "--after", AFTER],
            cwd=ROOT, capture_output=True, text=True,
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


if __name__ == "__main__":
    unittest.main()
