"""Assessment ports, structured contracts and adapter selection."""

from .base import (
    ClaimAdjudicator,
    ClaimDecision,
    DamageAssessment,
    DamageAssessor,
    DamagedPart,
    DocumentPayload,
    FraudCode,
    FraudRisk,
    FraudSignal,
    Recommendation,
    Severity,
    highest_fraud_risk,
    money,
)


def build_assessor(settings):
    """Pick the stage-1 adapter named by ``settings.assessment_backend``."""
    backend = settings.assessment_backend
    if backend == "bedrock":
        from .bedrock import BedrockDamageAssessor, make_client

        return BedrockDamageAssessor(
            make_client(settings.aws_region),
            model_id=settings.mllm_model_id,
            max_tokens=settings.bedrock_max_tokens,
        )
    if backend != "offline":
        raise ValueError(f"unknown assessment_backend: {backend!r}")
    from .offline import OfflineDamageAssessor

    return OfflineDamageAssessor()


def build_adjudicator(settings):
    """Pick the stage-2 adapter named by ``settings.adjudicator_backend``."""
    backend = settings.adjudicator_backend
    if backend == "bedrock":
        from .bedrock import BedrockClaimAdjudicator, make_client

        return BedrockClaimAdjudicator(
            make_client(settings.aws_region),
            model_id=settings.llm_model_id,
            max_tokens=settings.bedrock_max_tokens,
        )
    if backend != "offline":
        raise ValueError(f"unknown adjudicator_backend: {backend!r}")
    from .offline import OfflineClaimAdjudicator

    return OfflineClaimAdjudicator()


__all__ = [
    "ClaimAdjudicator",
    "ClaimDecision",
    "DamagedPart",
    "DamageAssessment",
    "DamageAssessor",
    "DocumentPayload",
    "FraudCode",
    "FraudRisk",
    "FraudSignal",
    "Recommendation",
    "Severity",
    "build_adjudicator",
    "build_assessor",
    "highest_fraud_risk",
    "money",
]
