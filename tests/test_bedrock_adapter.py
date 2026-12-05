import pytest

from claims.assessment.base import DocumentPayload
from claims.assessment.bedrock import (
    BedrockClaimAdjudicator,
    BedrockDamageAssessor,
    StructuredOutputError,
)
from claims.models import Claim


class FakeClient:
    """Records Converse calls and replays scripted responses."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def converse(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


def _claim(**overrides):
    values = {
        "claim_number": "CLM-7",
        "claimant_name": "Jane",
        "policy_number": "P-7",
        "loss_type": "hail",
        "incident_date": "2026-03-01",
        "adjuster_notes": "Roof hail hits, two windows cracked.",
    }
    values.update(overrides)
    return Claim(**values)


def _tool_response(name, payload, tool_use_id="tu-1"):
    return {
        "output": {
            "message": {
                "role": "assistant",
                "content": [
                    {"toolUse": {"toolUseId": tool_use_id, "name": name, "input": payload}}
                ],
            }
        }
    }


def _assessment_payload():
    return {
        "damaged_parts": [
            {
                "part": "roof",
                "damage_type": "hail impact",
                "severity": "moderate",
                "confidence": 0.91,
                "description": "Dented shingles on the north face.",
                "repair_cost_low": 700,
                "repair_cost_high": 2800,
            }
        ],
        "confidence": 0.9,
        "evidence": "Two photos of the north roof elevation.",
    }


def _decision_payload():
    return {
        "summary": "Claim CLM-7 assessed with moderate roof damage.",
        "reviewer_report": "One photo reviewed; estimate $700-$2,800.",
        "fraud_signals": [],
        "fraud_risk": "low",
        "recommendation": "approve",
        "confidence": 0.87,
    }


def test_assessor_sends_image_and_forces_tool_schema():
    client = FakeClient([_tool_response("submit_damage_assessment", _assessment_payload())])
    assessor = BedrockDamageAssessor(client, model_id="mllm-test", max_tokens=1024)

    assessment = assessor.assess(
        _claim(),
        [DocumentPayload("roof.jpg", "image/jpeg", b"jpeg-bytes")],
    )

    assert assessment.overall_severity.value == "moderate"
    call = client.calls[0]
    assert call["modelId"] == "mllm-test"
    assert call["inferenceConfig"] == {"temperature": 0.0, "maxTokens": 1024}
    assert call["toolConfig"]["toolChoice"] == {"tool": {"name": "submit_damage_assessment"}}
    schema = call["toolConfig"]["tools"][0]["toolSpec"]["inputSchema"]["json"]
    assert "damaged_parts" in schema["properties"]
    content = call["messages"][0]["content"]
    assert content[0]["text"].startswith("Assess claim CLM-7")
    assert content[1]["image"]["format"] == "jpeg"
    assert content[1]["image"]["source"]["bytes"] == b"jpeg-bytes"


def test_assessor_sends_pdf_as_document_block():
    client = FakeClient([_tool_response("submit_damage_assessment", _assessment_payload())])
    assessor = BedrockDamageAssessor(client, model_id="mllm-test")

    assessor.assess(
        _claim(),
        [DocumentPayload("adjuster report (final).pdf", "application/pdf", b"%PDF-1.7 ...")],
    )

    block = client.calls[0]["messages"][0]["content"][1]["document"]
    assert block["format"] == "pdf"
    assert block["name"] == "adjuster report (final).pdf"
    assert block["source"]["bytes"].startswith(b"%PDF")


def test_unsupported_evidence_type_is_rejected_before_the_call():
    client = FakeClient([])
    assessor = BedrockDamageAssessor(client, model_id="mllm-test")

    with pytest.raises(ValueError, match="unsupported evidence type"):
        assessor.assess(_claim(), [DocumentPayload("notes.txt", "text/plain", b"hello")])
    assert client.calls == []


def test_adjudicator_parses_structured_decision():
    client = FakeClient([_tool_response("submit_claim_decision", _decision_payload())])
    adjudicator = BedrockClaimAdjudicator(client, model_id="llm-test")

    decision = adjudicator.adjudicate(
        _claim(),
        _assessment_from(_assessment_payload()),
    )

    assert decision.fraud_risk.value == "low"
    assert decision.recommendation.value == "approve"
    assert decision.confidence == 0.87
    assert "Stage-1 damage assessment" in client.calls[0]["messages"][0]["content"][0]["text"]


def test_invalid_output_is_repaired_once():
    bad = _assessment_payload()
    bad["damaged_parts"][0]["severity"] = "catastrophic"
    client = FakeClient(
        [
            _tool_response("submit_damage_assessment", bad),
            _tool_response("submit_damage_assessment", _assessment_payload(), "tu-2"),
        ]
    )
    assessor = BedrockDamageAssessor(client, model_id="mllm-test")

    assessment = assessor.assess(_claim(), [DocumentPayload("a.jpg", "image/jpeg", b"x")])

    assert assessment.damaged_parts[0].severity.value == "moderate"
    assert len(client.calls) == 2
    repair = client.calls[1]["messages"][-1]["content"][0]["toolResult"]
    assert repair["toolUseId"] == "tu-1"
    assert repair["status"] == "error"
    assert "failed validation" in repair["content"][0]["text"]


def test_persistent_invalid_output_raises():
    client = FakeClient(
        [
            _tool_response("submit_damage_assessment", {"confidence": 9}),
            _tool_response("submit_damage_assessment", {"confidence": 9}),
        ]
    )
    assessor = BedrockDamageAssessor(client, model_id="mllm-test")

    with pytest.raises(StructuredOutputError, match="valid DamageAssessment"):
        assessor.assess(_claim(), [DocumentPayload("a.jpg", "image/jpeg", b"x")])


def test_missing_tool_call_raises():
    no_tool = {
        "output": {"message": {"role": "assistant", "content": [{"text": "I cannot help."}]}}
    }
    client = FakeClient([no_tool, no_tool])
    assessor = BedrockDamageAssessor(client, model_id="mllm-test")

    with pytest.raises(StructuredOutputError, match="no tool call"):
        assessor.assess(_claim(), [DocumentPayload("a.jpg", "image/jpeg", b"x")])


def _assessment_from(payload):
    from claims.assessment.base import DamageAssessment

    return DamageAssessment.model_validate(payload)
