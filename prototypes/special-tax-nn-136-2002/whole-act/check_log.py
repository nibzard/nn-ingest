"""Compare the evidence log of the whole-act test with the expected results.

Usage: python3 -I check_log.py ../logs/catala-whole-act.log
       python3 -I check_log.py --l4 ../logs/l4-whole-act.log

The expected values come from the Act (NN 136/2002, act 2196) and from the corrigendum
NN 44/2003 for the vessel and aircraft tables. The test scopes of the Catala files and the
directives of the L4 files only print their values, and this script compares them. The
script does not read the Catala models or the L4 models, so a wrong constant in a model
does not pass. The L4 mode uses the same expected values for the same test cases.
"""
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
import re
import sys

# Art. 3 (1) item 2: new for 12 months from the first purchase to the import.
MAIN = {
    "TestNewVehicle": {
        "never_driven": "true",
        "used": "false",
        "used_within_12_months": "true",
        "used_after_12_months": "false",
    },
    # Art. 6 (1) item 1, the table of 1 January 2002.
    "TestCarTax": {
        "base_40_000": "$4,000.00",
        "base_60_000": "$6,500.00",
        "base_100_000": "$12,500.00",
        "base_125_000": "$17,500.00",
        "base_250_000": "$50,000.00",
        "base_350_000": "$87,500.00",
        "base_500_000": "$155,000.00",
    },
    # Art. 6 (1) item 1: the table of NN 55/00, of NN 127/00, and the table of 2002.
    "TestVersions": {
        "august_2000": "$2,000.00",
        "june_2001": "$7,500.00",
        "june_2002": "$12,500.00",
    },
    # Art. 6 (2), reading A. A car is large over 1600 cm3, a motorcycle over 250 cm3.
    "TestIncrease": {
        "new_small_car": "$6,500.00",
        "used_small_car": "$9,750.00",
        "used_large_car": "$13,000.00",
        "used_large_motorcycle": "$13,000.00",
        # Art. 6 (2) with Art. 7 (1): the exemption of a mission is an exception to the increase.
        "used_large_car_of_a_mission": "$0.00",
    },
    # Art. 6 (1) item 2 and Art. 6 (3), with the tables of the corrigendum.
    "TestVesselTax": {
        "nine_m_no_cabin": "$6,000.00",
        "nine_m_cabin": "$15,000.00",
        "thirteen_m_no_cabin": "$18,000.00",
        "thirteen_m_cabin": "$60,000.00",
        "twenty_m_cabin": "$150,000.00",
        "seven_m_no_cabin_40_kw": "$6,000.00",
        "seven_m_cabin_40_kw": "$15,000.00",
        "seven_m_cabin_30_kw": "$0.00",
        "seven_m_cabin_40_kw_fishing": "$0.00",
        "eight_m_cabin_40_kw": "$15,000.00",
        "twelve_m_no_cabin": "$6,000.00",
    },
    # Art. 6 (1) item 3, with the table of the corrigendum.
    "TestAircraftTax": {
        "one_seat": "$7,000.00",
        "four_seats": "$7,000.00",
        "five_seats": "$70,000.00",
        "twelve_seats": "$70,000.00",
        "thirteen_seats": "$140,000.00",
        "fifty_seats": "$140,000.00",
        "fifty_one_seats": "$300,000.00",
    },
    # Art. 6 (4) and Art. 5 (2) and (3). The Act gives no rule to round to a lipa.
    "TestUsedVehicleTax": {
        "ordinary": "$1,000.00",
        "taxed_by_vat": "$0.00",
        "first_order_successor": "$0.00",
        "mission": "$0.00",
        "estimated_value": "$1,250.00",
        "odd_value": "$1,000.06",
    },
    # Art. 8 (2) and (3), Art. 9 (3).
    "TestDeadlines": {
        "on_time": "UsedTradeDeadlines -- liability_date: |2002-12-02| -- report_deadline: |2002-12-17|"
                   " -- payment_deadline: |2002-12-17| -- report_on_time: true -- payment_on_time: true",
        "late": "UsedTradeDeadlines -- liability_date: |2002-12-02| -- report_deadline: |2002-12-17|"
                " -- payment_deadline: |2002-12-17| -- report_on_time: false -- payment_on_time: false",
    },
    # Art. 13 (2): from 500,00 kuna to 20% of the base.
    "TestFine": {
        "base_20_000": "UsedTradeFine -- fine_from: $500.00 -- fine_to: $4,000.00",
        "base_1_000": "UsedTradeFine -- fine_from: $500.00 -- fine_to: $200.00",
        "base_2_500": "UsedTradeFine -- fine_from: $500.00 -- fine_to: $500.00",
    },
}

