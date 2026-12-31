#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/../.." || exit 1
tmp_dir="$(mktemp -d)"
tmp_file="$(mktemp)"
python3 -B -m unittest tests.test_anti_cheat -v >"$tmp_file" 2>&1
status=$?
tail -n 60 "$tmp_file"
rm -f "$tmp_file"
if [ "$status" -ne 0 ]; then
  rm -rf "$tmp_dir"
  exit 1
fi
python3 -B audit/compliance_scan.py --out-dir "$tmp_dir" --skip-patch-apply >"$tmp_dir/scan.log" 2>&1
status=$?
cat "$tmp_dir/scan.log"
rm -rf "$tmp_dir"
if [ "$status" -ne 0 ]; then
  exit 1
fi
exit 0
