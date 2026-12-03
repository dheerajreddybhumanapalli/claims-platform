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


class DetectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    label: str
    confidence: float
    severity: str
    bbox: dict
    model: str


class SummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    summary_text: str
    reviewer_report: str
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
    images: list[ClaimImageOut] = []


class ClaimDetail(ClaimOut):
    detections: list[DetectionOut] = []
    summary: SummaryOut | None = None


class ClaimList(BaseModel):
    items: list[ClaimOut]
    total: int
