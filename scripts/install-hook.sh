#!/usr/bin/env bash
# Install the optional token-ruler pre-commit probe, chaining any existing hook.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
HOOK="$ROOT/.git/hooks/pre-commit"
SRC="$ROOT/scripts/token-ruler-hook.sh"
mkdir -p "$ROOT/.git/hooks"
if [ -f "$HOOK" ] && ! grep -q 'token-ruler hook:' "$HOOK"; then
  cp "$HOOK" "$ROOT/.git/hooks/pre-commit.local"
  echo "kept the existing hook as .git/hooks/pre-commit.local"
fi
cp "$SRC" "$HOOK"
chmod +x "$HOOK"
echo "installed $HOOK"
