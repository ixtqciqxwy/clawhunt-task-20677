#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
set -eu
cd "$(dirname "$0")/.."
if git apply --reverse --check solution/reference.patch 2>/dev/null; then
  echo "reference patch already applied"
  exit 0
fi
git apply --check solution/reference.patch
git apply solution/reference.patch
echo "reference patch applied"