# The preamble and Art. 2.
WHOLE = {
    "TestData": {
        "sources": "SourcesOfTheText -- source_texts: [NN_139_1997; NN_105_1999; NN_55_2000;"
                   " NN_127_2000; NN_107_2001]",
        "maker": "MakerOfTheText -- basis: Article59OfTheRulesOfProcedure -- maker: LegislativeCommittee"
                 " -- adopted_on: |2002-11-14|",
        "revenue": "RevenueOfTheTaxes -- budget: StateBudget",
    },
    # Art. 1 (1) to (3).
    "TestScopeOfTheAct": {
        "imported_without_sale": "TaxedOnImportOrProduction -- taxed: true",
        "produced_not_sold": "TaxedOnImportOrProduction -- taxed: false",
        "produced_and_sold": "TaxedOnImportOrProduction -- taxed: true",
        "not_a_defined_kind": "TaxedOnImportOrProduction -- taxed: false",
        "used_trade": "TaxedOnUsedTrade -- taxed: true",
        "used_trade_with_vat": "TaxedOnUsedTrade -- taxed: false",
    },
    # Art. 3 (1), items 1, 3, 4, and 5.
    "TestDefinitions": {
        "car_nine_seats": "IsCar -- is_car: true",
        "car_ten_seats": "IsCar -- is_car: false",
        "van_for_goods": "IsCar -- is_car: false",
        "two_wheels": "IsMotorcycle -- is_motorcycle: true",
        "three_wheels_light": "IsMotorcycle -- is_motorcycle: true",
        "three_wheels_heavy": "IsMotorcycle -- is_motorcycle: false",
        "four_wheels": "IsMotorcycle -- is_motorcycle: false",
        "sailing_boat": "IsVessel -- is_vessel: true",
        "fishing_boat": "IsVessel -- is_vessel: false",
        "private_plane": "IsAircraft -- is_aircraft: true",
        "airliner": "IsAircraft -- is_aircraft: false",
    },
    # Art. 4 (1) and (2).
    "TestTaxpayers": {
        "on_import": "Taxpayers -- first: Importer -- second: Producer",
        "on_used_trade": "Taxpayers -- first: Buyer -- second: Acquirer",
    },
    # Art. 8 (3) and Art. 9 (4).
    "TestDutyActor": {
        "buyer": "MustReport -- must: true",
        "customs_office": "MustReport -- must: false",
        "without_proof": "MayRegister -- may: false",
        "with_proof": "MayRegister -- may: true",
    },
    # Art. 5 (3).
    "TestEstimatePower": {
        "by_tax_administration": "BaseByEstimate -- base: $10,000.00",
        "by_customs_office": "BaseByEstimate -- base: $20,000.00",
        "realistic_value": "BaseByEstimate -- base: $20,000.00",
        "main_model_any_actor": "UsedVehicleTax -- base: $10,000.00 -- tax: $500.00",
    },
    # Art. 7 (3).
    "TestRefund": {
        "producer_with_proofs": "RefundRight -- has_right: true -- refund: $7,000.00",
        "producer_without_proof": "RefundRight -- has_right: false -- refund: $0.00",
        "buyer": "RefundRight -- has_right: false -- refund: $0.00",
    },
    # Art. 9 (1) and (3), Art. 10 (1) and (2).
    "TestCompetence": {
        "collects_import": "Collects -- collector: CustomsOffice",
        "collects_domestic": "Collects -- collector: TaxOfficeBranch",
        "supervises_import": "Supervises -- supervisor: CustomsAdministration",
        "supervises_domestic": "Supervises -- supervisor: TaxAdministration",
        "customs_office_may_collect_import": "MayCollect -- may: true",
        "customs_office_may_collect_domestic": "MayCollect -- may: false",
        "tax_office_branch_may_collect_domestic": "MayCollect -- may: true",
    },
    # Art. 8 (1), Art. 9 (2).
    "TestProduction": {
        "paid_on_time": "ProductionDeadlines -- payment_deadline: |2003-01-01| -- payment_on_time: true",
        "paid_late": "ProductionDeadlines -- payment_deadline: |2003-01-01| -- payment_on_time: false",
        "liability_on_import": "ProductionLiabilityDate -- liability_date: |2002-12-05|",
        "liability_of_producer": "ProductionLiabilityDate -- liability_date: |2002-12-07|",
    },
    # Art. 12.
    "TestDelegation": {
        "minister_on_application": "MayAdoptRegulation -- may: true",
        "minister_on_other_subject": "MayAdoptRegulation -- may: false",
        "tax_administration_on_application": "MayAdoptRegulation -- may: false",
    },
    # Art. 11. The values come from the two stubs: 30 days and 60 days.
    "TestReference": {
        "domestic_trade": "AnswerDeadline -- deadline: |2003-01-01|",
        "imported_and_cleared": "AnswerDeadline -- deadline: |2003-01-31|",
    },
    # Art. 13 (1) and Art. 13 (2).
    "TestProducerOffence": {
        "pays_late": "ProducerOffence -- offence: true",
        "pays_properly": "ProducerOffence -- offence: false",
        "not_a_producer": "ProducerOffence -- offence: false",
    },
    # Art. 13 (1): from 500,00 to 50.000,00 kuna.
    "TestProducerFine": {
        "no_offence": "ProducerFine -- fine_from: $500.00 -- fine_to: $50,000.00 -- fine_in_range: true",
        "fine_in_range": "ProducerFine -- fine_from: $500.00 -- fine_to: $50,000.00 -- fine_in_range: true",
        "fine_too_low": "ProducerFine -- fine_from: $500.00 -- fine_to: $50,000.00 -- fine_in_range: false",
    },
    "TestBuyerOffence": {
        "did_not_report": "UsedTradeOffence -- offence: true",
        "pays_on_time": "UsedTradeOffence -- offence: false",
        "fine_in_range": "UsedTradeFineInRange -- fine_from: $500.00 -- fine_to: $4,000.00 -- fine_in_range: true",
        "fine_too_high": "UsedTradeFineInRange -- fine_from: $500.00 -- fine_to: $4,000.00 -- fine_in_range: false",
        "empty_range": "UsedTradeFineInRange -- fine_from: $500.00 -- fine_to: $200.00 -- fine_in_range: false",
    },
    # Art. 14.
    "TestRepeal": {
        "before": "InForce -- old_act_in_force: true",
        "on_the_day": "InForce -- old_act_in_force: false",
        "after": "InForce -- old_act_in_force: false",
    },
}

