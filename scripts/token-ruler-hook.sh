#!/usr/bin/env bash
# Optional pre-commit probe: measure every staged text file with the Rust CLI.
# It is a measurement, not a gate: it exits non-zero only when the binary is
# missing or the measurement itself fails.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
LOCAL="$ROOT/.git/hooks/pre-commit.local"
if [ -x "$LOCAL" ]; then
  "$LOCAL" "$@"
fi
if [ -n "${TOKEN_RULER_BIN:-}" ]; then
  BIN="$TOKEN_RULER_BIN"
elif command -v token-ruler-rs >/dev/null 2>&1; then
  BIN="$(command -v token-ruler-rs)"
elif command -v token-ruler >/dev/null 2>&1; then
  BIN="$(command -v token-ruler)"
elif [ -x "$ROOT/rust/target/release/token-ruler" ]; then
  BIN="$ROOT/rust/target/release/token-ruler"
else
  echo "token-ruler hook: binary not found; set TOKEN_RULER_BIN" >&2
  exit 1
fi
FILES=$(git diff --cached --name-only --diff-filter=ACM -- '*.md' '*.py' '*.rs' '*.txt' || true)
[ -z "$FILES" ] && exit 0
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
n=0
for f in $FILES; do
  git show "HEAD:$f" > "$TMP/before.txt" 2>/dev/null || : > "$TMP/before.txt"
  git show ":$f" > "$TMP/after.txt"
  "$BIN" measure --before "$TMP/before.txt" --after "$TMP/after.txt" --method char4 >/dev/null
  n=$((n+1))
done
echo "token-ruler hook: $n staged text file(s) measured"
