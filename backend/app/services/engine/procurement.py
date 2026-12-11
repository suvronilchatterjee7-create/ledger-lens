"""Procurement checks: tenders, bids, committee decisions, sanction orders and estimates."""
from __future__ import annotations

import re
from collections import defaultdict

import pandas as pd

from .data import Dataset
from .signals import Signal, d, inr, related, round_half_up

_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_SCALES = {"thousand": 1_000, "lakh": 100_000, "lakhs": 100_000, "crore": 10_000_000, "crores": 10_000_000}


def words_to_number(text: str) -> float | None:
    """Parse Indian-style amounts: 'Rupees one crore forty five lakh ... and fifty four paisa only'."""
    t = re.sub(r"[^a-z ]", " ", str(text).lower()).replace("rupees", " ").replace("only", " ")
    rupees, _, paise = t.partition(" and ")

    def parse(part: str) -> int | None:
        total, cur, seen = 0, 0, False
        for w in part.replace("paisa", " ").replace("paise", " ").split():
            if w in _UNITS:
                cur += _UNITS[w]
            elif w in _TENS:
                cur += _TENS[w]
            elif w == "hundred":
                cur *= 100
            elif w in _SCALES:
                total += cur * _SCALES[w]
                cur = 0
            else:
                continue
            seen = True
        return total + cur if seen else None

    r = parse(rupees)
    if r is None:
        return None
    p = parse(paise) if paise.strip() else 0
    return r + (p or 0) / 100


def _latest_estimates(ds: Dataset) -> pd.DataFrame:
    return ds.base_estimates.sort_values(["work_id", "revision_no"]).groupby("work_id").tail(1)


def detect_tender_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    out: list[Signal] = []
    resp = ds.bids[ds.bids["is_responsive"]].groupby("tender_id").size()
    so_by_tender = ds.sanction_orders.set_index("tender_id")["id"] if not ds.sanction_orders.empty else pd.Series(dtype=int)
    for r in ds.tenders.itertuples():
        mode, est = str(r.mode).upper(), float(r.estimated_value)
        window = (r.bid_close_date - r.notice_date).days if pd.notna(r.bid_close_date) and pd.notna(r.notice_date) else None
        if mode == "OPEN" and est > t["short_window_min_value"] and window is not None and window < t["short_window_days"]:
            out.append(Signal("tenders", r.id, "PROC_SHORT_BID_WINDOW", "Short bid window",
                f"Open tender of {inr(est)} with a bid window of {window} days (minimum {t['short_window_days']}).",
                1.0, {"related": related(("works", r.work_id)), "values": {"window_days": window}}))
        just = "" if pd.isna(r.justification) else str(r.justification).strip()
        if mode == "NOMINATION" and est > t["nomination_min_value"] and not just.lower().startswith("emergency"):
            out.append(Signal("tenders", r.id, "PROC_NOMINATION_NO_JUSTIFICATION", "Nomination without justification",
                f'Nomination above {inr(t["nomination_min_value"])} with justification "{just or "blank"}".',
                1.0, {"related": related(("works", r.work_id))}))
        if (mode == "OPEN" and est > t["single_bid_min_value"] and str(r.status) == "awarded"
                and int(resp.get(r.id, 0)) == 1):
            out.append(Signal("tenders", r.id, "PROC_SINGLE_BID_ACCEPTED", "Single bid accepted",
                f"Open tender of {inr(est)} awarded on a single responsive bid without retender.",
                1.0, {"related": related(("sanction_orders", so_by_tender.get(r.id)))}))
    return out


