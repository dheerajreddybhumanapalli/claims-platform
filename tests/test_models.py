from sqlalchemy import create_engine, select

from claims.db import Base, make_session_factory
from claims.models import Claim, ClaimImage, ClaimSummary, DamageFinding


def _session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return make_session_factory(engine)


def test_claim_roundtrip_with_children():
    Session_ = _session()
    with Session_() as s:
        c = Claim(
            claim_number="CLM-1",
            claimant_name="A",
            policy_number="P-1",
            loss_type="hail",
            incident_date="2026-01-05",
        )
        c.images.append(ClaimImage(storage_key="k1", filename="a.jpg", content_type="image/jpeg"))
        c.findings.append(
            DamageFinding(
                part="roof",
                damage_type="hail impact",
                confidence=0.9,
                severity="severe",
                repair_cost_low=650,
                repair_cost_high=3200,
            )
        )
        c.summary = ClaimSummary(
            summary_text="s",
            reviewer_report="r",
            fraud_risk="low",
            recommendation="approve",
            confidence=0.9,
            fraud_signals=[],
            model="m",
        )
        s.add(c)
        s.commit()
        cid = c.id

    with Session_() as s:
        got = s.execute(select(Claim).where(Claim.id == cid)).scalar_one()
        assert got.claim_number == "CLM-1"
        assert got.status == "received"
        assert got.fraud_risk is None
        assert len(got.images) == 1
        assert got.findings[0].part == "roof"
        assert got.summary is not None
        assert got.summary.fraud_risk == "low"
        assert got.summary.model == "m"


def test_claim_to_dict_includes_assessment_fields():
    claim = Claim(
        claim_number="CLM-2",
        claimant_name="A",
        policy_number="P",
        loss_type="water",
        incident_date="2026-01-06",
    )
    claim.assessment_confidence = 0.8
    claim.estimated_cost_low = 100.0
    claim.estimated_cost_high = 200.0
    claim.fraud_risk = "medium"

    payload = claim.to_dict()
    assert payload["assessment_confidence"] == 0.8
    assert payload["estimated_cost_low"] == 100.0
    assert payload["fraud_risk"] == "medium"
