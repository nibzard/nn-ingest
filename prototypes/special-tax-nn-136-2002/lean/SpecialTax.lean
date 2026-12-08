-- NN 136/2002, act 2196 (consolidated text), with the corrections of NN 44/2003, act 573.
-- Units: prices in lipa, taxes in 1/100 lipa (the Act has no rounding rule), lengths in decimeters.
-- A result of `none` means that no provision of the Act gives a value for that input.

namespace NN1362002

/-! ## Helper for tables -/

/-- A whole amount in kuna, in 1/100 lipa. -/
def kuna (k : Int) : Int := 10_000 * k

/-- The part of `p` in the interval `(lo, hi]`. -/
def slice (p lo hi : Int) : Int :=
  if p ≤ lo then 0 else if p ≤ hi then p - lo else hi - lo

/-! ## Article 3 (1) item 2: a new vehicle -/

/-- A vehicle is new when it was never registered or used, or when at most 12 months passed from the first purchase to the import. -/
def IsNewVehicle (neverRegisteredOrUsed withinTwelveMonths : Bool) : Bool :=
  neverRegisteredOrUsed || withinTwelveMonths

/-- The 12-month rule applies also when the vehicle was registered or used in that time. -/
theorem isNewVehicle_withinTwelveMonths (b : Bool) {t : Bool} (h : t = true) :
    IsNewVehicle b t = true := by
  simp [IsNewVehicle, h]

/-! ## Article 5 (1) item 1: the base for a car or a motorcycle -/

/-- The base is the sale price without value added tax. For an imported vehicle, the base is the customs base increased by the duty. -/
def roadTaxBase (salePrice : Int) (customsBase : Option Int) (duty : Int) : Int :=
  match customsBase with
  | none => salePrice
  | some c => c + duty

/-! ## Article 6 (1) item 1: the table for cars and motorcycles -/

/-- The table of NN 107/01, Art. 1, as printed. "Preko" reads as "strictly over". -/
def carTaxTable (p : Int) : Option Int :=
  if 0 < p ∧ p ≤ 5_000_000 then some (10 * p)
  else if 5_000_000 < p ∧ p ≤ 10_000_000 then some (50_000_000 + 15 * (p - 5_000_000))
  else if 10_000_000 < p ∧ p ≤ 15_000_000 then some (125_000_000 + 20 * (p - 10_000_000))
  else if 15_000_000 < p ∧ p ≤ 20_000_000 then some (225_000_000 + 25 * (p - 15_000_000))
  else if 20_000_000 < p ∧ p ≤ 25_000_000 then some (350_000_000 + 30 * (p - 20_000_000))
  else if 25_000_000 < p ∧ p ≤ 30_000_000 then some (500_000_000 + 35 * (p - 25_000_000))
  else if 30_000_000 < p ∧ p ≤ 35_000_000 then some (675_000_000 + 40 * (p - 30_000_000))
  else if 35_000_000 < p then some (875_000_000 + 45 * (p - 35_000_000))
  else none

/-- The same table from the rates and the bounds alone. The fixed amounts of the table are not used here. -/
def carTaxFromRates (p : Int) : Int :=
  10 * slice p 0 5_000_000 + 15 * slice p 5_000_000 10_000_000
    + 20 * slice p 10_000_000 15_000_000 + 25 * slice p 15_000_000 20_000_000
    + 30 * slice p 20_000_000 25_000_000 + 35 * slice p 25_000_000 30_000_000
    + 40 * slice p 30_000_000 35_000_000 + 45 * slice p 35_000_000 p

/-- For every positive price, the table agrees with the schedule made from its rates. So each fixed amount is the tax at the lower bound of its row, and the tax has no jump at a bound. -/
theorem carTaxTable_eq_rates {p : Int} (h : 0 < p) :
    carTaxTable p = some (carTaxFromRates p) := by
  simp only [carTaxTable, carTaxFromRates, slice]
  repeat' (first | (split <;> try omega) | (simp only [Option.some.injEq] <;> omega) | omega)

/-- The first row starts with "preko 0". A price of 0,00 kuna is in no row. -/
theorem carTaxTable_zero : carTaxTable 0 = none := by decide

/-- The tax never decreases when the price increases. -/
theorem carTax_mono (p q : Int) (h : p ≤ q) : carTaxFromRates p ≤ carTaxFromRates q := by
  simp only [carTaxFromRates, slice]
  repeat' (first | (split <;> try omega) | omega)

