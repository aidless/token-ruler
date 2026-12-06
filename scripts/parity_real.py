#!/usr/bin/env python3
"""Run both CLIs against the real fixture pairs in rust/tests/real/pairs.json."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def _default_rs() -> str:
    exe = "token-ruler.exe" if os.name == "nt" else "token-ruler"
    return os.path.join(str(ROOT), "rust", "target", "release", exe)


RS = os.environ.get("TOKEN_RULER_RS") or _default_rs()
PY = [sys.executable, "-m", "token_ruler"]
ENV = dict(os.environ, PYTHONPATH=str(ROOT))


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    return p.returncode, p.stdout, p.stderr


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default=str(ROOT / "rust" / "tests" / "real" / "pairs.json"))
    args = ap.parse_args()
    if not os.path.isfile(RS):
        print(f"missing Rust binary: {RS}", file=sys.stderr)
        return 2
    pairs = json.loads(Path(args.pairs).read_text(encoding="utf-8"))
    tmp = Path(tempfile.mkdtemp(prefix="token-ruler-real-"))
    mismatches = 0
    for i, pair in enumerate(pairs, 1):
        before = tmp / f"b{i}.txt"
        after = tmp / f"a{i}.txt"
        before.write_text(pair["before"], encoding="utf-8")
        after.write_text(pair["after"], encoding="utf-8")
        for method in ("char4", "word", "tiktoken"):
            py = run(PY + ["measure", "--before", str(before), "--after", str(after), "--method", method], ROOT)
            rs = run([RS, "measure", "--before", str(before), "--after", str(after), "--method", method], ROOT)
            # The Python package may not have tiktoken in CI; it then falls back
            # to char4 and reports that. The Rust build always has tiktoken-rs.
            # Compare only the char4/word methods when the methods differ.
            if method == "tiktoken" and '"method": "char4"' in py[1] and '"method": "tiktoken"' in rs[1]:
                continue
            if py != rs:
                mismatches += 1
                print(f"MISMATCH {pair['name']} method={method}\n py={py}\n rs={rs}", file=sys.stderr)
                break
        else:
            continue
        # stop after first mismatch for this pair; continue to count others
    print(f"REAL MATCH {len(pairs)} pairs x 3 methods, mismatches={mismatches}")
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
