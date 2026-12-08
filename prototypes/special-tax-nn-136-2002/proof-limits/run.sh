#!/usr/bin/env bash
# Usage: from prototypes/special-tax-nn-136-2002/catala run: bash ../proof-limits/run.sh > ../logs/catala-proof-limits.log

F=../proof-limits/limits.catala_en
KEYS='might return an empty error|overlap|No errors found|translation to Z3 failed|not supported|unsupported|int_of_string|Multiple conflicting|same conditions|^--> '
SCOPES="T01ConflictBool T02AssertionInput T03GapWithOptionalInput T04GapMonthDuration T05GapDayDuration
  T06GapWithStruct T07GapWithEnum T09GapViaCall T10AssertionOnCall T11RuleOneConsequence T12GapDayDuration
  T13RuleComplete T14CallTotalCallee T16OptionalField T17ConflictWithOptionalInput T18ConflictWithOptionalField"

run() {
  echo "--- interpret -W -s $1 $2"
  timeout 60 catala interpret -W -s "$1" --input "$2" "$F" 2>&1 \
    | sed 's/\x1b\[[0-9;]*m//g; /┌─\[WARNING\]─/,/└─/d; /^ *[│└┌]\? *$/d'
  echo "exit ${PIPESTATUS[0]}"
}

echo "=== typecheck limits.catala_en ==="
catala typecheck "$F" > /dev/null 2>&1; echo "exit $?"
for S in $SCOPES; do
  echo "=== proof -s $S ==="
  timeout 300 catala proof -s "$S" "$F" 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | grep -E "$KEYS" | sed 's/^ *│ *//'
  echo "exit ${PIPESTATUS[0]}"
done
echo "=== always_conflict.catala_en: typecheck ==="
catala typecheck ../proof-limits/always_conflict.catala_en 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | grep -E "$KEYS" | sed 's/^ *│ *//'
echo "=== run-time behaviour with a false or late input ==="
run T11RuleOneConsequence '{"flag": false}'
run T05GapDayDuration '{"purchase": "2002-12-02", "report": "2002-12-20"}'
run T12GapDayDuration '{"purchase": "2002-12-02", "report": "2002-12-20"}'
run T02AssertionInput '{"x": "1.00"}'
run T09GapViaCall '{"seats": 0}'