def detect_sanction_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    out: list[Signal] = []
    est = _latest_estimates(ds).set_index("work_id")
    bidders = ds.bids.groupby("tender_id")["contractor_id"].apply(set)
    con = ds.contractors.set_index("id")
    meet = ds.committee_meetings.set_index("id")
    for s in ds.sanction_orders.itertuples():
        basic = float(s.approved_basic_amount)
        # award above estimate with nothing recorded to explain it
        if s.work_id in est.index:
            base = float(est.loc[s.work_id, "total_basic_cost"])
            # every tender carries a generic committee remark, so the margin itself is the test
            if base > 0 and basic > base * (1 + t["award_above_estimate_pct"]):
                out.append(Signal("sanction_orders", s.id, "PROC_AWARD_ABOVE_ESTIMATE", "Award above estimate",
                    f"Approved basic amount {inr(basic)} is {basic/base-1:.1%} above the base estimate {inr(base)} "
                    f"with no specific justification recorded.", 1.0,
                    {"related": related(("works", s.work_id), ("tenders", s.tender_id), ("base_estimates", est.loc[s.work_id, "id"]))}))
        if s.contractor_id not in bidders.get(s.tender_id, set()):
            code = con.loc[s.contractor_id, "code"] if s.contractor_id in con.index else s.contractor_id
            out.append(Signal("sanction_orders", s.id, "PROC_AWARD_TO_NON_BIDDER", "Award to a contractor who did not bid",
                f"Sanction issued to {code}, which did not bid on tender {s.tender_id}.", 1.0,
                {"related": related(("tenders", s.tender_id), ("contractors", s.contractor_id))}))
        if s.contractor_id in con.index:
            c = con.loc[s.contractor_id]
            if bool(c["is_blacklisted"]) and pd.notna(c["blacklisted_on"]) and s.letter_date > c["blacklisted_on"]:
                out.append(Signal("sanction_orders", s.id, "PROC_BLACKLISTED_CONTRACTOR", "Award after blacklisting",
                    f"Award issued to {c['code']} on {d(s.letter_date)}, after its blacklisting on {d(c['blacklisted_on'])}.",
                    1.0, {"related": related(("contractors", s.contractor_id))}))
        # money formula
        ohc = round_half_up(basic * s.ohc_pct / 100)
        lc = round_half_up(basic * s.lc_pct / 100)
        gst = round_half_up((basic + ohc + lc) * s.gst_pct / 100)
        total = round_half_up(basic + ohc + lc + gst)
        diffs = {k: float(v) - e for k, v, e in (("OHC", s.ohc_amount, ohc), ("LC", s.lc_amount, lc),
                                                 ("GST", s.gst_amount, gst), ("TOTAL", s.grand_total, total))}
        bad = {k: v for k, v in diffs.items() if abs(v) > t["computation_tolerance"]}
        if bad:
            k, v = max(bad.items(), key=lambda kv: abs(kv[1]))
            out.append(Signal("sanction_orders", s.id, "PROC_COMPUTATION_ERROR", "Sanction arithmetic does not add up",
                f"{k} figure in the sanction is off by {inr(abs(v))} from the formula.", 1.0,
                {"related": related(("works", s.work_id)), "values": {kk: round(vv, 2) for kk, vv in bad.items()}}))
        words = words_to_number(s.amount_in_words)
        if words is not None and abs(words - basic) > 0.5:
            out.append(Signal("sanction_orders", s.id, "PROC_WORDS_MISMATCH", "Amount in words differs from figures",
                f"Amount in words reads {inr(words)} but the approved basic amount in figures is {inr(basic)}.", 1.0,
                {"related": related(("works", s.work_id))}))
        if s.ref_meeting_id in meet.index and s.letter_date < meet.loc[s.ref_meeting_id, "meeting_date"]:
            out.append(Signal("sanction_orders", s.id, "PROC_DATE_SEQUENCE", "Documents out of order",
                f"Sanction letter dated {d(s.letter_date)}, before the recommending meeting on "
                f"{d(meet.loc[s.ref_meeting_id, 'meeting_date'])}.", 1.0,
                {"related": related(("committee_meetings", s.ref_meeting_id))}))
    so = ds.sanction_orders.set_index("id")
    for a in ds.agreements.itertuples():
        if a.sanction_order_id in so.index and a.signed_on < so.loc[a.sanction_order_id, "letter_date"]:
            out.append(Signal("agreements", a.id, "PROC_DATE_SEQUENCE", "Documents out of order",
                f"Agreement signed on {d(a.signed_on)}, before the Government sanction letter dated "
                f"{d(so.loc[a.sanction_order_id, 'letter_date'])}.", 1.0,
                {"related": related(("sanction_orders", a.sanction_order_id))}))
    return out


def detect_rate_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    t = cfg["thresholds"]
    out: list[Signal] = []
    sor = ds.schedule_of_rates
    state = sor[sor["district_id"].isna()].set_index(["item_code", "fiscal_year"])["rate"]
    local = sor[sor["district_id"].notna()].set_index(["item_code", "fiscal_year", "district_id"])["rate"]
    be = ds.base_estimates.merge(ds.works[["id", "project_id"]].rename(columns={"id": "wid"}), left_on="work_id", right_on="wid")
    be = be.merge(ds.projects[["id", "district_id"]].rename(columns={"id": "pid"}), left_on="project_id", right_on="pid")
    be = be.set_index("id")
    for it in ds.estimate_items.itertuples():
        if it.is_credit_item or it.estimate_id not in be.index:
            continue
        e = be.loc[it.estimate_id]
        key = (it.sor_item_code, e["sor_year"])
        ref = local.get((*key, float(e["district_id"])), state.get(key))
        if ref is None or pd.isna(ref) or ref <= 0:
            continue
        if it.rate > ref * (1 + t["rate_above_sor_pct"]):
            out.append(Signal("estimate_items", it.id, "PROC_ITEM_RATE_ABOVE_SOR", "Item rate above schedule of rates",
                f"Item {it.sor_item_code} carried at {inr(it.rate)}, {it.rate/ref-1:.0%} above the {e['sor_year']} SOR rate {inr(ref)}.",
                1.0, {"related": related(("works", e["work_id"]), ("base_estimates", it.estimate_id)),
                      "values": {"rate": it.rate, "sor_rate": float(ref)}}))
    credit = ds.estimate_items.set_index("id")["is_credit_item"]
    for c in ds.item_rate_comparisons.itertuples():
        is_credit = bool(credit.get(c.estimate_item_id, False))
        better = max(c.offer_rate, c.base_estimate_rate) if is_credit else min(c.offer_rate, c.base_estimate_rate)
        worse = (c.recommended_rate < better - 0.005) if is_credit else (c.recommended_rate > better + 0.005)
        if worse:
            out.append(Signal("item_rate_comparisons", c.id, "PROC_UNFAVOURABLE_RATE_CHOSEN", "Costlier rate chosen",
                f"Committee recommended {'the lower credit rate' if is_credit else 'the costlier rate'} "
                f"({inr(c.recommended_rate)}) instead of {inr(better)}.", 1.0,
                {"related": related(("committee_decisions", c.decision_id), ("estimate_items", c.estimate_item_id))}))
    return out


