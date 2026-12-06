"""token-ruler CLI: measure and benchmark token savings between two texts."""
from __future__ import annotations

import argparse
import json
import os
import sys

from .estimator import CHAR4, METHODS, estimate_tokens


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError as exc:
        raise SystemExit(f"token-ruler: cannot read {path}: {exc}") from exc


def _measure(before: str, after: str, method: str) -> dict:
    before_tokens, effective = estimate_tokens(before, method)
    # Use the effective method on both sides: a tiktoken fallback must not
    # produce a mixed-method difference.
    after_tokens, _ = estimate_tokens(after, effective)
    saved = before_tokens - after_tokens
    # before=0 时百分比无定义：写 0.0 会读成「没有变化」，掩盖 saved 为负的事实。
    saved_pct = round(saved / before_tokens * 100, 2) if before_tokens else None
    return {
        "before_tokens": before_tokens,
        "after_tokens": after_tokens,
        "saved": saved,
        "saved_pct": saved_pct,
        "method": effective,
    }


def _bench(cases: str, method: str) -> list[dict]:
    if not os.path.isdir(cases):
        raise SystemExit(f"token-ruler: not a directory: {cases}")
    names = sorted(
        name[len("before_") : -len(".txt")]
        for name in os.listdir(cases)
        if name.startswith("before_") and name.endswith(".txt")
    )
    if not names:
        raise SystemExit(f"token-ruler: no before_*.txt in {cases}")
    rows = []
    for name in names:
        before_path = os.path.join(cases, "before_" + name + ".txt")
        after_path = os.path.join(cases, "after_" + name + ".txt")
        if not os.path.isfile(after_path):
            raise SystemExit(f"token-ruler: missing pair for case {name!r}: {after_path}")
        row = _measure(_read(before_path), _read(after_path), method)
        row["case"] = name
        rows.append(row)
    return rows


def _pct_text(value) -> str:
    """空 before 的百分比无定义，渲染成 n/a 而不是 0.0。"""
    return "n/a" if value is None else str(value)


def _render_bench(rows: list[dict]) -> str:
    lines = [
        "| case | before_tokens | after_tokens | saved | saved_pct | method |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['case']} | {row['before_tokens']} | {row['after_tokens']} | "
            f"{row['saved']} | {_pct_text(row['saved_pct'])} | {row['method']} |"
        )
    n = len(rows)
    mean = lambda key: round(sum(row[key] for row in rows) / n, 2)
    pcts = [row["saved_pct"] for row in rows if row["saved_pct"] is not None]
    mean_pct = round(sum(pcts) / len(pcts), 2) if pcts else "n/a"
    lines.append(
        f"| **均值 (n={n})** | {mean('before_tokens')} | {mean('after_tokens')} | "
        f"{mean('saved')} | {mean_pct} | {rows[0]['method']} |"
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="token-ruler", description="量文本压缩省了多少 token")
    sub = parser.add_subparsers(dest="command", required=True)
    measure = sub.add_parser("measure", help="对比两份文本并输出 JSON")
    measure.add_argument("--before", required=True)
    measure.add_argument("--after", required=True)
    measure.add_argument("--method", choices=METHODS, default=CHAR4)
    bench = sub.add_parser("bench", help="目录下 before_*.txt / after_*.txt 配对出 Markdown 表")
    bench.add_argument("--cases", required=True)
    bench.add_argument("--method", choices=METHODS, default=CHAR4)
    return parser


def main(argv: list[str] | None = None) -> int:
    # Windows pipes default to the ANSI code page (cp1252), which cannot encode
    # the Chinese header in `bench`. Force UTF-8 so the CLI is byte-identical
    # with the Rust port on every platform.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if args.command == "measure":
        print(json.dumps(_measure(_read(args.before), _read(args.after), args.method), ensure_ascii=False))
    else:
        print(_render_bench(_bench(args.cases, args.method)))
    return 0
