"""Claim REST endpoints."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select

from ...models import Claim, ClaimImage, ProcessingJob
from ...schemas import ClaimDetail, ClaimList, ClaimOut, ReviewRequest
from ..deps import get_container

router = APIRouter(prefix="/claims", tags=["claims"])


def _now() -> datetime:
    return datetime.now(UTC)


@router.post("", response_model=ClaimOut, status_code=201)
async def create_claim(
    claim_number: str = Form(...),
    claimant_name: str = Form(...),
    policy_number: str = Form(...),
    loss_type: str = Form(...),
    incident_date: str = Form(...),
    adjuster_notes: str = Form(""),
    images: list[UploadFile] = File(default=[]),
    c=Depends(get_container),
):
    """Create a claim and store its images. Returns 409 on duplicate claim number."""
    factory, store = c["session_factory"], c["store"]
    with factory() as s:
        exists = s.execute(select(Claim).where(Claim.claim_number == claim_number)).first()
        if exists:
            raise HTTPException(status_code=409, detail="claim_number already exists")

        claim = Claim(
            claim_number=claim_number,
            claimant_name=claimant_name,
            policy_number=policy_number,
            loss_type=loss_type,
            incident_date=incident_date,
            adjuster_notes=adjuster_notes,
        )
        s.add(claim)
        s.commit()
        cid = claim.id

        for i, up in enumerate(images):
            data = await up.read()
            key = f"claims/{cid}/{i}_{uuid.uuid4().hex[:8]}_{up.filename}"
            store.put(key, data, content_type=up.content_type or "image/jpeg")
            s.add(
                ClaimImage(
                    claim_id=cid,
                    storage_key=key,
                    filename=up.filename or f"{i}.jpg",
                    content_type=up.content_type or "image/jpeg",
                )
            )
        s.commit()
        s.refresh(claim)
        # Build the response inside the session: `images` is a lazy relationship and
        # would raise DetachedInstanceError if serialized after the session closes.
        return ClaimOut.model_validate(claim)


@router.get("", response_model=ClaimList)
def list_claims(status: str | None = None, c=Depends(get_container)):
    with c["session_factory"]() as s:
        stmt = select(Claim).order_by(Claim.created_at.desc())
        if status:
            stmt = stmt.where(Claim.status == status)
        rows = s.execute(stmt).scalars().all()
        return ClaimList(items=[ClaimOut.model_validate(r) for r in rows], total=len(rows))


@router.get("/{claim_id}", response_model=ClaimDetail)
def get_claim(claim_id: str, c=Depends(get_container)):
    with c["session_factory"]() as s:
        claim = s.get(Claim, claim_id)
        if claim is None:
            raise HTTPException(status_code=404, detail="claim not found")
        return ClaimDetail.model_validate(claim)


@router.get("/{claim_id}/images/{image_id}")
def get_claim_image(claim_id: str, image_id: str, c=Depends(get_container)):
    """Stream a claim image back to the client."""
    from fastapi.responses import Response

    with c["session_factory"]() as s:
        img = s.get(ClaimImage, image_id)
        if img is None or img.claim_id != claim_id:
            raise HTTPException(status_code=404, detail="image not found")
        data = c["store"].get(img.storage_key)
        return Response(content=data, media_type=img.content_type or "image/jpeg")


@router.post("/{claim_id}/process", status_code=202)
def process_claim(claim_id: str, c=Depends(get_container)):
    """Queue the claim for assessment. Returns 202 with the execution id."""
    with c["session_factory"]() as s:
        if s.get(Claim, claim_id) is None:
            raise HTTPException(status_code=404, detail="claim not found")
    execution = c["workflow"].start(claim_id)
    return {"accepted": True, "execution": execution}


@router.post("/{claim_id}/review", response_model=ClaimDetail)
def review_claim(claim_id: str, payload: ReviewRequest, c=Depends(get_container)):
    """Record a human adjuster's decision on a claim that was routed for review."""
    status_by_decision = {"approve": "approved", "deny": "denied", "escalate": "escalated"}
    with c["session_factory"]() as s:
        claim = s.get(Claim, claim_id)
        if claim is None:
            raise HTTPException(status_code=404, detail="claim not found")
        if claim.status not in {"needs_review", "assessed"}:
            raise HTTPException(
                status_code=409,
                detail=f"claim status {claim.status!r} cannot be reviewed",
            )
        claim.status = status_by_decision[payload.decision]
        claim.reviewed_by = payload.reviewer
        claim.reviewed_at = _now()
        claim.review_notes = payload.notes
        s.commit()
        s.refresh(claim)
        return ClaimDetail.model_validate(claim)


@router.get("/{claim_id}/status")
def claim_status(claim_id: str, c=Depends(get_container)):
    with c["session_factory"]() as s:
        claim = s.get(Claim, claim_id)
        if claim is None:
            raise HTTPException(status_code=404, detail="claim not found")
        job = (
            s.execute(
                select(ProcessingJob)
                .where(ProcessingJob.claim_id == claim_id)
                .order_by(ProcessingJob.created_at.desc())
            )
            .scalars()
            .first()
        )
        return {
            "claim_id": claim_id,
            "status": claim.status,
            "job": None if job is None else {"state": job.state, "error": job.error},
        }