def detect_committee_rules(ds: Dataset, cfg: dict) -> list[Signal]:
    out: list[Signal] = []
    off = ds.officials.set_index("id")["designation"]
    mem = ds.committee_members.copy()
    mem["designation"] = mem["official_id"].map(off)
    tc = ds.committee_meetings[ds.committee_meetings["committee_type"] == "TC_CUM_EC"]["id"]
    for mid in tc:
        m = mem[mem["meeting_id"] == mid]
        missing = []
        for post in ("Joint Secretary (Finance)", "Joint Secretary (Law)"):
            rows = m[m["designation"] == post]
            if rows.empty or not rows["signed"].all():
                missing.append(post)
        if not missing:
            continue
        for dec in ds.committee_decisions[ds.committee_decisions["meeting_id"] == mid].itertuples():
            out.append(Signal("committee_decisions", dec.id, "PROC_MISSING_SIGNATURES", "Minutes not signed",
                f"TC-cum-EC recommendation not signed by the {' and '.join(missing)}.", 1.0,
                {"related": related(("committee_meetings", mid))}))
    return out


def detect_group_procurement(ds: Dataset, cfg: dict) -> list[Signal]:
    """Tender splitting and bid rotation: patterns visible only across several tenders."""
    t = cfg["thresholds"]
    out: list[Signal] = []
    lim = t["open_tender_limit"]
    w = ds.works.merge(ds.tenders[["id", "work_id", "notice_date"]].rename(columns={"id": "tender_id"}), left_on="id", right_on="work_id")
    w = w.merge(ds.sanction_orders[["tender_id", "contractor_id"]], on="tender_id", how="left")
    w = w[(w["estimated_cost"] >= t["split_tender_low_pct"] * lim) & (w["estimated_cost"] < lim)]
    for (pid, cid), g in w.dropna(subset=["contractor_id"]).groupby(["project_id", "contractor_id"]):
        g = g.sort_values("notice_date")
        dates, ids, tids = list(g["notice_date"]), list(g["id"]), list(g["tender_id"])
        for i in range(len(ids)):
            members = [j for j in range(i, len(ids)) if (dates[j] - dates[i]).days <= t["split_tender_window_days"]]
            if len(members) >= 3:
                for j in members:
                    out.append(Signal("works", ids[j], "PROC_TENDER_SPLITTING", "Work split under the open-tender limit",
                        f"{len(members)} works of one project, each just under the {inr(lim)} open-tender limit, "
                        f"tendered within {t['split_tender_window_days']} days to the same contractor.", 1.0,
                        {"related": related(("works", [ids[k] for k in members if k != j]), ("tenders", [tids[k] for k in members]))}))
                break
    # bid rotation: the same set of bidders appears on many tenders and the winner keeps changing
    groups: dict[frozenset, list] = defaultdict(list)
    for tid, g in ds.bids.groupby("tender_id"):
        if len(g) >= 3:
            groups[frozenset(g["contractor_id"])].append(tid)
    for members, tids in groups.items():
        if len(tids) < t["rotation_min_tenders"]:
            continue
        b = ds.bids[ds.bids["tender_id"].isin(tids)]
        winners = b[b["rank"] == 1]["contractor_id"].nunique()
        spread = b.groupby("tender_id")["quoted_basic_amount"].agg(lambda s: s.max() / s.min() - 1).max()
        if winners >= 2 and spread <= t["rotation_spread_pct"]:
            for tid in tids:
                out.append(Signal("tenders", tid, "PROC_BID_ROTATION", "Possible bid rotation",
                    f"The same {len(members)} contractors bid together on {len(tids)} tenders; the lowest bidder rotates "
                    f"({winners} different winners) and bids are within {spread:.1%} of each other.", 1.0,
                    {"related": related(("contractors", sorted(members)), ("tenders", [x for x in tids if x != tid]))}))
    return out
