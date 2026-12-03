<div align="center">

# Claims Platform

**AI-powered insurance claims assessment — hybrid YOLOv8 + ViT damage detection, automated claim summaries, and an AWS-ready serverless pipeline.**

[![Python](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/dheerajreddybhumanapalli/claims-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/dheerajreddybhumanapalli/claims-platform/actions/workflows/ci.yml)
[![AWS Ready](https://img.shields.io/badge/AWS-ready-FF9900.svg)](infra/README.md)

</div>

---

## Screenshots

| Intake dashboard | Claim detail |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Claim detail](docs/screenshots/claim-detail.png) |

| Interactive API docs (OpenAPI 3.1) |
|---|
| ![API docs](docs/screenshots/api-docs.png) |

---

## What this is

An end-to-end claims handling system for insurance carriers. A claimant (or adjuster)
submits a claim with photos; the platform automatically detects damaged regions, scores
severity, correlates the visual evidence with the adjuster's notes, and produces a claim
summary plus a reviewer report — then exposes all of it through a REST API and a web UI.

The same codebase runs in two modes with **zero code changes**:

| Mode | Blob store | Queue | Workflow | Model host |
|---|---|---|---|---|
| `local` (default) | filesystem | in-memory | in-process threads | local CPU (CLIP) |
| `aws` | S3 | SQS | Step Functions | SageMaker endpoints |

Every AWS service sits behind a Python `Protocol`. Flip one environment variable
(`CLAIM_BACKEND=aws`, `CLAIM_QUEUE_BACKEND=sqs`, …) and the adapter swaps. That is the
entire reason this project is structured as ports-and-adapters rather than a monolith.

---

## Highlights

- **Hybrid damage detection.** Region proposals from YOLOv8 (or a deterministic tiling
  grid when no fine-tuned weights exist) + **CLIP ViT zero-shot severity scoring** per crop.
  Real pretrained inference on CPU — no training run required to get value.
- **Multimodal claim reasoning.** Vision detections are correlated with free-text adjuster
  notes to produce a severity roll-up, a risk score, and a reviewer recommendation.
- **Automated summaries.** Deterministic extractive summarizer by default (offline, no API
  key); optional OpenAI refiner that degrades gracefully to the extractive path.
- **Serverless-shaped pipeline.** Parse → detect → summarize → persist, modelled as a state
  machine. `LocalWorkflow` and `StepFunctionsWorkflow` satisfy the same interface.
- **Event-driven intake.** Claims are queued and processed by a background worker; the API
  returns `202 Accepted` immediately and callers poll `/claims/{id}/status`.
- **Tested without a cloud account.** S3 and SQS adapters are verified against
  [moto](https://github.com/getmoto/moto); the whole suite runs offline.
- **Recruiter-readable.** Typed, documented, linted, CI-green, with an architecture doc.

---

## Quickstart

Requires **Python 3.12** and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/dheerajreddybhumanapalli/claims-platform.git
cd claims-platform

uv sync                      # creates .venv, installs everything
uv run uvicorn claims.api.main:app --reload
```

Open **http://127.0.0.1:8000/** — you get the intake UI. Interactive API docs at
**http://127.0.0.1:8000/docs**.

> First assessment downloads the CLIP model (~600 MB) into `data/hf`. Set
> `CLAIM_VISION_BACKEND=mock` to skip the download entirely and use a deterministic
> detector (useful for demos and CI).

### Try it in three commands

```bash
# 1. create a claim with a photo
curl -s -X POST http://127.0.0.1:8000/claims \
  -F claim_number=CLM-1001 -F claimant_name=Jane -F policy_number=P-88 \
  -F loss_type=hail -F incident_date=2026-02-14 \
  -F images=@/path/to/roof.jpg

# 2. queue it for assessment
curl -s -X POST http://127.0.0.1:8000/claims/<CLAIM_ID>/process

# 3. read the result
curl -s http://127.0.0.1:8000/claims/<CLAIM_ID> | python -m json.tool
```

---

## Architecture

```
                 ┌──────────────────────────────┐
   HTTP  ───────▶│  FastAPI  (api/)             │
                 │  POST /claims                │
                 │  POST /claims/{id}/process   │
                 │  GET  /claims/{id}           │
                 └───────┬──────────────┬───────┘
                         │              │
                  ┌──────▼─────┐   ┌────▼──────────────┐
                  │ BlobStore  │   │ ClaimQueue        │
                  │ local | s3 │   │ memory | sqs      │
                  └──────┬─────┘   └────┬──────────────┘
                         │              │
                  ┌──────▼──────────────▼───────────────────────────┐
                  │ Workflow (pipeline/)                            │
                  │  1. detect    → HybridDetector                  │
                  │  2. summarize → ExtractiveSummarizer | OpenAI   │
                  │  3. persist   → SQLAlchemy (SQLite | RDS)       │
                  │  local: threads   |   aws: Step Functions       │
                  └─────────────────────────────────────────────────┘
```

Full detail, including the AWS service mapping and the state machine definition, is in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Project layout

```
claims-platform/
├── src/claims/
│   ├── api/            FastAPI app, routers, dependency container
│   ├── pipeline/       steps, LocalWorkflow, StepFunctionsWorkflow
│   ├── vision/         Region/Detection types, proposers, CLIP scorer, hybrid detector
│   ├── nlp/            summarizer port + extractive / OpenAI adapters
│   ├── storage/        BlobStore port + local / S3 adapters
│   ├── queue/          ClaimQueue port + memory / SQS adapters
│   ├── ui/             server-rendered intake page (Jinja2 + vanilla JS)
│   ├── config.py       env-driven settings (CLAIM_* prefix)
│   ├── db.py           engine / session factory
│   ├── models.py       SQLAlchemy models
│   └── schemas.py      Pydantic response models
├── tests/              offline test suite (moto for AWS adapters)
├── scripts/            train_yolo.py, smoke_e2e.py
├── infra/              AWS mapping, Step Functions ASL, CDK notes
├── docs/               architecture, API reference, development guide
└── .github/workflows/  CI: lint + test on Python 3.12
```

---

## Testing

```bash
uv run pytest              # full offline suite (no model downloads)
uv run pytest -m slow      # real CLIP inference + end-to-end smoke
uv run ruff check .        # lint
```

| Layer | Test file | What it proves |
|---|---|---|
| Config | `tests/test_config.py` | env-driven local/aws switching |
| Database | `tests/test_models.py` | relationships, cascades, defaults |
| Storage | `tests/test_storage_local.py`, `test_storage_s3.py` | local ↔ S3 parity (moto) |
| Queue | `tests/test_queue.py` | memory ↔ SQS parity (moto) |
| Vision | `test_vision_mock.py`, `test_proposals.py`, `test_clip_scorer.py`, `test_hybrid.py` | deterministic core + real CLIP |
| NLP | `test_summarizer.py`, `test_openai_refiner.py` | offline default, graceful fallback |
| Pipeline | `test_pipeline.py` | happy path + failure path, job states |
| Workflow | `test_stepfunctions.py` | Step Functions execution start (moto) |
| API | `test_api.py` | 201 / 409 / 404 / 202, polling to `assessed`, UI render |

---

## Configuration

All settings are environment variables prefixed with `CLAIM_`. See
[`.env.example`](.env.example) for the annotated list. The defaults run the whole system
locally with no configuration at all.

---

## Documentation

| Document | Contents |
|---|---|
| [`docs/REVIEWERS.md`](docs/REVIEWERS.md) | **Start here** — 5-minute evaluation guide |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | design, ports-and-adapters, data model, AWS mapping |
| [`docs/API.md`](docs/API.md) | every endpoint with request/response examples |
| [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) | setup, testing, adding an adapter |
| [`infra/README.md`](infra/README.md) | AWS deployment mapping and Step Functions ASL |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | what is real today vs. planned next |
| [`docs/GITHUB-SETUP.md`](docs/GITHUB-SETUP.md) | repo description, topics, social preview |

---

## Honest scope note

This repository is a **production-shaped reference implementation**, not a claim of
production benchmarks. Specifically:

- Damage detection uses **CLIP zero-shot severity** (real inference, untrained proxy) plus
  **tiling proposals** by default. The screenshots in this README are real CLIP output —
  `hybrid(TilingProposer+ClipSeverityScorer)` at 0.89–0.92 confidence — not mock data.
  COCO-pretrained YOLOv8 cannot recognise roof or window damage, so YOLO is opt-in and
  requires fine-tuned weights — `scripts/train_yolo.py` is the path to that, and no accuracy
  number is claimed until it has been run on a labelled set.
- The AWS adapters are **fully implemented and moto-tested**, but were not executed against a
  live AWS account in this repository.
- Local persistence is SQLite; the RDS PostgreSQL path is a connection-string change.
- The demo photo is synthetic (generated placeholder), so the detections are real inference
  on a non-photographic image — included to show the pipeline, not to demonstrate accuracy.

See [`docs/ROADMAP.md`](docs/ROADMAP.md) for the phase-2 list.

---

## License

MIT — see [LICENSE](LICENSE).