#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
export REQUIRE_LIVE_INFRA=1
cd "$(dirname "$0")/../.." || exit 1
tmp_file="$(mktemp)"
python3 -B -m unittest tests.test_live_integration -v >"$tmp_file" 2>&1
status=$?
tail -n 60 "$tmp_file"
rm -f "$tmp_file"
if [ "$status" -ne 0 ]; then
  exit 1
fi
exit 0
