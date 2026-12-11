"""Billing checks: running-account bills, measurements, deductions, variations and extensions of time."""
from __future__ import annotations

import pandas as pd

from .data import Dataset
from .signals import Signal, d, inr, related


def detect_bill_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    out: list[Signal] = []
    agr = ds.agreements.set_index("id")
    eot_days = ds.extensions_of_time.groupby("agreement_id")["days_extended"].sum()
    eot_count = ds.extensions_of_time.groupby("agreement_id").size()
    rb = ds.ra_bills
    # billing after stipulated completion with no extension of time: the first bill that runs past the date
    # is the one to review; later bills on the same agreement follow from it.
    flagged_agreements: set[int] = set()
    for b in rb.sort_values(["period_to", "id"]).itertuples():
        if b.agreement_id not in agr.index or pd.isna(b.period_to) or b.agreement_id in flagged_agreements:
            continue
        end = agr.loc[b.agreement_id, "stipulated_completion"] + pd.Timedelta(days=int(eot_days.get(b.agreement_id, 0)))
        if b.period_to > end and int(eot_count.get(b.agreement_id, 0)) == 0:
            flagged_agreements.add(b.agreement_id)
            out.append(Signal("ra_bills", b.id, "BILL_AFTER_COMPLETION_NO_EOT", "Billed after completion date",
                f"Bill period ends {d(b.period_to)}, after stipulated completion {d(end)}, and no extension of time is on record.",
                1.0, {"related": related(("agreements", b.agreement_id))}))
    # statutory deductions missing or short
    ded = ds.bill_deductions.groupby(["ra_bill_id", "type"])["amount"].sum()
    for b in rb[rb["gross_amount"] > 0].itertuples():
        for typ, rate in t["deduction_rates"].items():
            got = float(ded.get((b.id, typ), 0.0))
            expected = rate * b.gross_amount
            if expected >= 1.0 and got < t["deduction_short_ratio"] * expected:   # under Re 1 rounds to nothing
                state = "missing" if got == 0 else "short-deducted"
                out.append(Signal("ra_bills", b.id, "BILL_MISSING_DEDUCTION", "Statutory deduction missing",
                    f"{typ} {state} on this bill: {inr(got)} against about {inr(rate * b.gross_amount)} expected "
                    f"({rate:.0%} of gross {inr(b.gross_amount)}).", 1.0, {"related": related(("works", b.work_id)),
                    "values": {"type": typ, "deducted": got, "expected": round(rate * b.gross_amount, 2)}}))
                break
    # the same items and quantities billed twice on one work
    items = ds.ra_bill_items.dropna(subset=["ra_bill_id"])
    sig = items.assign(q=items["qty_this_bill"].round(3)).groupby("ra_bill_id").apply(
        lambda g: tuple(sorted(zip(g["estimate_item_id"].astype(int), g["q"]))), include_groups=False)
    for wid, g in rb.sort_values(["bill_date", "id"]).groupby("work_id"):
        seen: dict[tuple, int] = {}
        for b in g.itertuples():
            s = sig.get(b.id)
            if not s:
                continue
            # whole-number counts (1 pump, 2 nos) legitimately recur; a repeat of measured fractional
            # quantities (11.603 m3) is the pattern that points to the same bill being presented again
            measured = any(abs(q - round(q)) > 1e-9 for _, q in s)
            if s in seen and measured:
                prev = rb.set_index("id").loc[seen[s], "bill_no"]
                out.append(Signal("ra_bills", b.id, "BILL_DUPLICATE_RA", "Same bill submitted twice",
                    f"Items and quantities identical to {prev} of the same work.", 1.0,
                    {"related": related(("ra_bills", seen[s]))}))
            else:
                seen[s] = b.id
    return out


