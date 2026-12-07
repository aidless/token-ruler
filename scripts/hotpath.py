#!/usr/bin/env python3
"""Profile first, then port: an interleaved Python/Rust hot-path report.

The fast-anything lesson applied to token-ruler: do not ask "is Rust faster?"
in the abstract. Measure which method dominates, interleave the two binaries to
cancel machine drift, and require byte-for-byte parity before calling a method
a port candidate.

  python3 scripts/hotpath.py --repeat 5 --report notes/hotpath.md
  python3 scripts/hotpath.py --selftest
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-m", "token_ruler"]
ENV = dict(os.environ, PYTHONPATH=str(ROOT))
METHODS = ("char4", "word", "tiktoken")


def default_rs() -> str:
    exe = "token-ruler.exe" if os.name == "nt" else "token-ruler"
    return os.environ.get("TOKEN_RULER_RS") or str(ROOT / "rust" / "target" / "release" / exe)


def timed(cmd: list[str], cwd: Path = ROOT) -> dict:
    import time

    start = time.perf_counter()
    p = subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, timeout=60)
    ms = (time.perf_counter() - start) * 1000
    return {"ms": ms, "exit": p.returncode, "stdout": p.stdout, "stderr": p.stderr}


def measure_case(rs: str, before: Path, after: Path, method: str, repeat: int) -> dict:
    """Interleave the implementations; alternate which one runs first."""
    args = ["measure", "--before", str(before), "--after", str(after), "--method", method]
    py_ms, rs_ms = [], []
    parity = True
    errors = []
    for i in range(repeat):
        order = (("py", PY + args), ("rs", [rs] + args)) if i % 2 == 0 else (("rs", [rs] + args), ("py", PY + args))
        results = {}
        for label, cmd in order:
            r = timed(cmd)
            results[label] = r
            (py_ms if label == "py" else rs_ms).append(r["ms"])
            if r["exit"] != 0:
                errors.append(f"{label} exit={r['exit']}: {r['stderr'][:160]!r}")
        if results["py"]["stdout"] != results["rs"]["stdout"] or results["py"]["exit"] != results["rs"]["exit"]:
            parity = False
    return {"method": method, "py_ms": py_ms, "rs_ms": rs_ms, "parity": parity, "errors": errors}


def analyze(records: list[dict]) -> dict:
    """Pure function: per-method medians, Python time share, and port verdict."""
    rows = []
    total_py = sum(statistics.median(r["py_ms"]) for r in records) or 1.0
    for r in records:
        py = statistics.median(r["py_ms"])
        rs = statistics.median(r["rs_ms"])
        rows.append({
            "method": r["method"],
            "py_ms": round(py, 3),
            "rs_ms": round(rs, 3),
            "speedup": round(py / rs, 2) if rs else None,
            "py_share_pct": round(py / total_py * 100, 1),
            "parity": r["parity"],
            "errors": r["errors"],
        })
    rows.sort(key=lambda r: r["py_ms"], reverse=True)
    hotspot = rows[0]["method"] if rows else None
    # Port only what is both hot and meaningfully faster. A 30x char4 win does
    # not justify porting a tokenizer whose table load dominates its runtime.
    candidates = [r["method"] for r in rows if r["parity"] and r["speedup"] and r["speedup"] >= 2 and r["py_share_pct"] >= 20]
    return {"rows": rows, "hotspot": hotspot, "port_candidates": candidates,
            "parity_ok": all(r["parity"] for r in rows)}


def render(report: dict, repeat: int, cases: int) -> str:
    lines = ["# token-ruler hot-path report", "",
             f"Interleaved A/B, {repeat} repetitions per method, {cases} real fixture pairs.", "",
             "| method | Python median ms | Rust median ms | speedup | Python time share | parity |",
             "|---|---:|---:|---:|---:|:---:|"]
    for r in report["rows"]:
        lines.append(f"| {r['method']} | {r['py_ms']} | {r['rs_ms']} | {r['speedup']}x | {r['py_share_pct']}% | {'ok' if r['parity'] else 'DIFF'} |")
    lines += ["", f"**Hotspot:** `{report['hotspot']}`",
              f"**Port candidates (parity ok, >=2x, >=20% of Python time):** {', '.join(report['port_candidates']) or 'none'}", "",
              "Rule: profile first, port only the hot functions, and never claim a",
              "whole-program speedup from a single method's number.", ""]
    return "\n".join(lines)


def selftest() -> int:
    checks = 0

    def ok(name: str, cond: bool):
        nonlocal checks
        if not cond:
            raise AssertionError(name)
        checks += 1
        print(f"PASS {name}")

    rec = [
        {"method": "char4", "py_ms": [10.0, 12.0], "rs_ms": [1.0, 1.0], "parity": True, "errors": []},
        {"method": "tiktoken", "py_ms": [500.0, 500.0], "rs_ms": [400.0, 400.0], "parity": True, "errors": []},
        {"method": "word", "py_ms": [8.0, 8.0], "rs_ms": [1.0, 1.0], "parity": True, "errors": []},
    ]
    rep = analyze(rec)
    ok("hotspot is the dominant method, not the biggest speedup", rep["hotspot"] == "tiktoken")
    ok("a 1.25x tokenizer is not a port candidate", rep["port_candidates"] == [])
    ok("time share is computed from medians", rep["rows"][0]["py_share_pct"] == 96.3)
    bad = analyze([{"method": "char4", "py_ms": [10.0], "rs_ms": [1.0], "parity": False, "errors": ["DIFF"]}])
    ok("parity failure blocks candidacy", bad["port_candidates"] == [] and not bad["parity_ok"])
    ok("report states the selection rule", "profile first" in render(rep, 2, 1))
    print(f"selftest OK ({checks} checks)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pairs", default=str(ROOT / "rust" / "tests" / "real" / "pairs.json"))
    ap.add_argument("--repeat", type=int, default=5)
    ap.add_argument("--limit", type=int, default=6, help="fixture pairs per method")
    ap.add_argument("--methods", default=",".join(METHODS))
    ap.add_argument("--report", help="write the markdown report here")
    ap.add_argument("--json", help="write raw analysis JSON here")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    rs = default_rs()
    if not Path(rs).is_file():
        print(f"missing Rust binary: {rs}", file=sys.stderr)
        return 2
    pairs = json.loads(Path(args.pairs).read_text(encoding="utf-8"))[: args.limit]
    if not pairs:
        print("no fixture pairs", file=sys.stderr)
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="token-ruler-hotpath-"))
    records = []
    for method in args.methods.split(","):
        if method not in METHODS:
            print(f"unknown method {method}", file=sys.stderr)
            return 2
        for pair in pairs:
            before, after = tmp / "before.txt", tmp / "after.txt"
            before.write_text(pair["before"], encoding="utf-8")
            after.write_text(pair["after"], encoding="utf-8")
            records.append(measure_case(rs, before, after, method, args.repeat))
    # Aggregate the per-fixture samples by method before analyzing.
    grouped = []
    for method in args.methods.split(","):
        subset = [r for r in records if r["method"] == method]
        grouped.append({"method": method,
                        "py_ms": [x for r in subset for x in r["py_ms"]],
                        "rs_ms": [x for r in subset for x in r["rs_ms"]],
                        "parity": all(r["parity"] for r in subset),
                        "errors": [e for r in subset for e in r["errors"]]})
    report = analyze(grouped)
    text = render(report, args.repeat, len(pairs))
    print(text)
    if args.report:
        p = Path(args.report)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["parity_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
