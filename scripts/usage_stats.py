#!/usr/bin/env python3
"""Summarise the token-ruler-rs usage log."""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
from pathlib import Path

DEFAULT_LOG = Path(os.environ.get("TOKEN_RULER_USAGE_LOG", Path.home() / ".local" / "state" / "token-ruler" / "usage.jsonl"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=str(DEFAULT_LOG))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    path = Path(args.log)
    if not path.is_file():
        print(f"no usage log at {path}")
        return 1
    starts, exits = [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        (exits if row.get("kind") == "exit" else starts).append(row)
    elapsed = [r["elapsed_ms"] for r in exits if isinstance(r.get("elapsed_ms"), (int, float))]
    ok = sum(1 for r in exits if r.get("exit") == 0)
    summary = {
        "invocations": len(starts),
        "exits": len(exits),
        "success": ok,
        "failure": len(exits) - ok,
        "p50_ms": round(statistics.median(elapsed), 1) if elapsed else None,
        "p95_ms": round(sorted(elapsed)[max(0, math.ceil(len(elapsed) * 0.95) - 1)], 1) if elapsed else None,
        "first": starts[0]["ts"] if starts else None,
        "last": starts[-1]["ts"] if starts else None,
        "log": str(path),
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(f"invocations: {summary['invocations']}")
        print(f"success/failure: {summary['success']}/{summary['failure']}")
        print(f"p50/p95: {summary['p50_ms']}/{summary['p95_ms']} ms")
        print(f"window: {summary['first']} -> {summary['last']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
