"""Rule checks on payments and contractors, and budget / progress checks on projects and works."""
from __future__ import annotations

import re

import pandas as pd

from .data import Dataset
from .signals import Signal, d, inr, related

GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
PAN_RE = re.compile(r"^[A-Z]{5}\d{4}[A-Z]$")
LUMP_SUM_RE = re.compile(r"lump[- ]?sum fee", re.I)


def _payments_with_invoice(ds: Dataset) -> pd.DataFrame:
    inv = ds.invoices[["id", "invoice_date", "description", "category", "work_id", "total_amount"]].rename(
        columns={"id": "inv_id", "total_amount": "invoice_amount"})
    return ds.payments.merge(inv, left_on="invoice_id", right_on="inv_id", how="left")


def detect_payment_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    out: list[Signal] = []
    pay = _payments_with_invoice(ds)
    con = ds.contractors.set_index("id")
    proj = ds.projects.set_index("id")
    holidays = dict(zip(ds.holidays["date"], ds.holidays["name"])) if not ds.holidays.empty else {}

    for p in pay.itertuples():
        amt = p.gross_amount
        rel_inv = related(("invoices", p.invoice_id))
        # round amounts (documented fixed lump-sum fees are exempt)
        if (amt >= t["round_min_amount"] and float(amt) % t["round_multiple"] == 0
                and not LUMP_SUM_RE.search(str(p.description))):
            out.append(Signal("payments", p.id, "RULE_ROUND_AMOUNT", "Round amount",
                f"Payment of {inr(amt)} is a round multiple of {inr(t['round_multiple'])} above {inr(t['round_min_amount'])}.",
                1.0, {"related": rel_inv, "values": {"amount": amt}}))
        # Sundays and listed holidays
        pdate = p.payment_date
        if pd.notna(pdate) and (pdate.day_of_week == 6 or pdate in holidays):
            why = "Sunday" if pdate.day_of_week == 6 else holidays[pdate]
            out.append(Signal("payments", p.id, "RULE_WEEKEND_HOLIDAY", "Paid on a Sunday or holiday",
                f"Paid on {d(pdate)} ({why}).", 1.0, {"related": rel_inv}))
        # paid before the invoice date
        if pd.notna(p.invoice_date) and pdate < p.invoice_date:
            gap = (p.invoice_date - pdate).days
            out.append(Signal("payments", p.id, "RULE_PAYMENT_BEFORE_INVOICE", "Paid before invoice date",
                f"Payment dated {d(pdate)}, {gap} days before invoice date {d(p.invoice_date)}.",
                1.0, {"related": rel_inv, "values": {"gap_days": gap}}))
        # after project closure
        if p.project_id in proj.index:
            pr = proj.loc[p.project_id]
            if pd.notna(pr["closed_on"]) and pdate > pr["closed_on"]:
                out.append(Signal("payments", p.id, "RULE_AFTER_PROJECT_CLOSE", "Paid after project closure",
                    f"Payment dated {d(pdate)}, after project {pr['code']} was closed on {d(pr['closed_on'])}.",
                    1.0, {"related": rel_inv + related(("projects", p.project_id))}))
        # unapproved contractor
        if p.contractor_id in con.index and not bool(con.loc[p.contractor_id, "is_approved"]):
            out.append(Signal("payments", p.id, "RULE_UNAPPROVED_VENDOR", "Contractor not on approved list",
                f"Paid {inr(amt)} to {con.loc[p.contractor_id, 'code']}, which is not an approved contractor.",
                1.0, {"related": related(("contractors", p.contractor_id)) + rel_inv}))
        # large cash
        if str(p.mode).lower() == "cash" and amt >= t["cash_limit"]:
            out.append(Signal("payments", p.id, "RULE_CASH_LARGE", "Large cash payment",
                f"Cash payment of {inr(amt)}, above the {inr(t['cash_limit'])} cash limit.", 1.0, {"related": rel_inv}))

    # new contractor receiving a large first payment
    first = pay.sort_values(["payment_date", "id"]).groupby("contractor_id").head(1)
    for p in first.itertuples():
        if p.contractor_id not in con.index:
            continue
        reg = con.loc[p.contractor_id, "registered_on"]
        if pd.notna(reg) and (p.payment_date - reg).days < t["new_vendor_days"] and p.gross_amount >= t["new_vendor_min_payment"]:
            out.append(Signal("payments", p.id, "RULE_NEW_VENDOR_LARGE", "Large first payment to a new contractor",
                f"First payment of {inr(p.gross_amount)} to a contractor registered on {d(reg)}, "
                f"{(p.payment_date - reg).days} days earlier.",
                1.0, {"related": related(("contractors", p.contractor_id), ("invoices", p.invoice_id))}))
    return out


