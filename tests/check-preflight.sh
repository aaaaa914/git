#!/bin/sh
# Exercise failures deterministically, even if a runner has a real ARM compiler.
set -eu
cd "$(dirname "$0")/.."
# The cases below need a native compiler. Say so instead of failing at the first gcc call.
command -v gcc >/dev/null 2>&1 || { echo 'gcc is not on PATH. This test needs a native compiler.' >&2; exit 1; }
tmp=$(mktemp -d)
trap 'rm -f "$tmp/report" && rmdir "$tmp"' EXIT
expect_failure() {
    expected=$1
    shift
    status=0
    "$@" > "$tmp/report" 2>&1 || status=$?
    if [ "$status" -ne 1 ] || ! grep -Fq "$expected" "$tmp/report"; then
        cat "$tmp/report"
        exit 1
    fi
}

expect_failure '[FAIL] arm: ARM compiler not found' env ARM_CC="$tmp/no-compiler" sh tools/guest-preflight.sh "$PWD"
grep -Fq '[PASS] source:' "$tmp/report"
grep -Eq '^\[INFO\] tools: .+gcc|^\[INFO\] tools: gcc' "$tmp/report"
expect_failure '[FAIL] source:' env ARM_CC="$tmp/no-compiler" sh tools/guest-preflight.sh "$tmp"
case "$(gcc -dumpmachine)" in
    arm*-linux-*) : ;;
    *) expect_failure '[FAIL] arm: Expected' env ARM_CC=gcc sh tools/guest-preflight.sh "$PWD" ;;
esac
sh tools/board-survey.sh > "$tmp/report"
grep -Fq '=== end of survey' "$tmp/report"
if grep -Eq '^(Serial[[:space:]]*:|U: Uniq=|P: Phys=)' "$tmp/report"; then
    echo 'Unexpected identifier in the board report' >&2
    exit 1
fi
echo 'Preflight checks passed.'
