"""Individual pipeline steps. Each is independently testable and idempotent-ish."""

from io import BytesIO

from PIL import Image

from ..assessment.base import (
    RISK_BY_SEVERITY,
    ClaimDecision,
    DamageAssessment,
    DocumentPayload,
    FraudRisk,
    Recommendation,
)
from ..models import Claim, ClaimSummary, DamageFinding


def step_assess(session, claim: Claim, store, assessor) -> DamageAssessment:
    """Run the stage-1 MLLM over every submitted document and persist findings.

    Returns the validated assessment so stage 2 can use it without re-reading the
    database. Raises on unreadable evidence so the caller can mark the claim failed.
    """
    documents: list[DocumentPayload] = []
    for image_row in list(claim.images):
        raw = store.get(image_row.storage_key)
        _validate_evidence(image_row, raw)
        documents.append(
            DocumentPayload(
                filename=image_row.filename,
                content_type=image_row.content_type,
                data=raw,
            )
        )

    assessment = assessor.assess(claim, documents)

    # A retried execution must not duplicate findings from the previous attempt.
    session.query(DamageFinding).filter(DamageFinding.claim_id == claim.id).delete()
    for part in assessment.damaged_parts:
        session.add(
            DamageFinding(
                claim_id=claim.id,
                part=part.part,
                damage_type=part.damage_type,
                severity=part.severity.value,
                confidence=part.confidence,
                description=part.description,
                repair_cost_low=part.repair_cost_low,
                repair_cost_high=part.repair_cost_high,
                model=assessor.model,
            )
        )

    claim.assessment_confidence = assessment.confidence
    claim.estimated_cost_low = assessment.total_repair_cost_low
    claim.estimated_cost_high = assessment.total_repair_cost_high
    claim.risk_score = RISK_BY_SEVERITY[assessment.overall_severity.value]
    session.commit()
    return assessment


def step_adjudicate(
    session,
    claim: Claim,
    assessment: DamageAssessment,
    adjudicator,
    review_confidence: float = 0.75,
) -> ClaimDecision:
    """Run the stage-2 LLM, persist the decision, and route the claim.

    A claim is auto-approved only when the model recommends approval, its decision
    confidence clears ``review_confidence`` and fraud risk is not high. Everything
    else is parked in ``needs_review`` for a human adjuster.
    """
    decision = adjudicator.adjudicate(claim, assessment)

    summary = session.query(ClaimSummary).filter(ClaimSummary.claim_id == claim.id).one_or_none()
    if summary is None:
        summary = ClaimSummary(claim_id=claim.id)
        session.add(summary)
    summary.summary_text = decision.summary
    summary.reviewer_report = decision.reviewer_report
    summary.fraud_risk = decision.fraud_risk.value
    summary.recommendation = decision.recommendation.value
    summary.confidence = decision.confidence
    summary.fraud_signals = [signal.model_dump(mode="json") for signal in decision.fraud_signals]
    summary.model = adjudicator.model

    needs_review = (
        decision.recommendation is not Recommendation.approve
        or decision.fraud_risk is FraudRisk.high
        or decision.confidence < review_confidence
    )
    claim.fraud_risk = decision.fraud_risk.value
    claim.status = "needs_review" if needs_review else "assessed"
    session.commit()
    return decision


def _validate_evidence(image_row, raw: bytes) -> None:
    """Reject unreadable or unsupported evidence before spending a model call."""
    content_type = (image_row.content_type or "").split(";")[0].strip().lower()
    if content_type.startswith("image/"):
        try:
            with Image.open(BytesIO(raw)) as probe:
                probe.verify()
            with Image.open(BytesIO(raw)) as image:
                image_row.width, image_row.height = image.size
        except Exception as exc:  # noqa: BLE001 - normalize PIL errors
            raise ValueError(f"{image_row.filename}: unreadable image") from exc
        return
    if content_type == "application/pdf":
        if not raw.startswith(b"%PDF"):
            raise ValueError(f"{image_row.filename}: not a PDF")
        return
    raise ValueError(f"{image_row.filename}: unsupported evidence type {content_type!r}")