/-- For a non-negative price, the average rate is at least 10 % and at most 45 %. -/
theorem carTax_bounds {p : Int} (h : 0 ≤ p) :
    10 * p ≤ carTaxFromRates p ∧ carTaxFromRates p ≤ 45 * p := by
  simp only [carTaxFromRates, slice]
  repeat' (first | (split <;> try omega) | omega)

/-- The tax at the seven inner bounds of the table, in kuna: 5.000,00; 12.500,00; 22.500,00; 35.000,00; 50.000,00; 67.500,00; 87.500,00. -/
theorem carTaxTable_at_bounds :
    carTaxTable 5_000_000 = some 50_000_000
      ∧ carTaxTable 10_000_000 = some 125_000_000
      ∧ carTaxTable 15_000_000 = some 225_000_000
      ∧ carTaxTable 20_000_000 = some 350_000_000
      ∧ carTaxTable 25_000_000 = some 500_000_000
      ∧ carTaxTable 30_000_000 = some 675_000_000
      ∧ carTaxTable 35_000_000 = some 875_000_000 := by decide

/-! ### The two earlier tables, by date -/

/-- NN 55/00, Art. 3: the first table by sale price. It applies from 1 June 2000. -/
def carTaxJune2000 (p : Int) : Int :=
  5 * slice p 6_000_000 10_000_000 + 10 * slice p 10_000_000 14_000_000
    + 15 * slice p 14_000_000 18_000_000 + 20 * slice p 18_000_000 22_000_000
    + 25 * slice p 22_000_000 26_000_000 + 30 * slice p 26_000_000 30_000_000
    + 35 * slice p 30_000_000 p

/-- NN 127/00, Art. 2: the second table by sale price. It applies from 1 January 2001. -/
def carTaxDecember2000 (p : Int) : Int :=
  5 * slice p 0 5_000_000 + 10 * slice p 5_000_000 10_000_000 + 15 * slice p 10_000_000 15_000_000
    + 20 * slice p 15_000_000 20_000_000 + 25 * slice p 20_000_000 25_000_000
    + 30 * slice p 25_000_000 30_000_000 + 35 * slice p 30_000_000 35_000_000
    + 40 * slice p 35_000_000 p

/-- The fixed amounts of the two earlier tables are the taxes at the lower bounds of their rows. -/
theorem earlier_tables_at_bounds :
    carTaxJune2000 10_000_000 = 20_000_000 ∧ carTaxJune2000 14_000_000 = 60_000_000
      ∧ carTaxJune2000 18_000_000 = 120_000_000 ∧ carTaxJune2000 22_000_000 = 200_000_000
      ∧ carTaxJune2000 26_000_000 = 300_000_000 ∧ carTaxJune2000 30_000_000 = 420_000_000
      ∧ carTaxDecember2000 5_000_000 = 25_000_000 ∧ carTaxDecember2000 10_000_000 = 75_000_000
      ∧ carTaxDecember2000 15_000_000 = 150_000_000 ∧ carTaxDecember2000 20_000_000 = 250_000_000
      ∧ carTaxDecember2000 25_000_000 = 375_000_000 ∧ carTaxDecember2000 30_000_000 = 525_000_000
      ∧ carTaxDecember2000 35_000_000 = 700_000_000 := by decide

/-- The tax for one price did not decrease when the table changed. -/
theorem carTax_did_not_decrease {p : Int} (h : 0 ≤ p) :
    carTaxJune2000 p ≤ carTaxDecember2000 p ∧ carTaxDecember2000 p ≤ carTaxFromRates p := by
  simp only [carTaxJune2000, carTaxDecember2000, carTaxFromRates, slice]
  repeat' (first | (split <;> try omega) | omega)

/-- The table of 2002 is the table of December 2000 plus 5 % of the full price. -/
theorem carTax2002_eq_December2000_plus_5_percent {p : Int} (h : 0 ≤ p) :
    carTaxFromRates p = carTaxDecember2000 p + 5 * p := by
  simp only [carTaxDecember2000, carTaxFromRates, slice]
  repeat' (first | (split <;> try omega) | omega)

