#!/usr/bin/env bash
# Usage: bash prototypes/special-tax-nn-136-2002/whole-act/run.sh > prototypes/special-tax-nn-136-2002/logs/catala-whole-act.log
# The environment of the Catala installation must be active. See the "Catala" section in learnings.md.

cd "$(dirname "$0")" || exit 1

ACT=cijeli_zakon.catala_en
REG=uredba_ministra.catala_en
LIM=plugin-limits/internal_variable.catala_en
KEYS='might return an empty error|overlap|No errors found|translation to Z3 failed|not supported|unsupported'
TYPEKEYS='Typechecking|declared but never defined|never[ ]*used|Unused variable|Multiple conflicting'
NOCOLOR='s/\x1b\[[0-9;]*m//g'
NOWARN='/^ *[│┌]\? *$/d; s/^ *│ *//'
NOWARNBlocks='
  /┌─\[WARNING\]─/ { w = 1; t = 0; next }
  w && t && /^   └─/ { next }
  w && /^ *└─/ { t = 1; next }
  w && t { w = 0; t = 0 }
  w { next }
  { print }'

typecheck() {
  echo "=== typecheck $1 ==="
  timeout 300 catala typecheck "$1" 2>&1 | sed -r "$NOCOLOR" | grep -E "$TYPEKEYS" | sed -r 's/^ *│ *//'
  echo "exit ${PIPESTATUS[0]}"
}

tests() {
  echo "=== interpret $1 ($2) ==="
  timeout 300 catala interpret -W "$1" 2>&1 | sed -r "$NOCOLOR" | awk "$NOWARNBlocks" | sed -r "$NOWARN"
  echo "exit ${PIPESTATUS[0]}"
}

one() {
  echo "=== interpret -W -s $1 $2 ($3) ==="
  timeout 300 catala interpret -W -s "$1" "$2" 2>&1 | sed -r "$NOCOLOR" | awk "$NOWARNBlocks" | sed -r "$NOWARN"
  echo "exit ${PIPESTATUS[0]}"
}

proof() {
  echo "=== proof -s $1 $2 ==="
  timeout 300 catala proof -s "$1" "$2" 2>&1 | sed -r "$NOCOLOR" | grep -E "$KEYS" | sed -r 's/^ *│ *//'
  echo "exit ${PIPESTATUS[0]}"
}

typecheck "$ACT"
typecheck "$REG"

tests "$ACT" "the test scopes of the Act alone"
tests "$REG" "the test scopes of the Act and the regulation"

one TestPowerWithoutEstimate "$ACT" "the power applies and the authority gave no estimate"
one TestDelegatedDetail "$ACT" "the Act alone has no value for the prescribed way"
one TestDelegatedDetail "$REG" "the regulation gives the value"

for S in SourcesOfTheText MakerOfTheText TaxedOnImportOrProduction TaxedOnUsedTrade RevenueOfTheTaxes \
  IsCar IsMotorcycle IsVessel IsAircraft Taxpayers BaseByEstimate RefundRight MustReport \
  ProductionLiabilityDate Collects MayCollect ProductionDeadlines MayRegister Supervises ApplicableLaw \
  AnswerDeadline MayAdoptRegulation ProducerOffence ProducerFine UsedTradeOffence UsedTradeFineInRange \
  PrescribedWayOfPayment InForce; do
  proof "$S" "$ACT"
done
proof PrescribedWayOfPayment "$REG"

typecheck "$LIM"
for S in LA LB LC LD LE LF LG LH LI LJ LK LL LM LN; do
  proof "$S" "$LIM"
done