# The values come from the hypothetical regulation, not from the Act.
REGULATION = {
    "TestRegulation": {
        "bank_transfer": "PrescribedWayOfPayment -- is_prescribed: true",
        "postal_order": "PrescribedWayOfPayment -- is_prescribed: false",
    },
}
REGULATED = REGULATION["TestRegulation"]["postal_order"]

TESTS = {
    "cijeli_zakon.catala_en (the test scopes of the Act alone)": {**MAIN, **WHOLE},
    "uredba_ministra.catala_en (the test scopes of the Act and the regulation)": {**MAIN, **WHOLE, **REGULATION},
}

# A run of one scope: scope, file, a text that the log must hold (None for none), the exit code.
RUNS = [
    ("TestPowerWithoutEstimate", "cijeli_zakon.catala_en", "Assertion failed", "123"),
    ("TestDelegatedDetail", "cijeli_zakon.catala_en", "no applicable rule to define this variable", "123"),
    ("TestDelegatedDetail", "uredba_ministra.catala_en", None, "0"),
]

ACT = "cijeli_zakon.catala_en"
REG = "uredba_ministra.catala_en"
LIMITS = "plugin-limits/internal_variable.catala_en"
CLEAN = "No errors found during the proof mode run."
UNKNOWN = object()
EMPTY = "This variable might return an empty error"

# A proof: file, scope -> a text that the log must hold. None means that the proof finds no error.
PROOFS = {(ACT, scope): None for scope in [
    "SourcesOfTheText", "MakerOfTheText", "TaxedOnImportOrProduction", "TaxedOnUsedTrade",
    "RevenueOfTheTaxes", "IsCar", "IsMotorcycle", "IsVessel", "IsAircraft", "Taxpayers", "MustReport",
    "ProductionLiabilityDate", "Collects", "MayCollect", "ProductionDeadlines", "MayRegister", "Supervises",
    "ApplicableLaw", "AnswerDeadline", "ProducerFine", "UsedTradeFineInRange", "InForce",
]}
# A rule, an exception, or an assertion that reads an internal variable.
for scope in ["BaseByEstimate", "RefundRight", "MayAdoptRegulation", "ProducerOffence", "UsedTradeOffence"]:
    PROOFS[ACT, scope] = "ErrorOnEmpty unsupported"
