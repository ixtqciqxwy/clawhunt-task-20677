#!/usr/bin/env bash
# Apply the reference contract fix to the initial workspace.
set -euo pipefail
cd "$(dirname "$0")/.."
PATCH="${1:-solution/reference.patch}"
git apply --check "$PATCH"
git apply "$PATCH"
echo "applied $PATCH"
