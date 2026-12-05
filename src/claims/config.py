"""Application settings.

All settings are environment-driven with the ``CLAIM_`` prefix (see ``.env.example``).
The ``*_BACKEND`` fields are the ports-and-adapters switches: flipping one value
swaps a local in-process adapter for its AWS counterpart without touching call sites.
The default is fully offline: no AWS account, no model access request, no network.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CLAIM_", env_file=".env", extra="ignore")

    # --- backend selection -------------------------------------------------
    backend: str = "local"  # local | aws  (blob store)
    queue_backend: str = "memory"  # memory | sqs
    workflow_backend: str = "local"  # local | stepfunctions
    assessment_backend: str = "offline"  # offline | bedrock (stage 1 MLLM)
    adjudicator_backend: str = "offline"  # offline | bedrock (stage 2 LLM)

    # --- storage -----------------------------------------------------------
    database_url: str = "sqlite:///data/claims.db"
    upload_dir: str = "data/uploads"

    # --- bedrock -----------------------------------------------------------
    mllm_model_id: str = "us.anthropic.claude-sonnet-4-20250514-v1:0"
    llm_model_id: str = "us.anthropic.claude-sonnet-4-20250514-v1:0"
    bedrock_max_tokens: int = 4096
    review_confidence: float = 0.75

    # --- aws ---------------------------------------------------------------
    aws_region: str = "us-east-1"
    s3_bucket: str = ""
    sqs_queue_url: str = ""
    state_machine_arn: str = ""


@lru_cache
def get_settings() -> Settings:
    """Process-wide settings singleton."""
    return Settings()
