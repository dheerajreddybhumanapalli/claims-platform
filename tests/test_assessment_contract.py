import pytest
from pydantic import ValidationError

from claims.assessment.base import (
    ClaimDecision,
    DamageAssessment,
    DamagedPart,
    FraudCode,
    FraudRisk,
    FraudSignal,
    Recommendation,
    Severity,
    highest_fraud_risk,
    money,
)


def _part(**overrides):
    values = {
        "part": "roof",
        "damage_type": "hail impact",
        "severity": Severity.moderate,
        "confidence": 0.9,
        "description": "Dented shingles.",
        "repair_cost_low": 650.0,
        "repair_cost_high": 3200.0,
    }
    values.update(overrides)
    return DamagedPart(**values)


def test_assessment_rolls_up_severity_and_cost():
    assessment = DamageAssessment(
        damaged_parts=[
            _part(),
            _part(
                part="gutters", severity=Severity.minor, repair_cost_low=180, repair_cost_high=650
            ),
        ],
        confidence=0.88,
        evidence="Two elevations photographed.",
    )
    assert assessment.overall_severity is Severity.moderate
    assert assessment.total_repair_cost_low == 830.0
    assert assessment.total_repair_cost_high == 3850.0
    dumped = assessment.model_dump()
    assert dumped["overall_severity"] == "moderate"
    assert dumped["total_repair_cost_low"] == 830.0


def test_empty_assessment_is_none_severity():
    assessment = DamageAssessment(damaged_parts=[], confidence=0.5)
    assert assessment.overall_severity is Severity.none
    assert assessment.total_repair_cost_low == 0.0


def test_cost_range_must_be_ordered():
    with pytest.raises(ValidationError, match="repair_cost_high"):
        _part(repair_cost_low=900, repair_cost_high=100)


def test_confidence_is_bounded():
    with pytest.raises(ValidationError):
        DamageAssessment(damaged_parts=[], confidence=1.4)
    with pytest.raises(ValidationError):
        _part(confidence=-0.1)


def test_extra_fields_are_rejected():
    with pytest.raises(ValidationError):
        DamageAssessment(damaged_parts=[], confidence=0.5, bbox={"x1": 0})


def test_tool_schema_excludes_computed_fields():
    schema = DamageAssessment.model_json_schema(mode="validation")
    properties = schema["properties"]
    assert "damaged_parts" in properties
    assert "overall_severity" not in properties
    assert "total_repair_cost_low" not in properties


def test_decision_contract():
    decision = ClaimDecision(
        summary="Claim assessed.",
        reviewer_report="Reviewed one photo.",
        fraud_signals=[
            FraudSignal(
                code=FraudCode.notes_understate_damage,
                risk=FraudRisk.high,
                detail="Notes deny visible damage.",
            )
        ],
        fraud_risk=FraudRisk.high,
        recommendation=Recommendation.escalate,
        confidence=0.8,
    )
    assert highest_fraud_risk(decision.fraud_signals) is FraudRisk.high
    assert decision.model_dump(mode="json")["fraud_signals"][0]["code"] == (
        "notes_understate_damage"
    )


def test_highest_fraud_risk_defaults_to_low():
    assert highest_fraud_risk([]) is FraudRisk.low


def test_money_formats_usd():
    assert money(2755) == "$2,755"
