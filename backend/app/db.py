"""SQLite storage for engine runs, flags, reasons, comments and the audit log (SQLAlchemy 2.x).
The schema uses only portable types, so pointing LL_DB_URL at Postgres is a drop-in swap."""
from __future__ import annotations

import os
from datetime import datetime, timezone

from sqlalchemy import (JSON, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint,
                        create_engine)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from .config import DB_PATH


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class EngineRun(Base):
    __tablename__ = "engine_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    params_json: Mapped[dict] = mapped_column(JSON, default=dict)
    records_scanned: Mapped[int] = mapped_column(Integer, default=0)
    signals_found: Mapped[int] = mapped_column(Integer, default=0)
    flags_created: Mapped[int] = mapped_column(Integer, default=0)
    flags_updated: Mapped[int] = mapped_column(Integer, default=0)
    model_version: Mapped[str] = mapped_column(String(64), default="")
    duration_s: Mapped[float] = mapped_column(Float, default=0.0)


class Flag(Base):
    __tablename__ = "flags"
    __table_args__ = (UniqueConstraint("entity_type", "entity_id", name="uq_flag_entity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(40), index=True)
    entity_id: Mapped[int] = mapped_column(Integer, index=True)
    entity_label: Mapped[str] = mapped_column(String(200), default="")
    risk_score: Mapped[int] = mapped_column(Integer, index=True)
    risk_band: Mapped[str] = mapped_column(String(10), index=True)
    status: Mapped[str] = mapped_column(String(30), default="open", index=True)
    assigned_to: Mapped[str | None] = mapped_column(String(120))
    explanation: Mapped[str] = mapped_column(Text, default="")
    family: Mapped[str] = mapped_column(String(20), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    engine_run_id: Mapped[int | None] = mapped_column(ForeignKey("engine_runs.id"))
    reasons: Mapped[list["FlagReason"]] = relationship(back_populates="flag", cascade="all, delete-orphan",
                                                       order_by="FlagReason.contribution.desc()")
    comments: Mapped[list["ReviewComment"]] = relationship(back_populates="flag", cascade="all, delete-orphan")


class FlagReason(Base):
    __tablename__ = "flag_reasons"
    id: Mapped[int] = mapped_column(primary_key=True)
    flag_id: Mapped[int] = mapped_column(ForeignKey("flags.id"), index=True)
    rule_code: Mapped[str] = mapped_column(String(60), index=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    weight: Mapped[float] = mapped_column(Float)
    severity: Mapped[float] = mapped_column(Float)
    contribution: Mapped[float] = mapped_column(Float)
    evidence_json: Mapped[dict] = mapped_column(JSON, default=dict)
    flag: Mapped[Flag] = relationship(back_populates="reasons")


class ReviewComment(Base):
    __tablename__ = "review_comments"
    id: Mapped[int] = mapped_column(primary_key=True)
    flag_id: Mapped[int] = mapped_column(ForeignKey("flags.id"), index=True)
    author: Mapped[str] = mapped_column(String(120))
    comment: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    flag: Mapped[Flag] = relationship(back_populates="comments")


class AuditLog(Base):
    """Append-only: rows are only ever inserted."""
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int] = mapped_column(Integer)
    before_json: Mapped[dict | None] = mapped_column(JSON)
    after_json: Mapped[dict | None] = mapped_column(JSON)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


def make_engine(url: str | None = None):
    url = url or os.environ.get("LL_DB_URL") or f"sqlite:///{DB_PATH}"
    eng = create_engine(url, future=True)
    Base.metadata.create_all(eng)
    return eng


def make_session_factory(url: str | None = None):
    return sessionmaker(bind=make_engine(url), expire_on_commit=False, future=True)