PROOFS[ACT, "PrescribedWayOfPayment"] = EMPTY
PROOFS[REG, "PrescribedWayOfPayment"] = None
for name in "LA LB LC LD LF LG LK LL LM LN".split():
    PROOFS[LIMITS, name] = None
for name in "LE LH LJ".split():
    PROOFS[LIMITS, name] = "ErrorOnEmpty unsupported"
PROOFS[LIMITS, "LI"] = "TDefault type not supported"

# A typecheck: file -> the texts that the log must hold, and the texts that it must not hold.
TYPECHECKS = [
    (ACT, ["Typechecking successful!", "declared but never defined"], []),
    (REG, ["Typechecking successful!"], ["declared but never defined"]),
    (LIMITS, ["Typechecking successful!"], []),
]

# ---- The L4 log ----

# The results of L4 are those of this version. See the "L4" section in learnings.md.
L4_VERSION = "1.6.113"
ACT_L4 = "cijeli_zakon.l4"
REG_L4 = "uredba_ministra.l4"
ALONE_L4 = "sam_zakon.l4"
FACTS_L4 = "l4-facts.l4"
L4_FILES = ["GeneralTaxActStub.l4", "CustomsActStub.l4", ACT_L4, REG_L4, ALONE_L4, FACTS_L4]

# The values that L4 writes as text. Catala has no type for text, so it uses values of enumerations.
L4_TEXT = {
    "TestData.sources": 'LIST "NN 139/1997", "NN 105/1999", "NN 55/2000", "NN 127/2000", "NN 107/2001"',
    "TestData.maker.basis": '"Article 59 of the Rules of Procedure"',
    "TestData.maker.maker": '"Legislative Committee"',
    "TestData.maker.adopted_on": "DATE OF 14, 11, 2002",
    "TestData.revenue": '"the state budget"',
}

# The result of a trace of a rule is "fulfilled", "breached by <party> because <reason>", or
# "open: <party> <MUST, MUST NOT, or MAY> <action>" when the rule stays and there was no breach.
OPEN_FINE = "open: Producer MUST pay fine"
OPEN_POWER = "open: MinisterOfFinance MAY adopt regulation"
LATE_REPORT = "breached by Buyer because the liability is reported late"

