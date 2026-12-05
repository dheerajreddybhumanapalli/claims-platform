"""ORM models.

Schema overview::

    claims 1─* claim_images
    claims 1─* damage_findings
    claims 1─1 claim_summaries
    claims 1─* processing_jobs

All primary keys are UUID strings so the same row can be addressed by a Step Functions
execution input, an SQS message body, or a REST path without translation.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _uid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    claim_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    claimant_name: Mapped[str] = mapped_column(String(200))
    policy_number: Mapped[str] = mapped_column(String(64), index=True)
    loss_type: Mapped[str] = mapped_column(String(64))
    incident_date: Mapped[str] = mapped_column(String(10))
    adjuster_notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="received", index=True)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    assessment_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_cost_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_cost_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    fraud_risk: Mapped[str | None] = mapped_column(String(16), nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(200), default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    images: Mapped[list[ClaimImage]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )
    findings: Mapped[list[DamageFinding]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )
    summary: Mapped[ClaimSummary | None] = relationship(
        back_populates="claim", cascade="all, delete-orphan", uselist=False
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "claim_number": self.claim_number,
            "claimant_name": self.claimant_name,
            "policy_number": self.policy_number,
            "loss_type": self.loss_type,
            "incident_date": self.incident_date,
            "adjuster_notes": self.adjuster_notes,
            "status": self.status,
            "risk_score": self.risk_score,
            "assessment_confidence": self.assessment_confidence,
            "estimated_cost_low": self.estimated_cost_low,
            "estimated_cost_high": self.estimated_cost_high,
            "fraud_risk": self.fraud_risk,
            "reviewed_by": self.reviewed_by,
            "reviewed_at": self.reviewed_at,
            "review_notes": self.review_notes,
        }


class ClaimImage(Base):
    __tablename__ = "claim_images"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"), index=True)
    storage_key: Mapped[str] = mapped_column(String(512))
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(128), default="image/jpeg")
    width: Mapped[int | None] = mapped_column(nullable=True)
    height: Mapped[int | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    claim: Mapped[Claim] = relationship(back_populates="images")


class DamageFinding(Base):
    """One damaged part reported by the stage-1 multimodal model."""

    __tablename__ = "damage_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"), index=True)
    part: Mapped[str] = mapped_column(String(120))
    damage_type: Mapped[str] = mapped_column(String(120), default="")
    severity: Mapped[str] = mapped_column(String(32), default="unknown")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    description: Mapped[str] = mapped_column(Text, default="")
    repair_cost_low: Mapped[float] = mapped_column(Float, default=0.0)
    repair_cost_high: Mapped[float] = mapped_column(Float, default=0.0)
    model: Mapped[str] = mapped_column(String(128), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    claim: Mapped[Claim] = relationship(back_populates="findings")


class ClaimSummary(Base):
    __tablename__ = "claim_summaries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"), unique=True, index=True)
    summary_text: Mapped[str] = mapped_column(Text, default="")
    reviewer_report: Mapped[str] = mapped_column(Text, default="")
    fraud_risk: Mapped[str] = mapped_column(String(16), default="low")
    recommendation: Mapped[str] = mapped_column(String(16), default="review")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    fraud_signals: Mapped[list] = mapped_column(JSON, default=list)
    model: Mapped[str] = mapped_column(String(128), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    claim: Mapped[Claim] = relationship(back_populates="summary")


class ProcessingJob(Base):
    """One row per pipeline execution, mirroring a Step Functions execution."""

    __tablename__ = "processing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"), index=True)
    state: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    attempt: Mapped[int] = mapped_column(default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )
