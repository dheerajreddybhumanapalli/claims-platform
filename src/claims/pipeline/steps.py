"""Individual pipeline steps. Each is independently testable and idempotent-ish."""

from io import BytesIO

from PIL import Image

from ..models import Claim, ClaimSummary, DamageDetection

RISK_BY_SEVERITY = {"none": 0.0, "minor": 0.25, "moderate": 0.5, "severe": 1.0}


def step_detect(session, claim: Claim, store, detector) -> int:
    """Run the detector over every image of ``claim``; persist detections.

    Returns the number of detections written. Raises on unreadable image data so
    the caller can mark the claim failed.
    """
    n = 0
    for img_row in list(claim.images):
        raw = store.get(img_row.storage_key)
        image = Image.open(BytesIO(raw)).convert("RGB")
        img_row.width, img_row.height = image.size
        for det in detector.detect(image):
            session.add(
                DamageDetection(
                    claim_id=claim.id,
                    image_id=img_row.id,
                    label=det.label,
                    confidence=det.confidence,
                    severity=det.severity,
                    bbox=det.bbox.as_dict(),
                    model=det.model,
                )
            )
            n += 1
    session.commit()
    return n


def step_summarize(session, claim: Claim, summarizer) -> None:
    """Generate the summary/report and set the claim's risk score."""
    from ..vision.base import overall_severity

    res = summarizer.summarize(claim)
    session.add(
        ClaimSummary(
            claim_id=claim.id,
            summary_text=res.summary_text,
            reviewer_report=res.reviewer_report,
            model=res.model,
        )
    )
    claim.risk_score = RISK_BY_SEVERITY.get(overall_severity(list(claim.detections)), 0.0)
    session.commit()
