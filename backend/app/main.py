"""Ledger Lens API. Run:  uvicorn app.main:app --port 8000   (OpenAPI docs at /docs)."""
from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .config import CORS_ORIGINS, LABELS_DIR
from .db import AuditLog, EngineRun, Flag, FlagReason, ReviewComment, make_session_factory, utcnow
from .services.engine.pipeline import run_engine

app = FastAPI(title="Ledger Lens API", version="0.1.0",
              description="Explainable screening of public-works finance records. Flags are risk indicators for "
                          "human review, not proof of wrongdoing. All data is synthetic.")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
SessionLocal = make_session_factory()

TRANSITIONS = {
    "open": {"in_review", "escalated", "closed_valid", "closed_false_positive"},
    "in_review": {"escalated", "closed_valid", "closed_false_positive"},
    "escalated": {"in_review", "closed_valid", "closed_false_positive"},
    "closed_valid": {"open"},
    "closed_false_positive": {"open"},
}


def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


def get_or_404(s: Session, flag_id: int) -> Flag:
    f = s.get(Flag, flag_id)
    if f is None:
        raise HTTPException(404, "Flag not found")
    return f


def flag_dict(f: Flag, full: bool = False) -> dict:
    out = {"id": f.id, "entity_type": f.entity_type, "entity_id": f.entity_id, "entity_label": f.entity_label,
           "risk_score": f.risk_score, "risk_band": f.risk_band, "status": f.status, "assigned_to": f.assigned_to,
           "family": f.family, "top_reason": f.reasons[0].title if f.reasons else None,
           "rule_codes": [r.rule_code for r in f.reasons], "updated_at": f.updated_at.isoformat()}
    if full:
        out["explanation"] = f.explanation
        out["reasons"] = [{"rule_code": r.rule_code, "title": r.title, "description": r.description, "weight": r.weight,
                           "severity": r.severity, "contribution": r.contribution, "evidence": r.evidence_json}
                          for r in f.reasons]
        out["comments"] = [{"author": c.author, "comment": c.comment, "created_at": c.created_at.isoformat()}
                           for c in sorted(f.comments, key=lambda c: c.created_at)]
    return out


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/engine/run")
def engine_run(s: Session = Depends(db)):
    res = run_engine(s)
    s.add(AuditLog(actor="api", action="engine_run", entity_type="engine_runs", entity_id=res.run_id or 0,
                   after_json={"flags": len(res.flags), "created": res.created, "updated": res.updated}))
    s.commit()
    bands: dict[str, int] = {}
    for f in res.flags:
        bands[f["risk_band"]] = bands.get(f["risk_band"], 0) + 1
    return {"run_id": res.run_id, "records_scanned": res.records_scanned, "signals": len(res.signals),
            "flags": len(res.flags), "by_band": bands, "created": res.created, "updated": res.updated,
            "duration_s": res.duration_s, "timings": res.timings}


@app.get("/api/engine/runs")
def engine_runs(s: Session = Depends(db), limit: int = 10):
    runs = s.scalars(select(EngineRun).order_by(EngineRun.id.desc()).limit(limit)).all()
    return [{"id": r.id, "started_at": r.started_at.isoformat(), "records_scanned": r.records_scanned,
             "signals": r.signals_found, "created": r.flags_created, "updated": r.flags_updated,
             "duration_s": r.duration_s, "model_version": r.model_version} for r in runs]


@app.get("/api/flags")
def list_flags(s: Session = Depends(db), band: str | None = None, status: str | None = None,
               entity_type: str | None = None, family: str | None = None, rule_code: str | None = None,
               assigned_to: str | None = None, q: str | None = None,
               limit: int = Query(50, le=500), offset: int = 0):
    stmt = select(Flag).options(selectinload(Flag.reasons))
    if band:
        stmt = stmt.where(Flag.risk_band == band)
    if status:
        stmt = stmt.where(Flag.status == status)
    if entity_type:
        stmt = stmt.where(Flag.entity_type == entity_type)
    if family:
        stmt = stmt.where(Flag.family == family.upper())
    if assigned_to:
        stmt = stmt.where(Flag.assigned_to == assigned_to)
    if rule_code:
        stmt = stmt.where(Flag.reasons.any(FlagReason.rule_code == rule_code))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Flag.entity_label.ilike(like), Flag.explanation.ilike(like)))
    total = s.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = s.scalars(stmt.order_by(Flag.risk_score.desc(), Flag.id).limit(limit).offset(offset)).all()
    return {"total": total, "limit": limit, "offset": offset, "items": [flag_dict(f) for f in rows]}