def detect_split_invoices(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    lo, hi = t["split_low_pct"] * t["approval_limit"], t["approval_limit"]
    near = ds.invoices[(ds.invoices["total_amount"] >= lo) & (ds.invoices["total_amount"] < hi)]
    out: dict[int, Signal] = {}
    for cid, g in near.groupby("contractor_id"):
        g = g.sort_values(["invoice_date", "id"])
        dates, ids = list(g["invoice_date"]), list(g["id"])
        for i in range(len(ids)):
            members = [ids[j] for j in range(i, len(ids)) if (dates[j] - dates[i]).days <= t["split_window_days"]]
            if len(members) >= t["split_min_count"]:
                for m in members:
                    others = [x for x in members if x != m]
                    out.setdefault(m, Signal("invoices", m, "RULE_SPLIT_INVOICE", "Split under approval limit",
                        f"One of {len(members)} invoices from this contractor within {t['split_window_days']} days, "
                        f"each {int(t['split_low_pct']*100)}-100% of the {inr(t['approval_limit'])} approval limit.",
                        1.0, {"related": related(("invoices", others)), "values": {"group_size": len(members)}}))
    return list(out.values())


def detect_contractor_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    out: list[Signal] = []
    c = ds.contractors.copy()
    for r in c.itertuples():
        bad = []
        if not GSTIN_RE.match(str(r.gstin or "")):
            bad.append(f'GSTIN "{r.gstin}"')
        if not PAN_RE.match(str(r.pan or "")):
            bad.append(f'PAN "{r.pan}"')
        if bad:
            out.append(Signal("contractors", r.id, "RULE_INVALID_IDS", "Invalid GSTIN or PAN",
                f"{' and '.join(bad)} not in a valid format.", 1.0, {"values": {"gstin": r.gstin, "pan": r.pan}}))
    c["addr_norm"] = c["address"].astype(str).str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    seen: dict[int, Signal] = {}
    for col, label in (("bank_account", "bank account"), ("pan", "PAN"), ("addr_norm", "address")):
        for val, g in c.dropna(subset=[col]).groupby(col):
            if len(g) < 2 or str(val) in ("", "nan", "<NA>"):
                continue
            for r in g.itertuples():
                others = [x for x in g["id"] if x != r.id]
                seen.setdefault(r.id, Signal("contractors", r.id, "RULE_SHARED_BANK", "Shares bank, PAN or address",
                    f"{len(g)} contractors share the same {label}.", 1.0,
                    {"related": related(("contractors", others)), "values": {"shared": label}}))
    return out + list(seen.values())


def detect_budget_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    as_of = pd.Timestamp(cfg["data"]["as_of"])
    out: list[Signal] = []
    rel = ds.fund_releases.groupby("project_id")["amount"].sum()
    spent = ds.payments.groupby("project_id")["gross_amount"].sum()
    for p in ds.projects.itertuples():
        r, s, sanc = float(rel.get(p.id, 0.0)), float(spent.get(p.id, 0.0)), float(p.sanctioned_amount)
        rid = ds.fund_releases.loc[ds.fund_releases["project_id"] == p.id, "id"]
        if r > sanc:
            out.append(Signal("projects", p.id, "BUD_RELEASE_EXCEEDS_SANCTION", "Releases above sanction",
                f"Total releases {inr(r)} exceed the sanctioned amount {inr(sanc)}.", 1.0,
                {"related": related(("fund_releases", rid)), "values": {"released": r, "sanctioned": sanc}}))
        if s > r:
            out.append(Signal("projects", p.id, "BUD_SPEND_EXCEEDS_RELEASE", "Spending above releases",
                f"Payments {inr(s)} exceed total releases {inr(r)}.", 1.0, {"values": {"spent": s, "released": r}}))
        if s > sanc:
            out.append(Signal("projects", p.id, "BUD_SPEND_EXCEEDS_SANCTION", "Spending above sanction",
                f"Payments {inr(s)} exceed the sanctioned amount {inr(sanc)}.", 1.0, {"values": {"spent": s, "sanctioned": sanc}}))
        old = ds.fund_releases[(ds.fund_releases["project_id"] == p.id)
                               & (ds.fund_releases["release_date"] <= as_of - pd.DateOffset(months=t["idle_months"]))]
        if len(old) and old["amount"].sum() > 0 and s < t["idle_spent_pct"] * old["amount"].sum():
            out.append(Signal("projects", p.id, "BUD_IDLE_FUNDS", "Released funds lying idle",
                f"Releases of {inr(old['amount'].sum())} made more than {t['idle_months']} months ago; only {inr(s)} spent.",
                1.0, {"related": related(("fund_releases", old["id"]))}))

    pr = ds.progress_reports.sort_values(["report_date", "id"])
    latest = pr.groupby("work_id").tail(1)
    for r in latest.itertuples():
        gap = r.financial_progress_pct - r.physical_progress_pct
        if gap >= t["progress_gap_points"]:
            out.append(Signal("works", r.work_id, "BUD_PROGRESS_GAP", "Money ahead of the work",
                f"Financial progress {r.financial_progress_pct:.2f}% vs physical {r.physical_progress_pct:.2f}% in the "
                f"latest report ({d(r.report_date)}).", 1.0,
                {"related": related(("progress_reports", r.id)), "values": {"gap_points": round(gap, 2)}}))

    # reported expenditure vs actual payments for the work up to the report date
    pay = _payments_with_invoice(ds).dropna(subset=["work_id"])
    for wid, g in pr.dropna(subset=["reported_expenditure"]).groupby("work_id"):
        wp = pay[pay["work_id"] == wid].sort_values("payment_date")
        for r in g.itertuples():
            actual = float(wp.loc[wp["payment_date"] <= r.report_date, "gross_amount"].sum())
            rep = float(r.reported_expenditure)
            if actual > 0 and abs(rep - actual) > t["reported_mismatch_pct"] * actual:
                out.append(Signal("progress_reports", r.id, "BUD_REPORTED_MISMATCH", "Reported spend does not match payments",
                    f"Reported expenditure {inr(rep)} differs from actual payments {inr(actual)} by "
                    f"{abs(rep-actual)/actual:.0%}.", 1.0, {"related": related(("works", wid)),
                    "values": {"reported": rep, "actual": actual}}))

    # year-end surge by department
    fy = t["year_end_fy"]
    start = pd.Timestamp(f"{fy[:4]}-04-01")
    end = start + pd.DateOffset(years=1) - pd.Timedelta(days=1)
    p2 = ds.payments.merge(ds.projects[["id", "department_id"]].rename(columns={"id": "pid"}), left_on="project_id", right_on="pid")
    p2 = p2[(p2["payment_date"] >= start) & (p2["payment_date"] <= end)]
    for dep, g in p2.groupby("department_id"):
        monthly = g.groupby(g["payment_date"].dt.to_period("M"))["gross_amount"].sum()
        monthly = monthly.reindex(pd.period_range(start, end, freq="M"), fill_value=0.0)
        march = float(monthly.iloc[-1])
        avg = float(monthly.mean())
        if avg > 0 and march > t["year_end_multiple"] * avg:
            out.append(Signal("departments", dep, "BUD_YEAR_END_SURGE", "Year-end spending surge",
                f"March {end.year} spending is {march/avg:.1f}x the FY {fy} monthly average.", 1.0,
                {"values": {"march": march, "monthly_avg": avg}}))
    return out