/-- The table that applies on a day. Days are counted from 1 January 2000: day 152 is 1 June 2000, day 366 is 1 January 2001, and day 731 is 1 January 2002. -/
def carTaxOnDay (day p : Int) : Option Int :=
  if 731 ≤ day then some (carTaxFromRates p)
  else if 366 ≤ day then some (carTaxDecember2000 p)
  else if 152 ≤ day then some (carTaxJune2000 p)
  else none

/-- Before 1 June 2000 the base for a car was the engine power, so a price gives no tax. -/
theorem carTaxOnDay_before_june_2000 (day p : Int) (h : day < 152) : carTaxOnDay day p = none := by
  have h1 : ¬ 731 ≤ day := by omega
  have h2 : ¬ 366 ≤ day := by omega
  have h3 : ¬ 152 ≤ day := by omega
  simp [carTaxOnDay, h1, h2, h3]

/-- From 1 June 2000, every price has a tax. -/
theorem carTaxOnDay_total {day : Int} (h : 152 ≤ day) (p : Int) :
    ∃ a, carTaxOnDay day p = some a := by
  simp only [carTaxOnDay]
  repeat' split
  all_goals first | exact ⟨_, rfl⟩ | omega

/-- The tax for one price never decreases when the day moves to a later text. -/
theorem carTaxOnDay_mono {d1 d2 : Int} (h1 : 152 ≤ d1) (hd : d1 ≤ d2) {p : Int} (hp : 0 ≤ p) :
    (carTaxOnDay d1 p).getD 0 ≤ (carTaxOnDay d2 p).getD 0 := by
  have h := carTax_did_not_decrease (p := p) hp
  simp only [carTaxOnDay]
  repeat' split
  all_goals simp <;> omega

/-! ## Article 6 (2): the increase for vehicles that are not new -/

/-- The displacement limit of Article 6 (2): over 1600 cm³ for a car, over 250 cm³ for a motorcycle. -/
def largeEngine (isCar : Bool) (displacement : Int) : Bool :=
  if isCar then 1600 < displacement else 250 < displacement

/-- Reading A. The increase of 100 % replaces the increase of 50 %. It applies to a vehicle that is not new and has a large engine. -/
def increaseA (isNew large : Bool) : Int :=
  if isNew then 100 else if large then 200 else 150

/-- Reading B. The increase of 100 % is a separate rule. It applies to every vehicle with a large engine. -/
def increaseB (isNew large : Bool) : Int :=
  if large then 200 else if isNew then 100 else 150

/-- Reading C. The two increases add up. -/
def increaseC (isNew large : Bool) : Int :=
  100 + (if isNew then 0 else 50) + (if large then 100 else 0)

/-- Readings A and B disagree only for a new vehicle with a large engine. -/
theorem increaseA_ne_increaseB_iff (n l : Bool) :
    increaseA n l ≠ increaseB n l ↔ n = true ∧ l = true := by
  cases n <;> cases l <;> decide

/-- Readings A and C disagree for every vehicle with a large engine. -/
theorem increaseA_ne_increaseC_iff (n l : Bool) :
    increaseA n l ≠ increaseC n l ↔ l = true := by
  cases n <;> cases l <;> decide

/-- Readings B and C disagree only for a vehicle that is not new and has a large engine. -/
theorem increaseB_ne_increaseC_iff (n l : Bool) :
    increaseB n l ≠ increaseC n l ↔ n = false ∧ l = true := by
  cases n <;> cases l <;> decide

/-- The three readings agree for a vehicle only when its engine is not large. -/
theorem readings_agree_iff (n l : Bool) :
    increaseA n l = increaseB n l ∧ increaseA n l = increaseC n l ↔ l = false := by
  cases n <;> cases l <;> decide

/-! ## Article 6 (1) item 2 and Article 6 (3): vessels -/

/-- Art. 6 (1) item 2 and Art. 6 (3), with the amounts of the corrigendum NN 44/2003. A vessel up to 8 m with an engine of at most 35 kW, or used for commercial fishing, is not in the list, so its tax is 0. The Act does not state this value. -/
def vesselTax (lengthDm : Int) (cabin fishing : Bool) (powerKw : Int) : Option Int :=
  if 80 < lengthDm then
    if lengthDm ≤ 120 then some (if cabin then kuna 15000 else kuna 6000)
    else if lengthDm ≤ 150 then some (if cabin then kuna 60000 else kuna 18000)
    else some (if cabin then kuna 150000 else kuna 48000)
  else if lengthDm ≤ 80 then
    if 35 < powerKw ∧ ¬fishing then some (if cabin then kuna 15000 else kuna 6000)
    else some 0
  else none

