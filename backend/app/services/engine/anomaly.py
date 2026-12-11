"""Statistical and machine-learning checks: peer outliers, contractor spikes, Benford's law, Isolation Forest."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import chisquare
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from .data import Dataset
from .signals import Signal, inr, related

BENFORD = np.log10(1 + 1 / np.arange(1, 10))

FEATURE_LABELS = {
    "log_amount": "invoice amount",
    "ratio_peer": "amount compared with the department-category median",
    "ratio_vendor": "amount compared with this contractor's median",
    "day_of_week": "day of the week",
    "day_of_month": "day of the month",
    "month": "month",
    "is_month_end": "month-end timing",
    "is_fy_end": "March (financial year-end) timing",
    "vendor_age_days": "contractor's age at invoice date",
    "vendor_invoice_count": "number of invoices from this contractor",
    "vendor_project_share": "contractor's share of project spending",
    "days_to_payment": "days between invoice and payment",
    "payments_per_invoice": "payments against this invoice",
    "progress_gap": "project financial-vs-physical progress gap",
}


def _invoice_frame(ds: Dataset) -> pd.DataFrame:
    """Direct-supply invoices only. Running-account invoices follow contract values set by tender and sanction,
    so they are a different population and are screened by the billing checks instead."""
    inv = ds.invoices.merge(ds.projects[["id", "department_id"]].rename(columns={"id": "pid"}), left_on="project_id", right_on="pid")
    return inv[(inv["total_amount"] > 0) & inv["ra_bill_id"].isna()].copy()


def detect_statistical(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    out: list[Signal] = []
    inv = _invoice_frame(ds)
    # 1. robust peer outlier: amount far above its department-category median (median / MAD on log amounts)
    inv["log_amt"] = np.log(inv["total_amount"])
    for (dep, cat), g in inv.groupby(["department_id", "category"]):
        if len(g) < t["outlier_min_group"]:
            continue
        med, med_log = g["total_amount"].median(), g["log_amt"].median()
        mad = 1.4826 * (g["log_amt"] - med_log).abs().median() or 1e-9
        for r in g.itertuples():
            z = (r.log_amt - med_log) / mad
            ratio = r.total_amount / med
            if z >= t["outlier_robust_z"] and ratio >= t["outlier_min_ratio"]:
                out.append(Signal("invoices", r.id, "STAT_AMOUNT_OUTLIER", "Unusual amount for its kind",
                    f"Amount {inr(r.total_amount)} is {ratio:.1f}x the {cat} median {inr(med)} in this department "
                    f"(robust z = {z:.1f}).", min(1.0, max(0.75, z / 7)),
                    {"values": {"ratio": round(ratio, 2), "robust_z": round(z, 2), "peer_median": round(med, 2)}}))
    # 2. spike against the contractor's own history (needs enough earlier invoices)
    for cid, g in inv.sort_values(["invoice_date", "id"]).groupby("contractor_id"):
        amts = g["total_amount"].tolist()
        for i, r in enumerate(g.itertuples()):
            if i < t["vendor_spike_min_prior"]:
                continue
            med = float(np.median(amts[:i]))
            if med > 0 and r.total_amount > t["vendor_spike_multiple"] * med:
                out.append(Signal("invoices", r.id, "STAT_VENDOR_SPIKE", "Spike for this contractor",
                    f"Invoice of {inr(r.total_amount)} is {r.total_amount/med:.1f}x this contractor's median invoice {inr(med)}.",
                    0.8, {"related": related(("contractors", cid)), "values": {"ratio": round(r.total_amount / med, 2)}}))
    # 3. Benford's law on each department's direct payments (department-level, informational)
    pay = ds.payments.merge(ds.projects[["id", "department_id"]].rename(columns={"id": "pid"}), left_on="project_id", right_on="pid")
    pay = pay[pay["ra_bill_id"].isna() & (pay["gross_amount"] >= 1)]
    for dep, g in pay.groupby("department_id"):
        if len(g) < t["benford_min_n"]:
            continue
        first = g["gross_amount"].astype(str).str.lstrip("0.").str[0].astype(int)
        obs = np.bincount(first, minlength=10)[1:10]
        _, p = chisquare(obs, BENFORD * obs.sum())
        if p < t["benford_p"]:
            top = (obs / obs.sum() - BENFORD).argsort()[-3:][::-1] + 1
            out.append(Signal("departments", int(dep), "STAT_BENFORD_DEVIATION", "Leading digits look unusual",
                f"Leading digits of {len(g)} direct payments depart from Benford's law (p = {p:.1e}); "
                f"digits {', '.join(map(str, sorted(top)))} appear more often than expected.", 1.0,
                {"values": {"n": int(len(g)), "p_value": float(p), "observed": obs.tolist()}}))
    return out


def ml_features(ds: Dataset) -> pd.DataFrame:
    inv = _invoice_frame(ds)
    f = pd.DataFrame(index=inv["id"].values)
    amt = inv["total_amount"].values
    f["log_amount"] = np.log(amt)
    peer = inv.groupby(["department_id", "category"])["total_amount"].transform("median").values
    f["ratio_peer"] = amt / peer
    vend = inv.groupby("contractor_id")["total_amount"].transform("median").values
    f["ratio_vendor"] = amt / vend
    dt = inv["invoice_date"]
    f["day_of_week"] = dt.dt.day_of_week.values
    f["day_of_month"] = dt.dt.day.values
    f["month"] = dt.dt.month.values
    f["is_month_end"] = dt.dt.is_month_end.astype(int).values
    f["is_fy_end"] = (dt.dt.month == 3).astype(int).values
    reg = inv["contractor_id"].map(ds.contractors.set_index("id")["registered_on"])
    f["vendor_age_days"] = (dt - reg).dt.days.fillna(0).values
    f["vendor_invoice_count"] = inv.groupby("contractor_id")["id"].transform("count").values
    proj_tot = inv.groupby("project_id")["total_amount"].transform("sum")
    pair_tot = inv.groupby(["project_id", "contractor_id"])["total_amount"].transform("sum")
    f["vendor_project_share"] = (pair_tot / proj_tot).values
    pay = ds.payments.groupby("invoice_id").agg(first=("payment_date", "min"), n=("id", "count"))
    f["days_to_payment"] = (inv["id"].map(pay["first"]) - dt).dt.days.fillna(0).values
    f["payments_per_invoice"] = inv["id"].map(pay["n"]).fillna(0).values
    latest = ds.progress_reports.sort_values("report_date").groupby("project_id").tail(1).set_index("project_id")
    f["progress_gap"] = inv["project_id"].map(latest["financial_progress_pct"] - latest["physical_progress_pct"]).fillna(0).values
    return f.replace([np.inf, -np.inf], 0).fillna(0)


def detect_isolation_forest(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    f = ml_features(ds)
    if len(f) < 50:
        return []
    x = StandardScaler().fit_transform(f.values)
    model = IsolationForest(n_estimators=t["ml_n_estimators"], contamination=t["ml_contamination"],
                            random_state=t["random_state"])
    model.fit(x)
    scores = -model.score_samples(x)                       # higher = more unusual
    pct = pd.Series(scores).rank(pct=True).values           # severity = percentile rank
    flagged = model.predict(x) == -1
    med = np.median(x, axis=0)
    out: list[Signal] = []
    for i in np.where(flagged)[0]:
        dev = x[i] - med
        top = np.argsort(-np.abs(dev))[:3]
        reasons = []
        for j in top:
            name = f.columns[j]
            raw = f.iloc[i, j]
            direction = "high" if dev[j] > 0 else "low"
            if name in ("ratio_peer", "ratio_vendor"):
                reasons.append(f"{FEATURE_LABELS[name]} is {raw:.1f}x")
            else:
                reasons.append(f"{FEATURE_LABELS[name]} unusually {direction}")
        out.append(Signal("invoices", int(f.index[i]), "ML_ISOLATION_FOREST", "Unusual combination (Isolation Forest)",
            "Isolation Forest places this invoice in the most unusual 5%: " + "; ".join(reasons) + ".",
            float(pct[i]), {"top_features": [{"feature": f.columns[j], "z": round(float(dev[j]), 2),
                                                "value": round(float(f.iloc[i, j]), 3)} for j in top],
                            "anomaly_percentile": round(float(pct[i]) * 100, 1)}))
    return out
