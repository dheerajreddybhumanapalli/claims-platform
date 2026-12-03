"""Application settings.

All settings are environment-driven with the ``CLAIM_`` prefix (see ``.env.example``).
The ``*_BACKEND`` fields are the ports-and-adapters switches: flipping one value
swaps a local in-process adapter for its AWS counterpart without touching call sites.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CLAIM_", env_file=".env", extra="ignore")

    # --- backend selection -------------------------------------------------
    backend: str = "local"  # local | aws  (blob store)
    queue_backend: str = "memory"  # memory | sqs
    workflow_backend: str = "local"  # local | stepfunctions
    summary_backend: str = "extractive"  # extractive | openai
    vision_backend: str = "hybrid"  # hybrid | mock

    # --- storage -----------------------------------------------------------
    database_url: str = "sqlite:///data/claims.db"
    upload_dir: str = "data/uploads"
    model_dir: str = "models"

    # --- vision ------------------------------------------------------------
    yolo_weights: str = ""  # empty -> deterministic tiling proposer
    clip_model: str = "openai/clip-vit-base-patch32"
    detection_conf: float = 0.25

    # --- nlp ---------------------------------------------------------------
    openai_api_key: str = ""

    # --- aws ---------------------------------------------------------------
    aws_region: str = "us-east-1"
    s3_bucket: str = ""
    sqs_queue_url: str = ""
    state_machine_arn: str = ""


@lru_cache
def get_settings() -> Settings:
    """Process-wide settings singleton."""
    return Settings()
