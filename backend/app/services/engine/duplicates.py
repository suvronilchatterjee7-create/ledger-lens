"""Duplicate screening: invoices billed twice, payment references reused, invoices paid more than once."""
from __future__ import annotations

import re

import pandas as pd
from rapidfuzz import fuzz

from .data import Dataset
from .signals import Signal, d, inr, related


def norm_exact(no: str) -> str:
    """Uppercase and drop spaces, slashes, dashes, dots and underscores: 'bill 2026/00189' -> 'BILL202600189'."""
    return re.sub(r"[\s/\-_.]", "", str(no).upper())


def norm_unpadded(no: str) -> str:
    """Leading zeros removed from every number group, then normalised: 'BILL-2026-0307' -> 'BILL2026307'.
    Zeros are stripped before separators are dropped, otherwise '2026-0307' merges into one number."""
    return norm_exact(re.sub(r"(?<!\d)0+(?=\d)", "", str(no).upper()))


def _ordered(df: pd.DataFrame, date_col: str) -> pd.DataFrame:
    return df.sort_values([date_col, "id"]).reset_index(drop=True)


def detect_invoice_duplicates(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    inv = ds.invoices.copy()
    if inv.empty:
        return []
    inv["n_exact"] = inv["invoice_no"].map(norm_exact)
    inv["n_unpad"] = inv["invoice_no"].map(norm_unpadded)
    out: list[Signal] = []
    for _, g in inv.groupby("contractor_id"):
        g = _ordered(g, "invoice_date")
        rows = g.to_dict("records")
        for j, b in enumerate(rows):            # b is the later record of each pair
            for a in rows[:j]:
                gap = abs((b["invoice_date"] - a["invoice_date"]).days)
                amt_diff = abs(b["total_amount"] - a["total_amount"]) / max(abs(a["total_amount"]), 1.0)
                if b["n_exact"] == a["n_exact"]:
                    out.append(Signal("invoices", b["id"], "DUP_EXACT_INVOICE", "Exact duplicate invoice",
                        f'Invoice number "{b["invoice_no"]}" is the same as "{a["invoice_no"]}" (invoice {a["id"]}, '
                        f'{d(a["invoice_date"])}) from the same contractor once spaces and separators are ignored.',
                        1.0, {"related": related(("invoices", a["id"])), "fields": ["contractor_id", "invoice_no"],
                              "values": {"this": b["invoice_no"], "other": a["invoice_no"]}}))
                    continue
                # Near-identical = same number once zero padding is ignored ("INV-256" vs "INV-0256").
                # A plain similarity ratio also matches consecutive numbers ("00102" vs "00062"), which are
                # different invoices, so it is only used when the digits are identical too.
                same_digits = re.sub(r"\D", "", b["n_unpad"]) == re.sub(r"\D", "", a["n_unpad"])
                similar = b["n_unpad"] == a["n_unpad"] or (
                    same_digits and fuzz.ratio(b["n_exact"], a["n_exact"]) >= t["fuzzy_ratio"])
                if similar and amt_diff <= t["fuzzy_amount_pct"] and gap <= t["fuzzy_window_days"]:
                    out.append(Signal("invoices", b["id"], "DUP_FUZZY_INVOICE", "Near-identical invoice",
                        f'Invoice "{b["invoice_no"]}" differs from "{a["invoice_no"]}" (invoice {a["id"]}) only slightly; '
                        f"amount within {t['fuzzy_amount_pct']:.0%} and {gap} days apart.",
                        0.9, {"related": related(("invoices", a["id"])), "values": {"gap_days": gap,
                              "amount_diff_pct": round(amt_diff * 100, 2)}}))
                    continue
                if (b["project_id"] == a["project_id"] and b["total_amount"] == a["total_amount"]
                        and gap <= t["amount_window_days"]):
                    out.append(Signal("invoices", b["id"], "DUP_AMOUNT_VENDOR_WINDOW", "Same amount, same contractor and project",
                        f"Same contractor, project and amount ({inr(b['total_amount'])}) as invoice {a['id']} "
                        f"within {gap} days, under a different number.",
                        1.0, {"related": related(("invoices", a["id"])), "values": {"gap_days": gap}}))
                    continue
                if (b["project_id"] != a["project_id"] and b["total_amount"] == a["total_amount"]
                        and fuzz.token_sort_ratio(str(b["description"]), str(a["description"])) >= t["cross_project_desc_ratio"]):
                    out.append(Signal("invoices", b["id"], "DUP_CROSS_PROJECT", "Same bill charged to two projects",
                        f"Same contractor, amount ({inr(b['total_amount'])}) and description as invoice {a['id']}, "
                        f"but billed to another project.",
                        1.0, {"related": related(("invoices", a["id"]), ("projects", a["project_id"]))}))
    return out


def detect_payment_duplicates(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    pay = _ordered(ds.payments, "payment_date")
    out: list[Signal] = []
    first_by_ref: dict[str, int] = {}
    # the record entered first (lowest id) owns the reference; later entries reuse it
    for p in pay.sort_values("id").itertuples():
        ref = str(p.payment_ref).strip()
        if ref in first_by_ref:
            out.append(Signal("payments", p.id, "DUP_PAYMENT_REF", "Payment reference reused",
                f"Payment reference {ref} was already used by payment {first_by_ref[ref]}.",
                1.0, {"related": related(("payments", first_by_ref[ref])), "values": {"payment_ref": ref}}))
        else:
            first_by_ref[ref] = p.id
    inv_amt = ds.invoices.set_index("id")["total_amount"]
    for inv_id, g in pay.dropna(subset=["invoice_id"]).groupby("invoice_id"):
        if len(g) < 2 or inv_id not in inv_amt.index:
            continue
        limit = inv_amt[inv_id] * (1 + t["multi_payment_tolerance"])
        running = 0.0
        for p in g.itertuples():
            running += p.gross_amount
            if running > limit and p.Index != g.index[0]:
                out.append(Signal("payments", p.id, "DUP_MULTI_PAYMENT_INVOICE", "Invoice paid more than its amount",
                    f"Payments against invoice {int(inv_id)} total {inr(g['gross_amount'].sum())}, more than its "
                    f"amount {inr(inv_amt[inv_id])}.",
                    1.0, {"related": related(("invoices", inv_id), ("payments", [x for x in g["id"] if x != p.id]))}))
    return out
