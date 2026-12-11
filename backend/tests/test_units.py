"""Small hand-made fixtures for the core rules: one positive and one negative case each."""
import pandas as pd
import pytest

from app.config import load_rules
from app.services.engine import billing, duplicates, rules
from app.services.engine.data import Dataset
from app.services.engine.explain import DISCLAIMER, clean, template_explanation
from app.services.engine.procurement import words_to_number
from app.services.engine.scoring import score_signals
from app.services.engine.signals import Signal, inr

CFG = load_rules()
T = pd.Timestamp


def ds(**frames) -> Dataset:
    base = {
        "invoices": pd.DataFrame(columns=["id", "invoice_no", "contractor_id", "project_id", "work_id", "ra_bill_id",
                                          "invoice_date", "total_amount", "description", "category"]),
        "payments": pd.DataFrame(columns=["id", "payment_ref", "invoice_id", "ra_bill_id", "contractor_id", "project_id",
                                          "gross_amount", "payment_date", "mode"]),
        "contractors": pd.DataFrame({"id": [1], "code": ["KPC-1"], "is_approved": [True], "registered_on": [T("2020-01-01")],
                                     "gstin": ["99ABCDE1234F1Z5"], "pan": ["ABCDE1234F"], "bank_account": ["1"], "address": ["A"],
                                     "is_blacklisted": [False], "blacklisted_on": [pd.NaT]}),
        "projects": pd.DataFrame({"id": [1], "code": ["P1"], "closed_on": [pd.NaT]}),
        "holidays": pd.DataFrame({"date": [T("2026-01-26")], "name": ["Republic Day"]}),
    }
    base.update(frames)
    return Dataset(frames=base)


def inv(i, no, amt, date, project=1, contractor=1, desc="Supply of cement", cat="materials"):
    return {"id": i, "invoice_no": no, "contractor_id": contractor, "project_id": project, "work_id": None,
            "ra_bill_id": None, "invoice_date": T(date), "total_amount": amt, "description": desc, "category": cat}


def codes(signals):
    return {(s.rule_code, s.entity_id) for s in signals}


# --- helpers -------------------------------------------------------------------------------------------------
def test_normalisation():
    assert duplicates.norm_exact("bill 2026/00189") == duplicates.norm_exact("BILL-2026-00189")
    assert duplicates.norm_unpadded("BILL-2026-0307") == duplicates.norm_unpadded("BILL-2026-00307")
    assert duplicates.norm_exact("INV-256") != duplicates.norm_exact("INV-0256")


def test_inr_and_words():
    assert inr(1234567.8) == "₹12,34,567.80"
    assert inr(500000) == "₹5,00,000"
    assert words_to_number("Rupees four crore ninety seven lakh sixty seven thousand eight hundred forty three "
                           "and fifty eight paisa only") == pytest.approx(49767843.58)


# --- duplicates --------------------------------------------------------------------------------------------
def test_exact_and_fuzzy_duplicates():
    d = ds(invoices=pd.DataFrame([
        inv(1, "BILL-2026-00189", 100000, "2026-01-05"), inv(2, "BILL 2026 00189", 100000, "2026-01-09"),
        inv(3, "INV-0256", 50000, "2026-02-01"), inv(4, "INV-256", 50200, "2026-02-10"),
        inv(5, "BILL-2026-00102", 70000, "2026-03-01"), inv(6, "BILL-2026-00062", 70000, "2026-03-20", project=2),
    ]))
    got = codes(duplicates.detect_invoice_duplicates(d, CFG))
    assert ("DUP_EXACT_INVOICE", 2) in got
    assert ("DUP_FUZZY_INVOICE", 4) in got
    assert not any(c == "DUP_FUZZY_INVOICE" and e == 6 for c, e in got)      # consecutive numbers are different invoices


def test_exact_duplicate_needs_same_contractor():
    d = ds(invoices=pd.DataFrame([inv(1, "INV-9", 1000, "2026-01-01"), inv(2, "INV-9", 1000, "2026-01-02", contractor=2)]))
    assert not codes(duplicates.detect_invoice_duplicates(d, CFG))


def test_payment_ref_reuse_and_overpayment():
    d = ds(invoices=pd.DataFrame([inv(1, "A", 100000, "2026-01-01")]),
           payments=pd.DataFrame([
               {"id": 1, "payment_ref": "R1", "invoice_id": 1, "ra_bill_id": None, "contractor_id": 1, "project_id": 1,
                "gross_amount": 100000, "payment_date": T("2026-01-03"), "mode": "RTGS"},
               {"id": 2, "payment_ref": "R1", "invoice_id": 1, "ra_bill_id": None, "contractor_id": 1, "project_id": 1,
                "gross_amount": 60000, "payment_date": T("2026-01-02"), "mode": "RTGS"}]))
    got = codes(duplicates.detect_payment_duplicates(d, CFG))
    assert ("DUP_PAYMENT_REF", 2) in got and ("DUP_PAYMENT_REF", 1) not in got
    assert ("DUP_MULTI_PAYMENT_INVOICE", 1) in got


# --- rules -------------------------------------------------------------------------------------------------
def pay(i, amt, date, mode="RTGS", invoice=1):
    return {"id": i, "payment_ref": f"R{i}", "invoice_id": invoice, "ra_bill_id": None, "contractor_id": 1, "project_id": 1,
            "gross_amount": amt, "payment_date": T(date), "mode": mode}


