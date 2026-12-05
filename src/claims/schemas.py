"""Pydantic response schemas."""

from pydantic import BaseModel, ConfigDict


class ClaimImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    content_type: str
    storage_key: str
    width: int | None = None
    height: int | None = None


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    part: str
    damage_type: str
    severity: str
    confidence: float
    description: str
    repair_cost_low: float
    repair_cost_high: float
    model: str


class SummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    summary_text: str
    reviewer_report: str
    fraud_risk: str
    recommendation: str
    confidence: float
    fraud_signals: list[dict] = []
    model: str


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    claim_number: str
    claimant_name: str
    policy_number: str
    loss_type: str
    incident_date: str
    adjuster_notes: str = ""
    status: str
    risk_score: float | None = None
    assessment_confidence: float | None = None
    estimated_cost_low: float | None = None
    estimated_cost_high: float | None = None
    fraud_risk: str | None = None
    images: list[ClaimImageOut] = []


class ClaimDetail(ClaimOut):
    findings: list[FindingOut] = []
    summary: SummaryOut | None = None


class ClaimList(BaseModel):
    items: list[ClaimOut]
    total: int
