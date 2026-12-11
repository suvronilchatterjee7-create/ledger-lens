"""Score engine output against the dataset's answer key (labels/ground_truth.csv, labels/hard_negatives.csv).

The answer key is never read by the detectors; it is only used here, after the fact.
Group codes (one label row per group) accept any member listed in related_entity_ids of the same table.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pandas as pd

GROUP_CODES = {"RULE_SPLIT_INVOICE", "RULE_SHARED_BANK", "PROC_TENDER_SPLITTING", "PROC_BID_ROTATION"}


def _key(table: str, i) -> tuple[str, int]:
    return (str(table), int(i))


def load_labels(labels_dir: str | Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    labels_dir = Path(labels_dir)
    return pd.read_csv(labels_dir / "ground_truth.csv"), pd.read_csv(labels_dir / "hard_negatives.csv")


def evaluate(signals: list, flags: list[dict], gt: pd.DataFrame, hn: pd.DataFrame) -> dict:
    """signals: every Signal produced; flags: scored entities that crossed the flag threshold."""
    accepted: dict[str, set] = defaultdict(set)     # code -> entities that count as correct
    rows: dict[str, list[set]] = defaultdict(list)  # code -> one set of acceptable entities per label row
    for r in gt.itertuples():
        ok = {_key(r.entity_type, r.entity_id)}
        if r.anomaly_code in GROUP_CODES and isinstance(r.related_entity_ids, str):
            for part in r.related_entity_ids.split(";"):
                if ":" in part:
                    tbl, i = part.split(":")
                    if tbl == r.entity_type:
                        ok.add(_key(tbl, i))
        rows[r.anomaly_code].append(ok)
        accepted[r.anomaly_code] |= ok
    hard = {_key(r.entity_type, r.entity_id) for r in hn.itertuples()}

    predicted: dict[str, set] = defaultdict(set)
    for s in signals:
        predicted[s.rule_code].add(_key(s.entity_type, s.entity_id))

    per_code = []
    for code in sorted(set(rows) | set(predicted)):
        if code == "ML_ISOLATION_FOREST":
            continue
        pred, acc = predicted.get(code, set()), accepted.get(code, set())
        found = sum(1 for ok in rows.get(code, []) if ok & pred)
        tp = len(pred & acc)
        n_rows = len(rows.get(code, []))
        per_code.append({
            "code": code, "labelled": n_rows, "predicted": len(pred), "found": found,
            "recall": round(found / n_rows, 3) if n_rows else None,
            "precision": round(tp / len(pred), 3) if pred else None,
            "false_positives": len(pred - acc), "hard_negative_hits": len(pred & hard),
        })

    # entity level: did the scored flags (threshold applied) land on labelled records?
    all_acc = set().union(*accepted.values()) if accepted else set()
    flagged = {_key(f["entity_type"], f["entity_id"]) for f in flags}
    label_rows = [ok for v in rows.values() for ok in v]
    found_rows = sum(1 for ok in label_rows if ok & flagged)
    tp = len(flagged & all_acc)
    precision = tp / len(flagged) if flagged else 0.0
    recall = found_rows / len(label_rows) if label_rows else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    band_rank = {"low": 0, "medium": 1, "high": 2, "critical": 3}
    expected = {}
    for r in gt.itertuples():
        k = _key(r.entity_type, r.entity_id)
        expected[k] = max(expected.get(k, "medium"), r.expected_band, key=lambda b: band_rank[b])
    band_hits = [f for f in flags if _key(f["entity_type"], f["entity_id"]) in expected]
    band_match = sum(1 for f in band_hits if f["risk_band"] == expected[_key(f["entity_type"], f["entity_id"])])
    band_at_least = sum(1 for f in band_hits
                        if band_rank[f["risk_band"]] >= band_rank[expected[_key(f["entity_type"], f["entity_id"])]])
    return {
        "overall": {
            "label_rows": len(label_rows), "label_rows_found": found_rows, "flags": len(flagged),
            "flags_on_labelled": tp, "flags_not_labelled": len(flagged - all_acc),
            "precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3),
            "hard_negatives": len(hard), "hard_negatives_flagged": len(flagged & hard),
            "band_exact_match": round(band_match / len(band_hits), 3) if band_hits else None,
            "band_at_least_expected": round(band_at_least / len(band_hits), 3) if band_hits else None,
        },
        "per_code": per_code,
    }
