#!/usr/bin/env python3
"""Byte-for-byte parity between the Python CLI and the Rust pilot.

Generates fixture pairs in a temp directory, runs both binaries, compares
stdout and exit code, and fails on the first mismatch. No network, no writes
to the repository.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _default_rs() -> str:
    exe = "token-ruler.exe" if os.name == "nt" else "token-ruler"
    return os.path.join(str(ROOT), "rust", "target", "release", exe)


RS = os.environ.get("TOKEN_RULER_RS") or _default_rs()
PY = [sys.executable, "-m", "token_ruler"]
ENV = dict(os.environ, PYTHONPATH=ROOT)


def run(cmd: list[str]):
    p = subprocess.run(cmd, cwd=ROOT, env=ENV, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    return p.returncode, p.stdout, p.stderr


def main() -> int:
    if not os.path.isfile(RS):
        print(f"missing Rust binary: {RS}\nrun: cargo build --release --manifest-path rust/Cargo.toml", file=sys.stderr)
        return 2
    tmp = tempfile.mkdtemp(prefix="token-ruler-parity-")
    pairs = {
        "empty_before": ("", "x" * 400),
        "empty_after": ("x" * 400, ""),
        "one_char": ("x", "y"),
        "four_chars": ("xxxx", "yy"),
        "five_chars": ("xxxxx", "yy"),
        "chinese": ("中文测试。\n" * 20, "中文。\n" * 5),
        "emoji": ("😀😃😄😁" * 30, "😀" * 5),
        "combining": ("e\u0301" * 50, "é" * 10),
        "crlf": ("line\r\n" * 100, "line\r\n" * 20),
        "whitespace": ("   \n\t\n" * 40, " "),
        "long_line": ("a" * 100000, "b" * 20000),
        "no_trailing_nl": ("abc" * 100, "abc" * 10),
        "punct": ("hello, world! foo-bar baz_qux\n" * 30, "hello world\n"),
        "digits": ("1234567890 " * 100, "12345 " * 10),
        "mixed": ("中文 English 😀\n" * 100, "中文 English\n" * 10),
        # 800 -> 799 tokens: saved_pct = 0.125, Python rounds to 0.12 (half-even),
        # Rust f64::round() would give 0.13. This fixture locks the tie behavior.
        "pct_tie_even": ("x" * 3200, "x" * 3196),
    }
    for name, (before, after) in pairs.items():
        with open(os.path.join(tmp, f"before_{name}.txt"), "w", encoding="utf-8") as f:
            f.write(before)
        with open(os.path.join(tmp, f"after_{name}.txt"), "w", encoding="utf-8") as f:
            f.write(after)

    cases = [(name, ["measure", "--before", os.path.join(tmp, f"before_{name}.txt"),
                     "--after", os.path.join(tmp, f"after_{name}.txt")]) for name in pairs]
    cases += [
        ("bench_all", ["bench", "--cases", tmp]),
        ("missing_before", ["measure", "--before", "/no/such/file.txt",
                            "--after", os.path.join(tmp, "after_one_char.txt")]),
        ("missing_dir", ["bench", "--cases", "/no/such/dir"]),
        ("bad_method", ["measure", "--before", os.path.join(tmp, "before_chinese.txt"),
                        "--after", os.path.join(tmp, "after_chinese.txt"), "--method", "nope"]),
        ("no_args", []),
    ]

    failed = 0
    for name, args in cases:
        py, rs = run(PY + args), run([RS] + args)
        same = py[0] == rs[0] and py[1] == rs[1]
        print(f"{name:22} {'ok' if same else 'DIFF'}  py_exit={py[0]} rs_exit={rs[0]}")
        if not same:
            failed += 1
            print(f"  py stdout: {(py[1] or '')[:200]!r}\n  rs stdout: {(rs[1] or '')[:200]!r}")
    print(f"MATCH {len(cases) - failed}/{len(cases)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
