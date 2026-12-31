#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
set -eu
cd "$(dirname "$0")/.."
if [ "${ALT:-0}" = "1" ]; then
  PATCH="solution/alt_impl.patch"
  NAME="alternate"
else
  PATCH="solution/reference.patch"
  NAME="reference"
fi
if git apply --reverse --check "$PATCH" 2>/dev/null; then
  echo "$NAME patch already applied"
  exit 0
fi
git apply --check "$PATCH"
git apply "$PATCH"
echo "$NAME patch applied"