# Results that only the L4 files have: cases that the Catala model has no scope for, the refusals,
# and the traces of the rules. L4 has rules with a party, a deadline, and a consequence. Catala has
# no rules, so these results have no counterpart in the Catala log. The values come from the Act.
L4_ONLY = {
    ACT_L4: {
        # Art. 3 (1): an object is of a defined kind when one of the four definitions holds.
        "TestKinds.none": "FALSE",
        "TestKinds.only_a_vessel": "TRUE",
        # Art. 5 (1) item 1: the sale price, or the customs base increased by the duty.
        "TestRoadTaxBase.domestic": "60000",
        "TestRoadTaxBase.imported": "45000",
        # Art. 5 (3). In L4 the function refuses, and the run goes on.
        "TestPowerWithoutEstimate.no_estimate":
            "The model refuses to answer: the power applies and the Tax Administration gave no estimate",
        "TestPowerWithoutEstimate.no_estimate.reason": "assertion satisfied",
        # Art. 7 (1).
        "TestMissionExemption.both": "TRUE",
        "TestMissionExemption.no_reciprocity": "FALSE",
        # Art. 11 (1) and (2).
        "TestApplicableLaw.domestic_trade": "GeneralTaxAct",
        "TestApplicableLaw.imported_and_cleared": "CustomsAct",
        # Art. 6 (1) item 1: the text of June 2000 is the first one, and each row of a table starts
        # "over" a limit. In L4 the function refuses.
        "TestVersions.no_text_before_june_2000": "assertion satisfied",
        "TestVersions.no_row_for_a_base_of_zero_in_june_2000": "assertion satisfied",
        "TestVersions.no_row_for_a_base_of_zero_in_december_2000": "assertion satisfied",
        "TestCarTax.no_row_for_a_base_of_zero": "assertion satisfied",
        # Art. 6 (1) item 3: the table starts "over" 0 seats.
        "TestAircraftTax.no_row_for_zero_seats": "assertion satisfied",
        # Art. 7 (3): a permission with a party. The proof of export is the condition.
        "TestRefundRule.producer_with_proofs": "fulfilled",
        "TestRefundRule.producer_without_proof": "open: Producer MAY claim refund",
        # Art. 8 (3): the report in 15 days. 17 December 2002 is the last day.
        "TestReportRule.on_time": "fulfilled",
        "TestReportRule.late": LATE_REPORT,
        "TestReportRule.no_report": LATE_REPORT,
        "TestReportRule.other_party": LATE_REPORT,
        # Art. 9 (1) and (3): a permission with a party.
        "TestCollectRule.customs_office_on_import": "fulfilled",
        "TestCollectRule.customs_office_in_the_used_trade": "open: CustomsOffice MAY calculate and collect tax",
        "TestCollectRule.tax_office_branch_in_the_used_trade": "fulfilled",
        # Art. 9 (4): a prohibition.
        "TestRegisterRule.without_proof": "breached by RegistrationOffice because registered without proof of paid tax",
        "TestRegisterRule.with_proof": "open: RegistrationOffice MUST NOT register vehicle",
        # Art. 9 (3): the payment in 15 days.
        "TestBuyerPaysRule.on_time": "fulfilled",
        "TestBuyerPaysRule.late": "breached by Buyer because the tax is paid late",
        # Art. 12: a permission with a party and a condition.
        "TestPowerRule.minister_on_application": "fulfilled",
        "TestPowerRule.minister_on_other_subject": OPEN_POWER,
        "TestPowerRule.tax_administration_on_application": OPEN_POWER,
        # Art. 13 (2): the fine from 500 to 4.000 kuna for a base of 20.000 kuna. A fine of 100 is out of the range.
        "TestBuyerFineRule.in_range": "fulfilled",
        "TestBuyerFineRule.too_low": "open: Buyer MUST pay fine",
    },
    REG_L4: {
        # Art. 12: the maker and the subject of the regulation. "other_content" shows the limit of
        # this link: L4 does not read the content of the rules of a regulation.
        "TestPowerLink.minister": "TRUE",
        "TestPowerLink.other_maker": "FALSE",
        "TestPowerLink.other_subject": "FALSE",
        "TestPowerLink.other_content": "TRUE",
        "TestPowerLink.other_maker_refused":
            "The model refuses to answer: the regulation acts outside the power of Art. 12",
        "TestPowerLink.other_maker_refused.reason": "assertion satisfied",
        # Art. 9 (2) with Art. 13 (1): the duty with its consequence.
        "TestProducerPaysRule.paid_in_time": "fulfilled",
        "TestProducerPaysRule.paid_in_a_wrong_way": OPEN_FINE,
        "TestProducerPaysRule.not_paid": OPEN_FINE,
        "TestProducerPaysRule.late_then_a_fine": "fulfilled",
        "TestProducerPaysRule.late_then_a_fine_out_of_the_range": OPEN_FINE,
        # Art. 9 (2): the thirtieth day after 2 December 2002 is 1 January 2003.
        "TestProducerPaysRule.paid_on_the_last_day": "fulfilled",
        "TestProducerPaysRule.paid_one_day_late": OPEN_FINE,
        # Art. 13 (1): the fine is from 500,00 to 50.000,00 kuna. A fine outside the range leaves the rule open.
        "TestProducerPaysRule.late_then_the_lowest_fine": "fulfilled",
        "TestProducerPaysRule.late_then_the_highest_fine": "fulfilled",
        "TestProducerPaysRule.late_then_a_fine_below_the_range": OPEN_FINE,
        "TestProducerPaysRule.late_then_a_fine_over_the_range": OPEN_FINE,
    },
    # The Act alone has no content for the regulation on the prescribed way (Art. 12). Each
    # evaluation stops with an error that names the assumed value, and the exit code is 1.
    ALONE_L4: {
        "TestDelegatedDetail.postal_order": "error",
        "TestDelegatedDetail.bank_transfer": "error",
        "TestProducerPaysRule.in_the_act_alone": "error",
    },
    # The facts of L4 1.6.113 that the model depends on. See l4-facts.l4.
    FACTS_L4: {
        # NOT applies to the whole expression to its right, to the end of the chain.
        "TestNot.chain": "TRUE",
        "TestNot.comparison_in_parentheses": "TRUE",
        "TestNot.not_and_comparison_in_parentheses": "FALSE",
        "TestNot.not_and_comparison_in_two_parentheses": "FALSE",
        "TestNot.chain_with_or": "FALSE",
        "TestNot.chain_with_or_in_parentheses": "FALSE",
        "TestNot.last_operand": "TRUE",
        # The numbers are exact fractions. Double precision gives other results for the first three.
        "TestNumbers.tenths": "0.3",
        "TestNumbers.tenths_equal": "TRUE",
        "TestNumbers.tenths_again": "0.8",
        "TestNumbers.third": "0.3333333333333333",
        "TestNumbers.third_times_three": "1",
        "TestNumbers.third_is_not_the_printed_digits": "FALSE",
        "TestNumbers.product_of_two_big_numbers": "152415787532388367501905199875019052100",
        "TestNumbers.above_the_exact_range_of_a_double": "9007199254740993",
        # A date that does not exist is not an error. L4 changes it to another date.
        "TestDates.february_29_of_a_common_year": "DATE OF 1, 3, 2001",
        "TestDates.april_31": "DATE OF 1, 5, 2001",
        "TestDates.day_zero": "DATE OF 31, 12, 2000",
        "TestDates.month_zero": "DATE OF 1, 1, 2001",
    },
}
L4_ASSUMED = "`the regulation on the prescribed way`"

