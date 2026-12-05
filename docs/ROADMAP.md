# Roadmap

This file separates **what is real and verified in this repository** from what is planned.
It exists so nobody has to guess which claims are backed by running code.

## Shipped and verified (v0.2.0)

| Capability | Status | Evidence |
|---|---|---|
| Claim intake with photo/PDF upload | Real | `tests/test_api.py::test_create_claim_with_image`, `::test_create_claim_with_pdf` |
| Persistence (claims, evidence, findings, summaries, jobs) | Real | `tests/test_models.py` |
| Stage 1 structured damage assessment | Real | `tests/test_assessment_contract.py`, `tests/test_offline_adapters.py` |
| Bedrock MLLM adapter (forced tool, image + PDF blocks) | Real, unit-tested with a fake client | `tests/test_bedrock_adapter.py` |
| Stage 2 fraud cross-check + decision | Real | `tests/test_offline_adapters.py`, `tests/test_bedrock_adapter.py` |
| Structured-output repair loop | Real | `tests/test_bedrock_adapter.py::test_invalid_output_is_repaired_once` |
| Confidence-based human-in-the-loop routing | Real | `tests/test_pipeline.py::test_pipeline_routes_*` |
| Review endpoint + UI controls | Real | `tests/test_api.py::test_review_*` |
| Automated LLM eval harness | Real | `tests/test_evals.py`, `scripts/run_evals.py` |
| Async, event-driven processing | Real | `tests/test_pipeline.py` |
| S3 adapter | Real, moto-tested | `tests/test_storage_s3.py` |
| SQS adapter | Real, moto-tested | `tests/test_queue.py::test_sqs_fifo` |
| Step Functions adapter | Real, moto-tested | `tests/test_stepfunctions.py` |
| REST API + web UI | Real | `tests/test_api.py` |
| Local-first, zero-config run | Real | `uv run uvicorn claims.api.main:app` |

## Phase 2 — planned

| Capability | Notes |
|---|---|
| Live Bedrock integration test | `pytest -m live` exists; run it against a real account in CI with OIDC. |
| Labelled evaluation set | Grow `scripts/run_evals.py` beyond two examples; publish per-stage metrics. |
| Prompt/version registry | Store model ids and prompt versions with each summary for auditability. |
| Alembic migrations | Replace `Base.metadata.create_all` for production schema evolution. |
| Authentication / RBAC | API keys or OIDC; per-tenant claim isolation. |
| Multi-process container | Build the container per worker instead of a module singleton. |
| Structured logging + tracing | JSON logs to CloudWatch, correlation ids through the pipeline. |
| Cost controls | Token budgets per claim and a hard cap on repair attempts. |

## Explicit non-goals for v1

- No live AWS account was used; the AWS adapters are correct-by-construction and moto-tested,
  not battle-tested in production.
- No production accuracy or latency benchmarks are claimed.
- No auth layer — the API is intentionally open for local development.