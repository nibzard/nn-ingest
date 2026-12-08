import SpecialTax

open NN1362002

/-- Shows an amount in 1/100 lipa as kuna, lipa, and hundredths of a lipa. -/
def showKuna (v : Int) : String :=
  s!"{v / 10_000} kn {v / 100 % 100} lipa {v % 100}/100"

def showResult (o : Option Int) : String :=
  match o with
  | none => "no provision gives a value"
  | some v => showKuna v

def carTax (price : Int) : Option Int :=
  carTaxTable (roadTaxBase price none 0)

def roadTax (isNew isCar : Bool) (displacement : Int) (price : Int) : Option Int :=
  (carTax price).map (fun t => increaseA isNew (largeEngine isCar displacement) * t / 100)

def usedTax (base : Int) (vat heir mission : Bool) : Int :=
  usedVehicleTax base vat heir mission

def main : IO Unit := do
  IO.println "-- Article 6 (1) item 1: table"
  for p in [4_000_000, 6_000_000, 10_000_000, 12_500_000, 25_000_000, 35_000_000, 50_000_000] do
    IO.println s!"price {p / 100} kn: {showResult (carTax p)}"
  IO.println s!"price 0 kn: {showResult (carTax 0)}"
  IO.println "-- Article 6 (2): increase, reading A"
  IO.println s!"new car, 1596 cm3, 60000 kn: {showResult (roadTax true true 1596 6_000_000)}"
  IO.println s!"used car, 1400 cm3, 60000 kn: {showResult (roadTax false true 1400 6_000_000)}"
  IO.println s!"used car, 2000 cm3, 60000 kn: {showResult (roadTax false true 2000 6_000_000)}"
  IO.println s!"used motorcycle, 251 cm3, 60000 kn: {showResult (roadTax false false 251 6_000_000)}"
  IO.println s!"readings for a used car with a large engine: A {increaseA false true} %, B {increaseB false true} %, C {increaseC false true} %"
  IO.println s!"readings for a new car with a large engine: A {increaseA true true} %, B {increaseB true true} %, C {increaseC true true} %"
  IO.println "-- Three texts of the table, price 100000 kn (days counted from 2000-01-01)"
  IO.println s!"2000-01-15 (day 14): {showResult (carTaxOnDay 14 10_000_000)}"
  IO.println s!"2000-08-01 (day 213): {showResult (carTaxOnDay 213 10_000_000)}"
  IO.println s!"2001-06-01 (day 517): {showResult (carTaxOnDay 517 10_000_000)}"
  IO.println s!"2002-06-01 (day 882): {showResult (carTaxOnDay 882 10_000_000)}"
  IO.println "-- Vessels, with the corrections of NN 44/2003"
  for (l, c, pw, f) in [(90, false, 0, false), (90, true, 0, false), (130, false, 0, false), (200, true, 0, false),
                        (70, false, 40, false), (70, true, 40, false), (70, true, 30, false), (70, true, 40, true),
                        (80, true, 40, false), (120, false, 0, false)] do
    IO.println s!"length {l} dm, cabin {c}, {pw} kW, fishing {f}: {showResult (vesselTax l c f pw)}"
  IO.println s!"as printed in NN 136/2002: 13 m no cabin {showResult (vesselTaxAsPrinted 130 false false 0)}, 20 m with cabin {showResult (vesselTaxAsPrinted 200 true false 0)}"
  IO.println "-- Aircraft, with the corrections of NN 44/2003"
  for n in [1, 2, 4, 5, 6, 12, 13, 50, 51, 60] do
    IO.println s!"{n} seats: {showResult (aircraftTax n)}"
  IO.println "-- Aircraft, as printed in NN 136/2002"
  for n in [1, 2, 4, 5, 6, 13, 50, 60] do
    IO.println s!"{n} seats: {showResult (aircraftTaxAsPrinted n)}"
  IO.println "-- Used vehicles"
  IO.println s!"market value 20000 kn: {showKuna (usedTax 2_000_000 false false false)}"
  IO.println s!"taxed with VAT: {showKuna (usedTax 2_000_000 true false false)}"
  IO.println s!"first-order heir: {showKuna (usedTax 2_000_000 false true false)}"
  IO.println s!"mission with reciprocity: {showKuna (usedTax 2_000_000 false false true)}"
  IO.println s!"estimate 25000 kn: {showKuna (usedTax 2_500_000 false false false)}"
  IO.println s!"market value 20001,10 kn: {showKuna (usedTax 2_000_110 false false false)}"
  IO.println "-- Dates"
  IO.println s!"purchase on day 10: liability day {liabilityDay 10}, report by day {reportDeadline 10}, pay by day {paymentDeadline (liabilityDay 10)}"
  IO.println s!"delivery on day 10: a producer pays by day {producerPaymentDeadline 10}"
  IO.println "-- Article 13 (2)"
  for b in [2_000_000, 100_000, 250_000] do
    IO.println s!"base {b / 100} kn: fine from {showKuna fineFrom} to {showKuna (fineTo b)}"
