#!/usr/bin/env bash
# Usage: bash prototypes/special-tax-nn-136-2002/whole-act/run-l4.sh > prototypes/special-tax-nn-136-2002/logs/l4-whole-act.log
# L4_BIN is the path of the L4 program. The default is "l4" on the PATH.
# The "L4" section in learnings.md tells how to get the program that the test used.
# `check_log.py --l4 ../logs/l4-whole-act.log` compares the log with the expected values.

cd "$(dirname "$0")" || exit 1

L4="${L4_BIN:-l4}"
HERE="$PWD"
OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT

json() {
  # name of the output file, then the command of L4
  local name="$1"
  shift
  "$L4" "$@" --json > "$OUT/$name.json" 2> "$OUT/$name.err"
  local code=$?
  cat "$OUT/$name.json" "$OUT/$name.err"
  return $code
}

version() {
  echo "=== l4 version ==="
  "$L4" --version 2>&1
  echo "exit $?"
  echo
}

check() {
  echo "=== l4 check $1 ==="
  json "check" check "$HERE/$1" | python3 -I l4_report.py check
  echo "exit ${PIPESTATUS[0]}"
  echo
}

run() {
  echo "=== l4 run $1 ($2) ==="
  json "run" run "$HERE/$1" | python3 -I l4_report.py run "$HERE/$1"
  echo "exit ${PIPESTATUS[0]}"
  echo
}

version
for file in GeneralTaxActStub.l4 CustomsActStub.l4 cijeli_zakon.l4 uredba_ministra.l4 sam_zakon.l4 l4-facts.l4; do
  check "$file"
done
run cijeli_zakon.l4 "the test cases of the Act"
run uredba_ministra.l4 "the Act with a regulation"
run sam_zakon.l4 "the Act alone: the prescribed way of payment"
run l4-facts.l4 "the facts of L4 that the model depends on"
