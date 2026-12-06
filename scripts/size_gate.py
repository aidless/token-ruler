#!/usr/bin/env python3
"""Fail when a text fixture exceeds a byte budget.

The Rust CLI reads the whole file into memory, so one huge bench fixture can
take the process down before any row is printed. This gate keeps the shipped
example corpus bounded; it is not a general-purpose limit.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

DEFAULT_LIMIT = 2 * 1024 * 1024


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="examples")
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    args = ap.parse_args()
    root = pathlib.Path(args.cases)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 1
    bad = []
    for p in sorted(root.glob("*.txt")):
        size = p.stat().st_size
        if size > args.limit:
            bad.append((str(p), size))
    for path, size in bad:
        print(f"OVERSIZE {path}: {size} bytes > {args.limit}")
    print(f"checked {len(list(root.glob('*.txt')))} files, oversize={len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
