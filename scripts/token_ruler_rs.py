#!/usr/bin/env python3
"""Run the Rust token-ruler binary, append one usage record, then exec it.

Install as `token-ruler-rs` on PATH; it writes JSONL to
`$TOKEN_RULER_USAGE_LOG` or `~/.local/state/token-ruler/usage.jsonl`.
The record is written before exec so a crashing binary still leaves evidence.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_BIN = Path.home() / ".local" / "bin" / "token-ruler"
LOG = Path(os.environ.get("TOKEN_RULER_USAGE_LOG", Path.home() / ".local" / "state" / "token-ruler" / "usage.jsonl"))


def main() -> int:
    binary = Path(os.environ.get("TOKEN_RULER_BIN", DEFAULT_BIN))
    if not binary.is_file():
        print(f"token-ruler-rs: binary not found: {binary}", file=sys.stderr)
        return 127
    LOG.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "argv": sys.argv[1:],
            "cwd": os.getcwd(),
            "pid": os.getpid(),
        }, ensure_ascii=False) + "\n")
    try:
        proc = subprocess.run([str(binary), *sys.argv[1:]], check=False)
    finally:
        elapsed = time.time() - started
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "kind": "exit",
                "exit": proc.returncode if "proc" in locals() else None,
                "elapsed_ms": round(elapsed * 1000, 1),
            }, ensure_ascii=False) + "\n")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
