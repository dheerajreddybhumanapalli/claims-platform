"""Structured assessment contracts and ports.

The system is a two-stage pipeline:

1. **MLLM assessment** — a multimodal model reads every submitted photo or PDF and
   returns a :class:`DamageAssessment` (damaged parts, severity, confidence, repair-cost
   range).
2. **LLM adjudication** — a text model reconciles that assessment with the adjuster's
   notes, flags contradictions as fraud signals, and returns a :class:`ClaimDecision`.

Both stages are Pydantic models with ``extra="forbid"``. The same models generate the
JSON Schema handed to Amazon Bedrock tool use, and validate the tool payload that comes
back, so a malformed model response can never reach the database.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator


class Severity(StrEnum):
    none = "none"
    minor = "minor"
    moderate = "moderate"
    severe = "severe"


class FraudRisk(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class Recommendation(StrEnum):
    approve = "approve"
    review = "review"
    escalate = "escalate"


class FraudCode(StrEnum):
    notes_understate_damage = "notes_understate_damage"
    notes_overstate_damage = "notes_overstate_damage"
    undocumented_damage = "undocumented_damage"
    loss_type_mismatch = "loss_type_mismatch"
    cost_outlier = "cost_outlier"
    no_evidence = "no_evidence"
    prior_claim_language = "prior_claim_language"
    missing_adjuster_notes = "missing_adjuster_notes"


SEVERITY_RANK = {severity.value: index for index, severity in enumerate(Severity)}
RISK_BY_SEVERITY = {"none": 0.0, "minor": 0.25, "moderate": 0.5, "severe": 1.0}
_FRAUD_RANK = {FraudRisk.low: 0, FraudRisk.medium: 1, FraudRisk.high: 2}


@dataclass(frozen=True)
class DocumentPayload:
    """One submitted file, ready to be sent to the multimodal model."""

    filename: str
    content_type: str
    data: bytes


class DamagedPart(BaseModel):
    """One damaged component reported by the MLLM."""

    model_config = ConfigDict(extra="forbid")

    part: str = Field(min_length=1, max_length=120, description="Component, e.g. 'roof'.")
    damage_type: str = Field(
        default="damage", max_length=120, description="Observed damage, e.g. 'hail impact'."
    )
    severity: Severity
    confidence: float = Field(ge=0.0, le=1.0)
    description: str = Field(default="", max_length=600)
    repair_cost_low: float = Field(ge=0.0, description="Low end of the repair estimate, USD.")
    repair_cost_high: float = Field(ge=0.0, description="High end of the repair estimate, USD.")

    @model_validator(mode="after")
    def _check_cost_range(self) -> DamagedPart:
        if self.repair_cost_high < self.repair_cost_low:
            raise ValueError("repair_cost_high must be >= repair_cost_low")
        return self


class DamageAssessment(BaseModel):
    """Stage 1 structured output: what the MLLM found in the evidence."""

    model_config = ConfigDict(extra="forbid")

    damaged_parts: list[DamagedPart] = Field(
        default_factory=list,
        description="Empty when the submitted evidence shows no damage.",
    )
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence in the overall assessment.")
    evidence: str = Field(default="", max_length=2000, description="What supports the findings.")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def overall_severity(self) -> Severity:
        if not self.damaged_parts:
            return Severity.none
        return max((part.severity for part in self.damaged_parts), key=SEVERITY_RANK.__getitem__)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_repair_cost_low(self) -> float:
        return round(sum(part.repair_cost_low for part in self.damaged_parts), 2)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_repair_cost_high(self) -> float:
        return round(sum(part.repair_cost_high for part in self.damaged_parts), 2)


class FraudSignal(BaseModel):
    """One contradiction or risk indicator found while cross-checking the notes."""

    model_config = ConfigDict(extra="forbid")

    code: FraudCode
    risk: FraudRisk
    detail: str = Field(default="", max_length=600)


class ClaimDecision(BaseModel):
    """Stage 2 structured output: the adjudicated claim."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=2000)
    reviewer_report: str = Field(min_length=1, max_length=4000)
    fraud_signals: list[FraudSignal] = Field(default_factory=list)
    fraud_risk: FraudRisk
    recommendation: Recommendation
    confidence: float = Field(ge=0.0, le=1.0)


@runtime_checkable
class DamageAssessor(Protocol):
    """Stage 1 port: evidence in, structured damage assessment out."""

    model: str

    def assess(self, claim, documents: list[DocumentPayload]) -> DamageAssessment:
        """Assess every submitted document for ``claim``."""
        ...


@runtime_checkable
class ClaimAdjudicator(Protocol):
    """Stage 2 port: assessment + adjuster notes in, structured decision out."""

    model: str

    def adjudicate(self, claim, assessment: DamageAssessment) -> ClaimDecision:
        """Reconcile the assessment with the claim's adjuster notes."""
        ...


def money(value: float) -> str:
    """Format a USD amount for human-readable summaries."""
    return f"${value:,.0f}"


def highest_fraud_risk(signals: list[FraudSignal]) -> FraudRisk:
    """Return the worst risk across ``signals`` (``low`` when there are none)."""
    if not signals:
        return FraudRisk.low
    return max((signal.risk for signal in signals), key=_FRAUD_RANK.__getitem__)
