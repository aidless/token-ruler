# token-ruler Rust pilot

This is a parity-first port of the Python CLI, not a replacement yet.

```bash
# this checkout lives under F:\deepseek, and cargo rejects `:` in target paths
CARGO_TARGET_DIR=/tmp/token-ruler-target cargo build --release --manifest-path rust/Cargo.toml
TOKEN_RULER_RS=/tmp/token-ruler-target/release/token-ruler python3 scripts/parity.py
```

On a normal path (CI, a clean clone) `cd rust && cargo build --release` is enough.

## Two parity gates

1. `scripts/parity.py` — 16 hand-written fixture pairs (empty, 1/4/5 chars,
   Chinese, emoji, combining marks, CRLF, whitespace, 100k-char line,
   punctuation, digits, mixed, half-even rounding tie) plus 5 CLI-edge
   invocations. Gate: 21/21.
2. `scripts/parity_real.py` — 60 real-text pairs taken from this repository
   (markdown, Python, Cargo files, examples), each run through `char4`, `word`
   and `tiktoken`. Gate: 0 mismatches.

The second set is deliberately collected by `scripts/collect_real_fixtures.py`
from actual repository text, not from the same generator as the first set, so
it can catch assumptions the hand-written fixtures encode.

`cargo test` adds six Rust unit/property tests (newline normalization is
idempotent, `char4` is `ceil(chars/4)`, `saved = before - after` always holds,
half-even rounding, JSON round-trip, method labels). CI also runs `cargo fmt
--check` and `cargo clippy -- -D warnings`.

Both gates run on Ubuntu, macOS and Windows (CI matrix). The Windows run caught
a real Python bug: `bench` printed the Chinese `均值` header to a cp1252 pipe
and crashed. `token_ruler/cli.py` now reconfigures stdout/stderr to UTF-8, so
the Python and Rust outputs are byte-identical on all three platforms.

## Hot-path profiling (profile before porting)

`scripts/hotpath.py` applies the fast-anything rule to this pilot: interleave
Python and Rust runs, measure which method dominates, and require byte-for-byte
parity before calling anything a port candidate.

```bash
python3 scripts/hotpath.py --repeat 3 --limit 6 --report notes/hotpath.md
python3 scripts/hotpath.py --selftest
```

Measured on 2026-12-06 (6 real pairs, 3 interleaved repetitions): `tiktoken`
was 74.4% of Python time but only 1.07x faster in Rust (474.49 ms vs 509.21 ms);
`word` and `char4` were ~25x faster but only 13.6% and 12.0% of Python time.
All three methods had byte-for-byte parity. The port-candidate rule (parity,
>=2x speedup, >=20% of Python time) therefore selects **none**: the tokenizer
table load is the bottleneck, not the Python implementation.

## Usage probe

To decide whether the Rust binary deserves to replace the Python entry point,
install it behind a logging wrapper:

```bash
install -m 755 target/release/token-ruler ~/.local/bin/token-ruler
install -m 755 scripts/token_ruler_rs.py ~/.local/bin/token-ruler-rs
token-ruler-rs measure --before a.txt --after b.txt
python3 scripts/usage_stats.py
```

`token-ruler-rs` appends one JSONL row per invocation (timestamp, argv, cwd)
and one exit row (exit code, elapsed ms) to
`~/.local/state/token-ruler/usage.jsonl`. `scripts/usage_stats.py` prints
invocations, success/failure, p50/p95 and the observation window.

Decision rule: after two weeks, if there are fewer than 100 invocations, keep
Python as the entry point; if there are 100+ invocations and 0 semantic
differences, consider switching the entry point.

## Release binaries

The `Rust release` workflow builds three targets and attaches them to a release:

- `token-ruler-linux-x86_64`
- `token-ruler-macos-arm64`
- `token-ruler-windows-x86_64.exe`

Pilot release: `v0.1.0-rust.2` (prerelease; Linux 4.9 MB, macOS 4.3 MB, Windows 3.8 MB).
The release also attaches `SHA256SUMS`. Download and run:

```bash
curl -L -o token-ruler \
  https://github.com/aidless/token-ruler/releases/download/v0.1.0-rust.2/token-ruler-linux-x86_64
chmod +x token-ruler
./token-ruler measure --before a.txt --after b.txt
```

Measured on 2026-12-05:

- binary: 4.9 MB
- 30 short invocations: Rust 0.168 s vs Python 3.026 s (~18×)
- realistic 12 KB pair (100 runs): Rust 2.47 ms vs Python 76.82 ms (~31×)
- 1 MB input: Rust 0.02 s / 7.1 MB RSS vs Python 0.15 s / 19.6 MB RSS
- 4 MB input: Rust 0.03 s / 14.3 MB RSS vs Python 0.13 s / 27.5 MB RSS
- `tiktoken` 19.5 KB input: Python 0.53–0.67 s vs Rust 0.41–0.48 s (~1.3× only,
  tokenizer-table load dominates)

## Optional pre-commit probe

`scripts/token-ruler-hook.sh` measures each staged `*.md/*.py/*.rs/*.txt` file
with `char4` and logs the call through `token-ruler-rs`. It is a probe, not a
gate. Install it with `scripts/install-hook.sh`; an existing `pre-commit` is
kept as `.git/hooks/pre-commit.local` and chained.

## Memory and size limits

The CLI reads both files fully into memory. `scripts/size_gate.py --limit 2097152`
fails if any shipped `examples/*.txt` grows past 2 MiB; CI runs it. This is a
guard for the example corpus, not a streaming implementation. A 100 MB input
would still allocate ~200 MB plus the tokenizer table.