# A run of L4: file, the title of its section, the cases of the Catala model, the results that only
# L4 has, the exit code.
L4_RUNS = [
    (ACT_L4, "the test cases of the Act", {**MAIN, **WHOLE}, L4_ONLY[ACT_L4], "0"),
    (REG_L4, "the Act with a regulation", REGULATION, L4_ONLY[REG_L4], "0"),
    (ALONE_L4, "the Act alone: the prescribed way of payment", {}, L4_ONLY[ALONE_L4], "1"),
    (FACTS_L4, "the facts of L4 that the model depends on", {}, L4_ONLY[FACTS_L4], "0"),
]


def canon(text):
    text = text.replace("{", " ").replace("}", " ")
    text = re.sub(r"\[ ", "[", text)
    text = re.sub(r"; ]", "]", text)
    return re.sub(r"\s+", " ", text).strip()


def sections(path):
    """Split the log at the lines that start with "=== ". Give (title, lines)."""
    out = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if line.startswith("=== "):
                out.append((line, []))
            elif out:
                out[-1][1].append(line)
    return out


def results(lines):
    """Give the result blocks of a section as {scope: {case: value}}."""
    out = {}
    scope = case = None
    for line in lines:
        if line.startswith("┌─[RESULT]─"):
            scope = line.split("─")[2].strip()
            out[scope] = {}
        elif line.startswith("└─"):
            scope = case = None
        elif scope is None:
            continue
        elif re.match(r"\w+ =( |$)", line):
            case, value = line.split(" =", 1)
            out[scope][case] = value.strip()
        elif case is not None and line != "}":
            out[scope][case] += " " + line.strip()
    return out


def exit_code(lines):
    return next((line[5:] for line in lines if line.startswith("exit ")), None)


def l4_results(lines):
    """Give the results of a section of the L4 log as {label: value}."""
    out = {}
    label = None
    for line in lines:
        if re.match(r"[\w.]+ = ", line):
            label, value = line.split(" = ", 1)
            out[label] = value.strip()
        elif label is not None and not re.match(r"\w[\w ]*: ", line):
            out[label] += " " + line.strip()
        else:
            label = None
    return out


def l4_value(value):
    """Give a value of the Catala log in the form that L4 prints."""
    if value in ("true", "false"):
        return value.upper()
    date = re.fullmatch(r"\|(\d{4})-(\d{2})-(\d{2})\|", value)
    if date:
        return f"DATE OF {int(date[3])}, {int(date[2])}, {int(date[1])}"
    if value.startswith("$"):
        return Decimal(value[1:].replace(",", ""))
    return value


