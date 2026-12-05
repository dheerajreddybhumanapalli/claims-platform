from claims.assessment.base import DocumentPayload, FraudCode, FraudRisk, Recommendation
from claims.assessment.offline import OfflineClaimAdjudicator, OfflineDamageAssessor
from claims.models import Claim


def _claim(**overrides):
    values = {
        "claim_number": "CLM-9",
        "claimant_name": "Jane",
        "policy_number": "P-9",
        "loss_type": "hail",
        "incident_date": "2026-02-01",
        "adjuster_notes": "Hail hits across the roof and gutters.",
    }
    values.update(overrides)
    return Claim(**values)


def _documents(count=1):
    return [
        DocumentPayload(filename=f"{i}.jpg", content_type="image/jpeg", data=b"x")
        for i in range(count)
    ]


def test_offline_assessor_is_deterministic_and_structured():
    assessor = OfflineDamageAssessor()
    first = assessor.assess(_claim(), _documents(2))
    second = assessor.assess(_claim(), _documents(2))

    assert first == second
    assert [part.part for part in first.damaged_parts] == ["roof", "gutters", "skylight"]
    assert first.overall_severity.value == "moderate"
    assert first.confidence == 0.88
    assert first.total_repair_cost_low > 0
    assert first.evidence.startswith("Reviewed 2 submitted document")


def test_offline_assessor_without_evidence_is_low_confidence():
    assessment = OfflineDamageAssessor().assess(_claim(), [])
    assert assessment.damaged_parts == []
    assert assessment.overall_severity.value == "none"
    assert assessment.confidence < 0.5


def test_offline_adjudicator_approves_consistent_claim():
    claim = _claim()
    assessment = OfflineDamageAssessor().assess(claim, _documents())
    decision = OfflineClaimAdjudicator().adjudicate(claim, assessment)

    assert decision.fraud_risk is FraudRisk.low
    assert decision.recommendation is Recommendation.approve
    assert decision.fraud_signals == []
    assert "CLM-9" in decision.summary
    assert "$1,010" in decision.summary


def test_offline_adjudicator_flags_understated_notes():
    claim = _claim(adjuster_notes="No damage found, cosmetic only.")
    assessment = OfflineDamageAssessor().assess(claim, _documents())
    decision = OfflineClaimAdjudicator().adjudicate(claim, assessment)

    assert decision.fraud_risk is FraudRisk.high
    assert decision.recommendation is Recommendation.escalate
    assert decision.fraud_signals[0].code is FraudCode.notes_understate_damage


def test_offline_adjudicator_flags_prior_claim_language():
    claim = _claim(adjuster_notes="Similar to the prior claim filed last year.")
    assessment = OfflineDamageAssessor().assess(claim, _documents())
    decision = OfflineClaimAdjudicator().adjudicate(claim, assessment)

    assert decision.fraud_risk is FraudRisk.medium
    assert decision.recommendation is Recommendation.review
    assert any(signal.code is FraudCode.prior_claim_language for signal in decision.fraud_signals)


def test_offline_adjudicator_handles_missing_notes():
    claim = _claim(adjuster_notes="")
    assessment = OfflineDamageAssessor().assess(claim, _documents())
    decision = OfflineClaimAdjudicator().adjudicate(claim, assessment)

    assert decision.fraud_risk is FraudRisk.low
    assert decision.fraud_signals[0].code is FraudCode.missing_adjuster_notes
    assert decision.confidence < 0.75
    assert decision.recommendation is Recommendation.review