def test_payment_rules_positive_and_negative():
    d = ds(invoices=pd.DataFrame([inv(1, "A", 230000, "2026-01-10"),
                                  inv(2, "B", 240000, "2026-01-10", desc="Fixed lump-sum fee as per consultancy agreement")]),
           payments=pd.DataFrame([pay(1, 230000, "2026-01-11"),             # round amount, Sunday
                                  pay(2, 240000, "2026-01-12", invoice=2),   # round but documented lump sum
                                  pay(3, 25000, "2026-01-26", mode="cash"),  # holiday + large cash
                                  pay(4, 15000, "2026-01-13", mode="cash"),  # small cash is fine
                                  pay(5, 9999, "2026-01-05")]))              # paid before invoice
    got = codes(rules.detect_payment_rules(d, CFG))
    assert ("RULE_ROUND_AMOUNT", 1) in got and ("RULE_ROUND_AMOUNT", 2) not in got
    assert ("RULE_WEEKEND_HOLIDAY", 1) in got and ("RULE_WEEKEND_HOLIDAY", 3) in got
    assert ("RULE_CASH_LARGE", 3) in got and ("RULE_CASH_LARGE", 4) not in got
    assert ("RULE_PAYMENT_BEFORE_INVOICE", 5) in got and ("RULE_PAYMENT_BEFORE_INVOICE", 1) not in got


def test_split_invoices():
    rows = [inv(i, f"S{i}", 460000 + i, f"2026-04-0{i}") for i in range(1, 4)]
    rows.append(inv(9, "S9", 300000, "2026-04-02"))
    got = codes(rules.detect_split_invoices(ds(invoices=pd.DataFrame(rows)), CFG))
    assert {("RULE_SPLIT_INVOICE", i) for i in (1, 2, 3)} <= got and ("RULE_SPLIT_INVOICE", 9) not in got
    two = codes(rules.detect_split_invoices(ds(invoices=pd.DataFrame(rows[:2])), CFG))
    assert not two


def test_invalid_ids():
    c = pd.DataFrame({"id": [1, 2], "code": ["A", "B"], "gstin": ["99ABCDE1234F1Z5", "99FFBCP9593S1Z"],
                      "pan": ["ABCDE1234F", "ABCDE1234F"], "bank_account": ["1", "2"], "address": ["X", "Y"]})
    got = codes(rules.detect_contractor_rules(ds(contractors=c), CFG))
    assert ("RULE_INVALID_IDS", 2) in got and ("RULE_INVALID_IDS", 1) not in got
    assert ("RULE_SHARED_BANK", 1) in got and ("RULE_SHARED_BANK", 2) in got     # same PAN


# --- billing -----------------------------------------------------------------------------------------------
def test_missing_deduction_ignores_tiny_bills():
    rb = pd.DataFrame({"id": [1, 2], "work_id": [1, 1], "agreement_id": [1, 1], "bill_no": ["RA-1", "RA-2"],
                       "gross_amount": [1_000_000.0, 15.0], "period_to": [T("2026-01-31")] * 2, "bill_date": [T("2026-02-05")] * 2})
    ded = pd.DataFrame({"id": [1, 2, 3], "ra_bill_id": [1, 1, 1], "type": ["LABOUR_CESS", "INCOME_TAX_TDS", "GST_TDS"],
                        "amount": [10000.0, 20000.0, 10000.0]})   # GST_TDS deducted at half
    d = ds(ra_bills=rb, bill_deductions=ded, agreements=pd.DataFrame({"id": [1], "stipulated_completion": [T("2027-01-01")]}),
           extensions_of_time=pd.DataFrame(columns=["agreement_id", "days_extended"]),
           ra_bill_items=pd.DataFrame(columns=["ra_bill_id", "estimate_item_id", "qty_this_bill"]))
    got = codes(billing.detect_bill_rules(d, CFG))
    assert ("BILL_MISSING_DEDUCTION", 1) in got and ("BILL_MISSING_DEDUCTION", 2) not in got


# --- scoring and explanation ------------------------------------------------------------------------------
def sig(code, eid=1, sev=1.0):
    return Signal("invoices", eid, code, code.title(), f"{code} happened.", sev)


def test_scoring_saturates_and_bands():
    one = score_signals([sig("DUP_EXACT_INVOICE")], CFG)[0]
    assert one["risk_band"] == "critical" and one["flagged"]
    weak = score_signals([sig("RULE_ROUND_AMOUNT")], CFG)[0]
    assert weak["risk_band"] == "medium"
    many = score_signals([sig(c) for c in CFG["weights"] if c.startswith("DUP")], CFG)[0]
    assert many["risk_score"] < 100                                   # never certainty
    assert abs(sum(r["contribution"] for r in many["reasons"]) - 1) < 1e-3


def test_correlated_statistics_do_not_stack():
    f = score_signals([sig("STAT_AMOUNT_OUTLIER"), sig("STAT_VENDOR_SPIKE"), sig("ML_ISOLATION_FOREST")], CFG)[0]
    assert not f["flagged"]                                           # one fact, counted once, stays below 30


def test_explanation_has_disclaimer_and_no_banned_words():
    f = score_signals([sig("DUP_EXACT_INVOICE")], CFG)[0]
    text = template_explanation("invoice X", f)
    assert text.endswith(DISCLAIMER)
    assert "fraud" not in clean("possible fraud found").lower()
