"""Turn signals into one risk score per record, with the share each reason contributed."""
from __future__ import annotations

import math
from collections import defaultdict

from .signals import Signal


def band_for(score: int, bands: dict) -> str:
    if score >= bands["critical"]:
        return "critical"
    if score >= bands["high"]:
        return "high"
    if score >= bands["medium"]:
        return "medium"
    return "low"


def score_signals(signals: list[Signal], cfg: dict) -> list[dict]:
    """Group by record; raw = sum(weight x severity) over distinct rule codes;
    score = round(100 x (1 - exp(-raw / scale))), saturating so many weak signals never mean certainty."""
    sc = cfg["scoring"]
    weights = cfg["weights"]
    grouped: dict[tuple[str, int], dict[str, Signal]] = defaultdict(dict)
    for s in signals:
        key = (s.entity_type, int(s.entity_id))
        best = grouped[key].get(s.rule_code)
        if best is None or s.severity > best.severity:      # one reason per rule code: keep the strongest
            grouped[key][s.rule_code] = s
    group_of = {code: g for g, codes in (sc.get("correlated_groups") or {}).items() for code in codes}
    out = []
    for (etype, eid), by_code in grouped.items():
        parts = [(s, weights.get(s.rule_code, 20) * s.severity) for s in by_code.values()]
        # correlated signals: keep full points only for the strongest member of each group
        best_in_group: dict[str, float] = {}
        for s, p in parts:
            g = group_of.get(s.rule_code)
            if g:
                best_in_group[g] = max(best_in_group.get(g, 0.0), p)
        kept, used = [], set()
        for s, p in sorted(parts, key=lambda x: -x[1]):
            g = group_of.get(s.rule_code)
            if g and (g in used or p < best_in_group[g]):
                kept.append((s, 0.0))          # still shown as evidence, adds no points
                continue
            if g:
                used.add(g)
            kept.append((s, p))
        parts = kept
        raw = sum(p for _, p in parts)
        # capped at 99: a score of 100 would read as certainty, which an indicator never is
        score = min(99, round(100 * (1 - math.exp(-raw / sc["scale"]))))
        reasons = [{
            "rule_code": s.rule_code, "title": s.title, "description": s.description, "family": s.family,
            "weight": weights.get(s.rule_code, 20), "severity": round(s.severity, 3),
            "points": round(p, 2), "contribution": round(p / raw, 4) if raw else 0.0, "evidence": s.evidence,
        } for s, p in sorted(parts, key=lambda x: -x[1])]
        out.append({"entity_type": etype, "entity_id": eid, "raw": round(raw, 2), "risk_score": int(score),
                    "risk_band": band_for(int(score), sc["bands"]), "reasons": reasons,
                    "flagged": score >= sc["flag_threshold"]})
    out.sort(key=lambda f: (-f["risk_score"], f["entity_type"], f["entity_id"]))
    return out