@app.get("/api/flags/{flag_id}")
def get_flag(flag_id: int, s: Session = Depends(db)):
    f = s.get(Flag, flag_id)
    if not f:
        raise HTTPException(404, "Flag not found")
    out = flag_dict(f, full=True)
    out["history"] = [{"actor": a.actor, "action": a.action, "before": a.before_json, "after": a.after_json,
                       "timestamp": a.timestamp.isoformat()} for a in s.scalars(
        select(AuditLog).where(AuditLog.entity_type == "flags", AuditLog.entity_id == flag_id).order_by(AuditLog.id))]
    return out


class AssignIn(BaseModel):
    assignee: str = Field(min_length=2, max_length=120)
    actor: str = "reviewer"


class CommentIn(BaseModel):
    comment: str = Field(min_length=3, max_length=2000)
    author: str = "reviewer"


class StatusIn(BaseModel):
    status: str
    note: str | None = None
    actor: str = "reviewer"


@app.post("/api/flags/{flag_id}/assign")
def assign(flag_id: int, body: AssignIn, s: Session = Depends(db)):
    f = get_or_404(s, flag_id)
    before = {"assigned_to": f.assigned_to, "status": f.status}
    f.assigned_to = body.assignee
    if f.status == "open":
        f.status = "in_review"
    s.add(AuditLog(actor=body.actor, action="assign", entity_type="flags", entity_id=f.id, before_json=before,
                   after_json={"assigned_to": f.assigned_to, "status": f.status}))
    s.commit()
    return flag_dict(f, full=True)


@app.post("/api/flags/{flag_id}/comments")
def comment(flag_id: int, body: CommentIn, s: Session = Depends(db)):
    f = get_or_404(s, flag_id)
    s.add(ReviewComment(flag=f, author=body.author, comment=body.comment))
    s.add(AuditLog(actor=body.author, action="comment", entity_type="flags", entity_id=f.id, after_json={"comment": body.comment}))
    s.commit()
    return flag_dict(f, full=True)


@app.post("/api/flags/{flag_id}/status")
def set_status(flag_id: int, body: StatusIn, s: Session = Depends(db)):
    f = get_or_404(s, flag_id)
    if body.status not in TRANSITIONS.get(f.status, set()):
        raise HTTPException(409, f"Cannot move a flag from '{f.status}' to '{body.status}'.")
    if body.status.startswith("closed") and (not body.note or len(body.note.strip()) < 10):
        raise HTTPException(422, "Closing a flag needs a note of at least 10 characters.")
    if body.status.startswith("closed") and not f.assigned_to:
        raise HTTPException(409, "Assign the flag to an official before closing it.")
    before = {"status": f.status}
    f.status = body.status
    f.updated_at = utcnow()
    if body.note:
        s.add(ReviewComment(flag=f, author=body.actor, comment=body.note))
    s.add(AuditLog(actor=body.actor, action="status", entity_type="flags", entity_id=f.id, before_json=before,
                   after_json={"status": f.status, "note": body.note}))
    s.commit()
    return flag_dict(f, full=True)


@app.get("/api/stats")
def stats(s: Session = Depends(db)):
    def counts(col):
        return {k: v for k, v in s.execute(select(col, func.count()).group_by(col)).all()}
    codes = s.execute(select(FlagReason.rule_code, func.count()).where(FlagReason.contribution > 0)
                      .group_by(FlagReason.rule_code).order_by(func.count().desc())).all()
    return {"flags": s.scalar(select(func.count(Flag.id))), "by_band": counts(Flag.risk_band),
            "by_status": counts(Flag.status), "by_family": counts(Flag.family),
            "by_entity_type": counts(Flag.entity_type), "by_rule_code": dict(codes)}


@lru_cache(maxsize=1)
def _metrics() -> dict:
    from .services.engine.evaluate import evaluate, load_labels
    res = run_engine(None)
    gt, hn = load_labels(LABELS_DIR)
    return evaluate(res.signals, res.flags, gt, hn)


@app.get("/api/metrics")
def metrics():
    """Engine quality against the synthetic dataset's answer key (computed once per server start)."""
    return _metrics()