/-- The same provisions as printed in NN 136/2002. The amounts over 12 m are the amounts of the original Act, NN 139/97. -/
def vesselTaxAsPrinted (lengthDm : Int) (cabin fishing : Bool) (powerKw : Int) : Option Int :=
  if 80 < lengthDm then
    if lengthDm ≤ 120 then some (if cabin then kuna 15000 else kuna 6000)
    else if lengthDm ≤ 150 then some (if cabin then kuna 45000 else kuna 12000)
    else some (if cabin then kuna 90000 else kuna 24000)
  else if lengthDm ≤ 80 then
    if 35 < powerKw ∧ ¬fishing then some (if cabin then kuna 15000 else kuna 6000)
    else some 0
  else none

/-- The corrigendum changes only the tax of a vessel over 12 m. -/
theorem vesselTaxAsPrinted_eq_vesselTax_iff {l : Int} (h : 0 ≤ l) (c f : Bool) (pw : Int) :
    vesselTaxAsPrinted l c f pw = vesselTax l c f pw ↔ l ≤ 120 := by
  simp only [vesselTaxAsPrinted, vesselTax, kuna]
  repeat' split
  all_goals simp <;> omega

/-- The rows cover every vessel. There is no gap between the table and Article 6 (3): 8 m is in Article 6 (3), and the table starts over 8 m. -/
theorem vesselTax_total {l : Int} (h : 0 ≤ l) (c f : Bool) (pw : Int) :
    ∃ a, vesselTax l c f pw = some a := by
  simp only [vesselTax]
  repeat' split
  all_goals first | exact ⟨_, rfl⟩ | omega

/-- The condition about commercial fishing is in Article 6 (3), which applies only to vessels up to 8 m. For a longer vessel, the fishing use does not change the tax. -/
theorem vesselTax_fishing_irrelevant_above_eight {l : Int} (h : 80 < l) (c : Bool) (pw : Int) :
    vesselTax l c true pw = vesselTax l c false pw := by
  simp [vesselTax]
  repeat' split
  all_goals first | rfl | omega

/-- For a vessel up to 8 m with an engine over 35 kW, the fishing use makes a difference. -/
theorem vesselTax_fishing_matters {l : Int} (h0 : 0 ≤ l) (hl : l ≤ 80) {pw : Int} (hp : 35 < pw) :
    vesselTax l false true pw = some 0 ∧ vesselTax l false false pw = some (kuna 6000) := by
  simp [vesselTax]
  repeat' split
  all_goals first | exact ⟨rfl, rfl⟩ | omega

/-- A vessel of exactly 8 m and a vessel just over 8 m without a cabin pay the same tax, but by different provisions. -/
theorem vesselTax_at_eight_m :
    vesselTax 80 false false 36 = some 60_000_000
      ∧ vesselTax 81 false false 0 = some 60_000_000 := by decide

/-! ## Article 6 (1) item 3: aircraft -/

/-- Art. 6 (1) item 3 with the corrigendum NN 44/2003: from 1 to 4 seats, from 5 to 12, from 13 to 50, over 50. -/
def aircraftTax (n : Int) : Option Int :=
  if 1 ≤ n ∧ n ≤ 4 then some (kuna 7000)
  else if 5 ≤ n ∧ n ≤ 12 then some (kuna 70000)
  else if 13 ≤ n ∧ n ≤ 50 then some (kuna 140000)
  else if 50 < n then some (kuna 300000)
  else none

/-- Art. 6 (1) item 3 as printed in NN 136/2002, which is also the table of the original Act, NN 139/97. "Preko" reads as "strictly over". -/
def aircraftTaxAsPrinted (n : Int) : Option Int :=
  if 1 < n ∧ n ≤ 4 then some (kuna 7000)
  else if 5 < n ∧ n ≤ 12 then some (kuna 35000)
  else if 13 < n ∧ n ≤ 50 then some (kuna 70000)
  else if 50 < n then some (kuna 150000)
  else none

/-- With the corrigendum, every aircraft with at least one seat has a tax. -/
theorem aircraftTax_total {n : Int} (h : 1 ≤ n) : ∃ a, aircraftTax n = some a := by
  simp only [aircraftTax, kuna]
  repeat' split
  all_goals first | exact ⟨_, rfl⟩ | omega

