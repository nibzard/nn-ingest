#!/usr/bin/env bash
# Usage: bash prototypes/special-tax-nn-136-2002/whole-act/run-sweep.sh > prototypes/special-tax-nn-136-2002/logs/sweep.log
# The environment of the Catala installation must be active (see the "Catala" section in learnings.md).
# L4_BIN is the path of the L4 program. The default is "l4" on the PATH.
# The grid of inputs covers each row and each limit of the tables of the Act, and the combinations
# of the facts that the functions read. The test cases do not cover all of them.

cd "$(dirname "$0")" || exit 1

L4="${L4_BIN:-l4}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

python3 -I sweep_gen.py "$WORK"
cp cijeli_zakon.l4 GeneralTaxActStub.l4 CustomsActStub.l4 "$WORK/"

echo "=== l4 run sweep.l4 ==="
"$L4" run --json "$WORK/sweep.l4" > "$WORK/sweep.json" 2> "$WORK/sweep.err"
echo "exit $?"
cat "$WORK/sweep.err"
python3 -I l4_report.py run "$WORK/sweep.l4" < "$WORK/sweep.json" > "$WORK/sweep.l4.log"
tail -n 2 "$WORK/sweep.l4.log"
echo

echo "=== catala interpret -W sweep.catala_en ==="
timeout 600 catala interpret -W "$WORK/sweep.catala_en" > "$WORK/sweep.catala.out" 2>&1
echo "exit $?"
sed -r 's/\x1b\[[0-9;]*m//g' "$WORK/sweep.catala.out" | grep -A 12 "ERROR" | head -n 40
echo

echo "=== compare ==="
python3 -I sweep_compare.py "$WORK/points.json" "$WORK/sweep.catala.out" "$WORK/sweep.l4.log"
echo "exit $?"
