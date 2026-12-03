# Roadmap

This file separates **what is real and verified in this repository** from what is planned.
It exists so nobody has to guess which claims are backed by running code.

## Shipped and verified (v0.1.0)

| Capability | Status | Evidence |
|---|---|---|
| Claim intake with image upload | Real | `tests/test_api.py::test_create_claim_with_image` |
| Persistence (claims, images, detections, summaries, jobs) | Real | `tests/test_models.py` |
| Hybrid damage detection (proposals + CLIP severity) | Real | `tests/test_hybrid.py`, `tests/test_clip_scorer.py` (slow) |
| Deterministic offline detector for CI | Real | `tests/test_vision_mock.py` |
| Automated summary + reviewer report | Real | `tests/test_summarizer.py` |
| Optional LLM summary refinement with fallback | Real | `tests/test_openai_refiner.py` |
| Async, event-driven processing | Real | `tests/test_pipeline.py` |
| S3 adapter | Real, moto-tested | `tests/test_storage_s3.py` |
| SQS adapter | Real, moto-tested | `tests/test_queue.py::test_sqs_fifo` |
| Step Functions adapter | Real, moto-tested | `tests/test_stepfunctions.py` |
| REST API + web UI | Real | `tests/test_api.py` |
| Local-first, zero-config run | Real | `uv run uvicorn claims.api.main:app` |

## Phase 2 — planned

| Capability | Notes |
|---|---|
| Fine-tuned YOLOv8 damage model | `scripts/train_yolo.py` exists; needs a labelled dataset. Until then tiling is the default and **no accuracy figure is claimed**. |
| SageMaker real-time endpoint adapter | New `vision/sagemaker.py` implementing `DamageDetector` via `invoke_endpoint`. |
| SageMaker training job integration | Wrap `scripts/train_yolo.py` as the container entry point; `create_training_job` on a schedule. |
| Model Monitor + drift detection | CloudWatch metrics on the severity distribution; retrain trigger on drift. |
| Adjuster-note ↔ vision correlation | A real `NoteCorrelator` port (multimodal LLM-MLLM comparison) feeding `risk_score`. |
| Alembic migrations | Replace `Base.metadata.create_all` for production schema evolution. |
| Authentication / RBAC | API keys or OIDC; per-tenant claim isolation. |
| Multi-process container | Build the container per worker instead of a module singleton. |
| Structured logging + tracing | JSON logs to CloudWatch, correlation ids through the pipeline. |

## Explicit non-goals for v1

- No live AWS account was used; the AWS adapters are correct-by-construction and moto-tested,
  not battle-tested in production.
- No production accuracy or latency benchmarks are claimed.
- No auth layer — the API is intentionally open for local development.