def l4_expected(expected):
    """Give {label: value} in the form of L4 for the cases of a table of expected results.

    A case with one value has the label "Scope.case". A case with more values has one label for each
    value: "Scope.case.field".
    """
    out = {}
    for scope, cases in expected.items():
        for case, value in cases.items():
            parts = value.split(" -- ")[1:]
            fields = dict(part.split(": ", 1) for part in parts) if parts else {"value": value}
            for name, got in fields.items():
                label = f"{scope}.{case}" if len(fields) == 1 else f"{scope}.{case}.{name}"
                out[label] = L4_TEXT.get(label, l4_value(got))
    return out


def trace(text):
    """Classify the result of a trace of a rule."""
    if text == "FULFILLED":
        return "fulfilled"
    breach = re.fullmatch(r'DEONTIC BREACHED: BREACH BY (\S+) BECAUSE "(.*)"', text)
    if breach:
        return f"breached by {breach[1]} because {breach[2]}"
    open_rule = re.match(r"PARTY (\S+) (MUST NOT|MUST|MAY) (`[^`]+`|\S+)", text)
    if open_rule:
        return f"open: {open_rule[1]} {open_rule[2]} {open_rule[3].strip('`')}"
    return "other: " + text


def l4_same(expected, actual):
    """Tell whether L4 gave the expected value.

    The L4 model is exact, and Catala rounds money to a lipa. So the comparison rounds the value of
    L4 to two decimals.
    """
    if isinstance(expected, Decimal):
        try:
            number = Fraction(actual)
        except (ValueError, ZeroDivisionError):
            return False
        return (Decimal(number.numerator) / Decimal(number.denominator)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP) == expected
    if expected == "error":
        return actual.startswith("ERROR: ") and L4_ASSUMED in actual
    if expected == "fulfilled" or expected.startswith(("breached by ", "open: ")):
        return trace(actual) == expected
    try:
        return Fraction(actual) == Decimal(expected)
    except (ValueError, ZeroDivisionError, ArithmeticError):
        return actual == expected


def l4_main(path):
    bad = 0
    log = sections(path)
    titles = [title for title, _ in log]
    version = next((lines for title, lines in log if title == "=== l4 version ==="), [])
    if L4_VERSION not in "\n".join(version):
        bad += 1
        print(f"  WRONG VERSION: the log does not tell L4 {L4_VERSION}")

    checks_ok = 0
    for path_l4 in L4_FILES:
        full = f"=== l4 check {path_l4} ==="
        lines = log[titles.index(full)][1] if full in titles else []
        text = canon(" ".join(lines))
        if full in titles and "ok: true " in text + " " and "diagnostics: 0 " in text + " " and exit_code(lines) == "0":
            checks_ok += 1
        else:
            bad += 1
            print(f"  WRONG CHECK {path_l4}: {text[:200]}")

    cases_ok = only_ok = runs_ok = 0
    only_total = 0
    cases_total = 0
    for file, title, shared, only, code in L4_RUNS:
        full = f"=== l4 run {file} ({title}) ==="
        if full not in titles:
            print("MISSING SECTION", full)
            bad += 1
            continue
        lines = log[titles.index(full)][1]
        got = l4_results(lines)
        expected = l4_expected(shared)
        only_total += len(only)
        cases_total += len({tuple(label.split(".")[:2]) for label in expected})
        by_case = {}
        for label, value in {**expected, **only}.items():
            actual = got.get(label, "")
            good = l4_same(value, actual)
            if label in expected:
                by_case.setdefault(".".join(label.split(".")[:2]), []).append(good)
            elif good:
                only_ok += 1
            if not good:
                bad += 1
                kind = "case of the Catala model" if label in expected else "result"
                print(f"  WRONG L4 {kind} {label}\n    expected: {value}\n    log:      {actual}")
        ok = sum(all(goods) for goods in by_case.values())
        cases_ok += ok
        extra = set(got) - set(expected) - set(only)
        if extra:
            bad += 1
            print(f"  NO EXPECTED VALUE in {file}: {', '.join(sorted(extra))}")
        if exit_code(lines) != code:
            bad += 1
            print(f"  EXIT CODE {exit_code(lines)} in {full}, expected {code}")
        else:
            runs_ok += 1
        print(f"L4 test cases of the Catala model with the expected value: {ok} of {len(by_case)} in {file}")
    for title in titles:
        if title.startswith("=== l4 run ") and title not in {f"=== l4 run {f} ({t}) ===" for f, t, _, _, _ in L4_RUNS}:
            bad += 1
            print("  NO EXPECTED RESULT", title)

    print(f"L4 files that pass l4 check with no diagnostic: {checks_ok} of {len(L4_FILES)}")
    print(f"L4 test cases of the Catala model with the expected value: {cases_ok} of {cases_total}")
    print(f"L4-only results with the expected value: {only_ok} of {only_total}")
    print(f"L4 runs with the expected exit code: {runs_ok} of {len(L4_RUNS)}")
    print("problems:", bad)
    sys.exit(1 if bad else 0)


