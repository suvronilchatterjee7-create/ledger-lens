"""Engine entry point: load data -> run every detector -> score -> explain -> store.

CLI:  python -m app.services.engine.pipeline [--evaluate] [--no-db] [--data DIR]
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...config import DATA_DIR, EXPLAIN_MODE, LABELS_DIR, load_rules
from ...db import AuditLog, EngineRun, Flag, FlagReason, ReviewComment, make_session_factory, utcnow
from . import anomaly, billing, duplicates, procurement, rules
from .data import Dataset, load_dataset
from .explain import entity_label, explain
from .scoring import score_signals
from .signals import Signal

DETECTORS = [
    duplicates.detect_invoice_duplicates, duplicates.detect_payment_duplicates,
    rules.detect_payment_rules, rules.detect_split_invoices, rules.detect_contractor_rules, rules.detect_budget_rules,
    procurement.detect_tender_rules, procurement.detect_sanction_rules, procurement.detect_rate_rules,
    procurement.detect_committee_rules, procurement.detect_group_procurement,
    billing.detect_bill_rules, billing.detect_quantity_rules, billing.detect_variation_rules,
    anomaly.detect_statistical, anomaly.detect_isolation_forest,
]
CLOSED = {"closed_valid", "closed_false_positive"}


@dataclass
class EngineRunResult:
    run_id: int | None
    records_scanned: int
    signals: list[Signal]
    flags: list[dict]
    timings: dict[str, float] = field(default_factory=dict)
    created: int = 0
    updated: int = 0
    duration_s: float = 0.0


def detect(ds: Dataset, cfg: dict) -> tuple[list[Signal], dict[str, float]]:
    signals, timings = [], {}
    for fn in DETECTORS:
        t0 = time.perf_counter()
        signals += fn(ds, cfg)
        timings[fn.__name__] = round(time.perf_counter() - t0, 3)
    return signals, timings


def run_engine(session: Session | None = None, ds: Dataset | None = None, cfg: dict | None = None,
               data_dir: str | Path | None = None, explain_mode: str | None = None) -> EngineRunResult:
    """Deterministic for the same data and config (random_state fixed in rules.yaml)."""
    t0 = time.perf_counter()
    cfg = cfg or load_rules()
    ds = ds or load_dataset(data_dir or DATA_DIR)
    signals, timings = detect(ds, cfg)
    scored = score_signals(signals, cfg)
    flags = [f for f in scored if f["flagged"]]
    mode = explain_mode or EXPLAIN_MODE
    for f in flags:
        f["entity_label"] = entity_label(ds, f["entity_type"], f["entity_id"])
        f["explanation"] = explain(ds, f, mode)
        f["family"] = f["reasons"][0]["family"]
    result = EngineRunResult(None, ds.record_count(), signals, flags, timings)
    if session is not None:
        _store(session, result, cfg)
    result.duration_s = round(time.perf_counter() - t0, 2)
    if session is not None and result.run_id:
        run = session.get(EngineRun, result.run_id)
        run.duration_s = result.duration_s
        session.commit()
    return result


def _store(session: Session, result: EngineRunResult, cfg: dict) -> None:
    run = EngineRun(params_json={"config_version": cfg.get("version"), "thresholds": cfg["thresholds"],
                                 "weights": cfg["weights"], "scoring": cfg["scoring"]},
                    records_scanned=result.records_scanned, signals_found=len(result.signals),
                    model_version=f"ledger-lens-engine/{cfg.get('version')}")
    session.add(run)
    session.flush()
    existing = {(f.entity_type, f.entity_id): f for f in session.scalars(select(Flag))}
    for fd in result.flags:
        key = (fd["entity_type"], fd["entity_id"])
        old = existing.get(key)
        codes = {r["rule_code"] for r in fd["reasons"]}
        if old is not None and old.status in CLOSED:
            prev = {r.rule_code for r in old.reasons}
            if not codes - prev:
                continue                       # humans closed it and nothing new appeared: leave it closed
            session.add(ReviewComment(flag=old, author="Ledger Lens engine",
                                      comment=f"New evidence detected: {', '.join(sorted(codes - prev))}."))
            session.add(AuditLog(actor="Ledger Lens engine", action="reopen", entity_type="flags", entity_id=old.id,
                                 before_json={"status": old.status}, after_json={"status": "open"}))
            old.status = "open"
        flag = old or Flag(entity_type=fd["entity_type"], entity_id=fd["entity_id"])
        flag.entity_label = fd["entity_label"][:200]
        flag.risk_score, flag.risk_band = fd["risk_score"], fd["risk_band"]
        flag.explanation, flag.family, flag.engine_run_id = fd["explanation"], fd["family"], run.id
        flag.updated_at = utcnow()
        flag.reasons = [FlagReason(rule_code=r["rule_code"], title=r["title"], description=r["description"],
                                   weight=r["weight"], severity=r["severity"], contribution=r["contribution"],
                                   evidence_json=json.loads(json.dumps(r["evidence"], default=str)))
                        for r in fd["reasons"]]
        if old is None:
            session.add(flag)
            result.created += 1
        else:
            result.updated += 1
    run.flags_created, run.flags_updated, run.finished_at = result.created, result.updated, utcnow()
    session.commit()
    result.run_id = run.id


def write_metrics(report: dict, result: EngineRunResult, path: Path) -> None:
    o = report["overall"]
    lines = [
        "# Engine metrics", "",
        "Generated by `python -m app.services.engine.pipeline --evaluate` against the dataset's answer key "
        "(`labels/ground_truth.csv`, `labels/hard_negatives.csv`). The answer key is never read by the detectors.", "",
        f"Run time {result.duration_s} s on {result.records_scanned:,} records; {len(result.signals):,} signals; "
        f"{len(result.flags):,} records flagged (score >= 30).", "",
        "## Overall (flagged records)", "",
        "| Metric | Value |", "|---|---|",
        f"| Labelled irregularities found | {o['label_rows_found']} of {o['label_rows']} |",
        f"| Recall | {o['recall']:.1%} |", f"| Precision | {o['precision']:.1%} |", f"| F1 | {o['f1']:.3f} |",
        f"| Flags on labelled records | {o['flags_on_labelled']} |",
        f"| Flags on unlabelled records | {o['flags_not_labelled']} |",
        f"| Hard negatives flagged (look-alikes that are legitimate) | {o['hard_negatives_flagged']} of {o['hard_negatives']} |",
        f"| Band equals expected band | {o['band_exact_match']:.1%} |",
        f"| Band at least the expected band | {o['band_at_least_expected']:.1%} |", "",
        "## Per rule code (signals, before scoring)", "",
        "| Code | Labelled | Predicted | Found | Recall | Precision | Look-alikes hit |", "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in report["per_code"]:
        rec = "—" if r["recall"] is None else f"{r['recall']:.0%}"
        pre = "—" if r["precision"] is None else f"{r['precision']:.0%}"
        lines.append(f"| `{r['code']}` | {r['labelled']} | {r['predicted']} | {r['found']} | {rec} | {pre} | {r['hard_negative_hits']} |")
    lines += ["", "Group codes (split invoices, shared bank details, tender splitting, bid rotation) have one label row per "
              "group; every member of a found group is counted as correct.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the Ledger Lens detection engine")
    ap.add_argument("--data", default=None, help="folder with the dataset CSVs")
    ap.add_argument("--no-db", action="store_true", help="do not write to the database")
    ap.add_argument("--evaluate", action="store_true", help="score against the answer key and write docs/METRICS.md")
    args = ap.parse_args()
    session = None if args.no_db else make_session_factory()()
    res = run_engine(session, data_dir=args.data)
    bands = {}
    for f in res.flags:
        bands[f["risk_band"]] = bands.get(f["risk_band"], 0) + 1
    print(f"Scanned {res.records_scanned:,} records in {res.duration_s}s: {len(res.signals):,} signals, "
          f"{len(res.flags):,} flagged {bands}. Stored: {res.created} new, {res.updated} updated.")
    if args.evaluate:
        from .evaluate import evaluate, load_labels
        gt, hn = load_labels(LABELS_DIR)
        rep = evaluate(res.signals, res.flags, gt, hn)
        out = Path(__file__).resolve().parents[4] / "docs" / "METRICS.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        write_metrics(rep, res, out)
        print(json.dumps(rep["overall"], indent=2))
        print(f"Wrote {out}")


if __name__ == "__main__":
    main()
