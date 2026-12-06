# token-ruler Rust pilot

This is a parity-first port of the Python CLI, not a replacement yet.

```bash
# this checkout lives under F:\deepseek, and cargo rejects `:` in target paths
CARGO_TARGET_DIR=/tmp/token-ruler-target cargo build --release --manifest-path rust/Cargo.toml
TOKEN_RULER_RS=/tmp/token-ruler-target/release/token-ruler python3 scripts/parity.py
```

On a normal path (CI, a clean clone) `cd rust && cargo build --release` is enough.

The parity script generates 16 fixture pairs (empty, 1/4/5 chars, Chinese,
emoji, combining marks, CRLF, whitespace, 100k-char line, punctuation, digits,
mixed, half-even rounding tie), plus 5 CLI-edge invocations (bench, missing
file, missing dir, bad method, no args). It runs both CLIs and compares stdout
+ exit code. 21/21 is the gate for even considering the Rust binary as an entry point.

Measured on 2026-12-05:

- binary: 4.9 MB
- 30 short invocations: Rust 0.168 s vs Python 3.026 s (~18×)
- realistic 12 KB pair (100 runs): Rust 2.47 ms vs Python 76.82 ms (~31×)
- 1 MB input: Rust 0.02 s / 7.1 MB RSS vs Python 0.15 s / 19.6 MB RSS
- 4 MB input: Rust 0.03 s / 14.3 MB RSS vs Python 0.13 s / 27.5 MB RSS