/-- An aircraft with no seat is in the definition of Article 3 (1) item 5 and in no row of the table. -/
theorem aircraftTax_zero : aircraftTax 0 = none := by decide

/-- As printed, the table gives no tax for exactly three seat counts: 1, 5 and 13. -/
theorem aircraftTaxAsPrinted_gaps {n : Int} (h : 1 ≤ n) :
    aircraftTaxAsPrinted n = none ↔ n = 1 ∨ n = 5 ∨ n = 13 := by
  simp only [aircraftTaxAsPrinted, kuna]
  repeat' split
  all_goals simp <;> omega

/-- The corrigendum changes the tax of a 1-seat aircraft and of every aircraft with 5 or more seats. -/
theorem aircraftTaxAsPrinted_eq_aircraftTax_iff (n : Int) :
    aircraftTaxAsPrinted n = aircraftTax n ↔ n ≤ 0 ∨ (2 ≤ n ∧ n ≤ 4) := by
  simp only [aircraftTaxAsPrinted, aircraftTax, kuna]
  repeat' split
  all_goals simp <;> omega

/-! ## Article 1 (2) and (3), Article 5, Article 6 (4), Article 7: used vehicles -/

/-- The tax on the trade of a used vehicle is 5 % of the market value, or 0 when the trade is taxed with value added tax, when the acquirer is a first-order heir or donee, or when the acquirer is a mission with reciprocity. -/
def usedVehicleTax (base : Int) (subjectToVat firstOrderSuccessor missionExempt : Bool) : Int :=
  if subjectToVat || firstOrderSuccessor || missionExempt then 0 else 5 * base

theorem usedVehicleTax_zero_iff (b : Int) (v h m : Bool) :
    usedVehicleTax b v h m = 0 ↔ v = true ∨ h = true ∨ m = true ∨ b = 0 := by
  cases v <;> cases h <;> cases m <;> simp [usedVehicleTax] <;> omega

/-- The Act gives no rule to round the tax to a lipa. The rounding is needed for exactly the bases that are not a multiple of 0,20 kuna. -/
theorem usedVehicleTax_needs_rounding (base : Int) :
    5 * base % 100 ≠ 0 ↔ base % 20 ≠ 0 := by omega

-- 5 % of 20.001,10 kuna is 1.000,055 kuna.
#guard usedVehicleTax 2_000_110 false false false = 10_000_550

/-! ## Article 8 and Article 9: dates -/

/-- Art. 8 (2): the liability starts at the purchase. Art. 8 (3): report in 15 days. Art. 9 (3): pay in 15 days from the start of the liability. The Act does not say how to count days. -/
def liabilityDay (purchaseDay : Int) : Int := purchaseDay

def reportDeadline (purchaseDay : Int) : Int := purchaseDay + 15

def paymentDeadline (liability : Int) : Int := liability + 15

/-- Article 9 (2): a producer pays in 30 days from the delivery. -/
def producerPaymentDeadline (deliveryDay : Int) : Int := deliveryDay + 30

/-- For a used vehicle, the report and the payment have the same last day. -/
theorem report_and_payment_same_day (d : Int) :
    reportDeadline d = paymentDeadline (liabilityDay d) := by
  simp [reportDeadline, paymentDeadline, liabilityDay]

/-- The last day for a producer is always after the last day for a trade of a used vehicle that starts on the same day. -/
theorem producer_pays_later (d : Int) :
    paymentDeadline (liabilityDay d) < producerPaymentDeadline d := by
  simp [paymentDeadline, liabilityDay, producerPaymentDeadline]

/-! ## Article 13 (2): the fine -/

/-- The fine starts at 500,00 kuna. -/
def fineFrom : Int := 5_000_000

/-- The fine ends at 20 % of the base. -/
def fineTo (base : Int) : Int := 20 * base

/-- The upper limit is below the lower limit for every base under 2.500,00 kuna. For these bases, the Act gives no amount that satisfies both limits. -/
theorem fine_inverted_iff (base : Int) : fineTo base < fineFrom ↔ base < 250_000 := by
  simp [fineTo, fineFrom]
  omega

#guard fineTo 250_000 = fineFrom
#guard fineTo 100_000 = 2_000_000

end NN1362002