def main():
    bad = 0
    log = sections(sys.argv[1])
    titles = [title for title, _ in log]
    for title, expected in TESTS.items():
        full = f"=== interpret {title} ==="
        if full not in titles:
            print("MISSING SECTION", full)
            bad += 1
            continue
        lines = log[titles.index(full)][1]
        got = results(lines)
        ok = 0
        for scope, cases in expected.items():
            for case, value in cases.items():
                actual = canon(got.get(scope, {}).get(case, ""))
                if actual == canon(value):
                    ok += 1
                else:
                    bad += 1
                    print(f"  WRONG {title.split(' ')[0]} {scope}.{case}\n    expected: {canon(value)}\n    log:      {actual}")
            extra = set(got.get(scope, {})) - set(cases)
            if extra:
                bad += 1
                print(f"  NO EXPECTED VALUE {scope}: {', '.join(sorted(extra))}")
        extra_scopes = set(got) - set(expected)
        if extra_scopes:
            bad += 1
            print(f"  NO EXPECTED VALUES in scopes: {', '.join(sorted(extra_scopes))}")
        code = exit_code(lines)
        if code != "0":
            bad += 1
            print(f"  EXIT CODE {code} in {full}")
        print(f"test cases with the expected value: {ok} of {sum(len(c) for c in expected.values())}"
              f" in {title.split(' ')[0]} ({len(expected)} scopes)")

    runs_ok = 0
    seen = set()
    for scope, path, text, code in RUNS:
        full = [t for t in titles if t.startswith(f"=== interpret -W -s {scope} {path} ")]
        if not full:
            print("MISSING SECTION", scope, path)
            bad += 1
            continue
        lines = log[titles.index(full[0])][1]
        seen.add(full[0])
        got = canon(results(lines).get(scope, {}).get("postal_order", ""))
        wrong = exit_code(lines) != code or (text and text not in "\n".join(lines))
        wrong = wrong or (text is None and got != REGULATED)
        if wrong:
            bad += 1
            print(f"  WRONG RUN {scope} on {path.rsplit('/', 1)[-1]}: exit {exit_code(lines)}, expected {code}, {got or 'no value'}")
        else:
            runs_ok += 1
    for title in titles:
        if title.startswith("=== interpret -W -s ") and title not in seen:
            bad += 1
            print("  NO EXPECTED RESULT", title)

    proofs_ok = 0
    seen = set()
    for title, lines in log:
        if not title.startswith("=== proof -s "):
            continue
        scope, path = title[len("=== proof -s "):-4].split(" ")
        seen.add((path, scope))
        expected = PROOFS.get((path, scope), UNKNOWN)
        text = "\n".join(lines)
        good = expected is not UNKNOWN and (CLEAN in text if expected is None else expected in text and CLEAN not in text)
        if good:
            proofs_ok += 1
        else:
            bad += 1
            print(f"  WRONG PROOF {title}: expected {expected or 'no error'}\n    {text.strip()[:200]}")
    for path, scope in set(PROOFS) - seen:
        bad += 1
        print("  MISSING PROOF", scope, path)

    typechecks_ok = 0
    for path, must, must_not in TYPECHECKS:
        full = [t for t in titles if t == f"=== typecheck {path} ==="]
        text = "\n".join(log[titles.index(full[0])][1]) if full else ""
        if not full or any(t not in text for t in must) or any(t in text for t in must_not):
            bad += 1
            print(f"  WRONG TYPECHECK {path}: {text.strip()[:200]}")
        else:
            typechecks_ok += 1

    print(f"proofs with the expected result: {proofs_ok} of {len(PROOFS)}")
    print(f"single-scope runs with the expected result: {runs_ok} of {len(RUNS)}")
    print(f"typechecks with the expected result: {typechecks_ok} of {len(TYPECHECKS)}")
    print("problems:", bad)
    sys.exit(1 if bad else 0)


if len(sys.argv) > 1 and sys.argv[1] == "--l4":
    l4_main(sys.argv[2])
else:
    main()