def detect_quantity_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    out: list[Signal] = []
    rb = ds.ra_bills.set_index("id")
    items = ds.ra_bill_items.dropna(subset=["ra_bill_id"]).merge(
        ds.ra_bills[["id", "work_id", "period_from", "period_to", "bill_date"]].rename(columns={"id": "bid"}),
        left_on="ra_bill_id", right_on="bid")
    mb = ds.measurement_book
    mb_idx = {k: g for k, g in mb.groupby(["work_id", "estimate_item_id"])}
    for it in items[items["qty_this_bill"] > 0].itertuples():
        g = mb_idx.get((it.work_id, it.estimate_item_id))
        if g is None:
            continue
        measured = float(g.loc[(g["measured_on"] >= it.period_from) & (g["measured_on"] <= it.period_to), "quantity"].sum())
        if it.qty_this_bill > measured * (1 + t["mb_tolerance_pct"]) + 0.001:
            ids = g.loc[(g["measured_on"] >= it.period_from) & (g["measured_on"] <= it.period_to), "id"]
            out.append(Signal("ra_bill_items", it.id, "BILL_MB_MISMATCH", "Billed more than measured",
                f"Billed quantity {it.qty_this_bill:.3f} is more than the {measured:.3f} recorded in the measurement "
                f"book for the period.", 1.0, {"related": related(("ra_bills", it.ra_bill_id), ("measurement_book", ids))}))
    # cumulative quantity above estimate with no variation approved for the item
    est_qty = ds.estimate_items.set_index("id")["quantity"]
    varied = set(ds.variations["estimate_item_id"].dropna().astype(int))
    for eid, g in items.sort_values(["bill_date", "ra_bill_id"]).groupby("estimate_item_id"):
        if int(eid) in varied or eid not in est_qty.index or est_qty[eid] <= 0:
            continue
        over = g[g["qty_cumulative"] > est_qty[eid] * (1 + t["qty_over_estimate_pct"])]
        if not over.empty:
            it = over.iloc[0]
            out.append(Signal("ra_bill_items", int(it["id"]), "BILL_QTY_EXCEEDS_ESTIMATE", "Quantity above estimate",
                f"Cumulative billed quantity {it['qty_cumulative']:.3f} exceeds estimate quantity {est_qty[eid]:.3f} "
                f"by {it['qty_cumulative']/est_qty[eid]-1:.0%} with no approved variation.", 1.0,
                {"related": related(("ra_bills", it["ra_bill_id"]), ("estimate_items", eid))}))
    for m in mb[mb["measured_by_official_id"] == mb["checked_by_official_id"]].itertuples():
        out.append(Signal("measurement_book", m.id, "BILL_SAME_MEASURER_CHECKER", "Measured and checked by the same person",
            "Measurement recorded and check-measured by the same official.", 1.0,
            {"related": related(("officials", m.measured_by_official_id))}))
    # credit for dismantled material not recovered
    for m in ds.material_recoveries.itertuples():
        if m.expected_credit > 0 and m.recovered_amount < t["credit_recovered_min_pct"] * m.expected_credit:
            out.append(Signal("material_recoveries", m.id, "BILL_CREDIT_NOT_RECOVERED", "Material credit not recovered",
                f"Only {m.recovered_amount/m.expected_credit:.0%} of the expected dismantled-material credit "
                f"({inr(m.expected_credit)}) recovered.", 1.0, {"related": related(("works", m.work_id))}))
    # billed basic value above approved basic plus approved variations
    billed = ds.ra_bill_items.dropna(subset=["ra_bill_id"]).merge(ds.ra_bills[["id", "work_id"]], left_on="ra_bill_id",
                                                                   right_on="id", suffixes=("", "_b"))
    billed = billed.groupby("work_id")["amount"].sum()
    var = ds.variations.groupby("work_id")["amount_change"].sum()
    for s in ds.sanction_orders.itertuples():
        allowed = float(s.approved_basic_amount) + float(var.get(s.work_id, 0.0))
        b = float(billed.get(s.work_id, 0.0))
        if b > allowed * (1 + t["cumulative_tolerance_pct"]):
            out.append(Signal("works", s.work_id, "BILL_CUMULATIVE_EXCEEDS_SANCTION", "Billing above sanction",
                f"Billed basic value {inr(b)} exceeds approved basic {inr(s.approved_basic_amount)} plus approved variations.",
                1.0, {"related": related(("sanction_orders", s.id)), "values": {"billed": b, "allowed": allowed}}))
    return out


def detect_variation_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    out: list[Signal] = []
    limits = t["variation_limits"]
    for v in ds.variations.itertuples():
        lim = limits.get(str(v.approval_level))
        if lim is not None and abs(v.pct_of_contract) > lim:
            nxt = {"EE": "SE", "SE": "CE", "CE": "Government"}.get(str(v.approval_level), "Government")
            out.append(Signal("variations", v.id, "VAR_ABOVE_DELEGATION", "Variation approved above delegation",
                f"Variation of {v.pct_of_contract:.2f}% of contract approved at {v.approval_level} level "
                f"(limit {lim:g}%; needs {nxt}).", 1.0, {"related": related(("works", v.work_id))}))
    se = limits["SE"]
    for wid, g in ds.variations.groupby("work_id"):
        small = g[(g["pct_of_contract"] >= t["variation_small_low_pct"]) & (g["pct_of_contract"] < se)]
        if len(small) >= t["variation_small_min_count"]:
            out.append(Signal("works", wid, "VAR_REPEATED_SMALL", "Repeated variations just under a limit",
                f"{len(small)} variations on one work, each just under the SE delegation limit of {se:g}%.", 1.0,
                {"related": related(("variations", small["id"]))}))
    eot = ds.extensions_of_time
    for aid, g in eot.groupby("agreement_id"):
        cd = g[g["reason"].astype(str).str.lower() == "contractor delay"]
        if len(cd) >= t["eot_min_count"] and not cd["with_penalty"].any():
            out.append(Signal("agreements", aid, "EOT_REPEATED_NO_PENALTY", "Repeated extensions without penalty",
                f"{len(cd)} extensions citing contractor delay, all without penalty.", 1.0,
                {"related": related(("extensions_of_time", cd["id"]))}))
    return out
