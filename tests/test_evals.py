from claims.assessment.base import (
    DamageAssessment,
    DamagedPart,
    Severity,
)
from claims.assessment.evals import EvalCase, evaluate


class FixedAssessor:
    model = "fixed-v1"

    def __init__(self, assessment=None, raises=False):
        self.assessment = assessment
        self.raises = raises
        self.calls = 0

    def assess(self, claim, documents):
        self.calls += 1
        if self.raises:
            raise RuntimeError("invalid structured output")
        return self.assessment


def _assessment():
    return DamageAssessment(
        damaged_parts=[
            DamagedPart(
                part="roof",
                severity=Severity.moderate,
                confidence=0.9,
                repair_cost_low=650,
                repair_cost_high=3200,
            )
        ],
        confidence=0.85,
    )


def _case(name="case", severity=Severity.moderate, parts=("roof",), cost=1925):
    return EvalCase(
        name=name,
        claim=object(),
        documents=(),
        expected_severity=severity,
        expected_parts=parts,
        expected_cost_mid=cost,
    )


def test_evaluate_reports_perfect_scores():
    report = evaluate(FixedAssessor(_assessment()), [_case()])
    assert report.cases == 1
    assert report.schema_valid_rate == 1.0
    assert report.severity_accuracy == 1.0
    assert report.mean_part_recall == 1.0
    assert report.mean_cost_error_pct == 0.0


def test_evaluate_counts_misses_and_cost_error():
    report = evaluate(
        FixedAssessor(_assessment()),
        [_case(severity=Severity.severe, parts=("roof", "gutters"), cost=1000)],
    )
    assert report.schema_valid_rate == 1.0
    assert report.severity_accuracy == 0.0
    assert report.mean_part_recall == 0.5
    assert report.mean_cost_error_pct == 0.925


def test_invalid_output_counts_against_schema_validity():
    report = evaluate(FixedAssessor(raises=True), [_case(), _case("two")])
    assert report.schema_valid_rate == 0.0
    assert report.severity_accuracy == 0.0
    assert report.mean_cost_error_pct == 1.0
    assert report.as_dict()["cases"] == 2


def test_evaluate_requires_cases():
    import pytest

    with pytest.raises(ValueError, match="at least one case"):
        evaluate(FixedAssessor(_assessment()), [])
