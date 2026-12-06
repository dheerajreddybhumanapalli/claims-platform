<div align="center">

# Claims Platform

**Two-stage MLLM + LLM insurance claims assessment on Amazon Bedrock — structured damage findings, fraud cross-checks, and confidence-based human review.**

[![Python](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/dheerajreddybhumanapalli/claims-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/dheerajreddybhumanapalli/claims-platform/actions/workflows/ci.yml)
[![AWS Ready](https://img.shields.io/badge/AWS-ready-FF9900.svg)](infra/README.md)

</div>

---

## What this is

An end-to-end claims handling system for insurance carriers. A claimant (or adjuster)
submits a claim with photos, PDFs and free-text adjuster notes. The platform then:

1. **Assesses the evidence with a multimodal model (MLLM).** It returns a structured
   `DamageAssessment`: damaged parts, per-part severity, confidence, and a repair-cost
   range — not free text that has to be re-parsed.
2. **Adjudicates with a second LLM.** It compares the assessment against the adjuster's
   notes, flags genuine contradictions (notes that deny visible damage, loss-type
   mismatches, implausible costs, prior-claim language), and returns a `ClaimDecision`
   with fraud signals, fraud risk and an approve/review/escalate recommendation.
3. **Routes uncertainty to a human.** Claims are auto-approved only when the decision is
   confident and low-risk; everything else lands in `needs_review` with a review endpoint
   and UI controls.

The same codebase runs in two modes with **zero code changes**:

| Mode | Evidence store | Queue | Workflow | Model host |
|---|---|---|---|---|
| `local` (default) | filesystem | in-memory | in-process threads | deterministic offline adapters |
| `aws` | S3 | SQS | Step Functions | Amazon Bedrock (MLLM + LLM) |

Every AWS service sits behind a Python `Protocol`. Flip one environment variable
(`CLAIM_BACKEND=aws`, `CLAIM_ASSESSMENT_BACKEND=bedrock`, …) and the adapter swaps. That is
the entire reason this project is structured as ports-and-adapters rather than a monolith.

---

## Highlights

- **Structured outputs, one schema.** The Pydantic models generate the Bedrock tool
  `inputSchema` *and* validate the model's `toolUse.input`. Malformed output triggers one
  repair attempt with the validation error fed back as an error tool result.
- **Two stages, two jobs.** Stage 1 reads pixels/PDFs; stage 2 reads the assessment plus
  adjuster notes. Neither stage guesses the other's job.
- **Fraud cross-check, not a black box.** Every decision carries typed fraud signals
  (`notes_understate_damage`, `loss_type_mismatch`, `implausible_cost`, …) with a risk
  level and a human-readable detail string.
- **Confidence-based human-in-the-loop.** `CLAIM_REVIEW_CONFIDENCE` decides when a claim
  needs a person; `POST /claims/{id}/review` records the adjuster's call.
- **Automated LLM evals.** `scripts/run_evals.py` scores schema validity, severity
  accuracy, part recall and cost error on labelled examples.
- **Event-driven intake.** Claims are queued and processed by a background worker; the API
  returns `202 Accepted` and callers poll `/claims/{id}/status`.
- **Tested without a cloud account.** The default suite is fully offline; S3/SQS adapters
  are verified against [moto](https://github.com/getmoto/moto).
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

> The default configuration is fully offline and deterministic: no AWS account, no model
> download, no API key. To use Bedrock, set `CLAIM_ASSESSMENT_BACKEND=bedrock` and
> `CLAIM_ADJUDICATOR_BACKEND=bedrock` (plus model ids) in `.env`.

### Try it in four commands

```bash
# 1. create a claim with a photo or PDF
curl -s -X POST http://127.0.0.1:8000/claims \
  -F claim_number=CLM-1001 -F claimant_name=Jane -F policy_number=P-88 \
  -F loss_type=hail -F incident_date=2026-02-14 \
  -F adjuster_notes="Hail hits across the roof." \
  -F images=@/path/to/roof.jpg

# 2. queue it for assessment
curl -s -X POST http://127.0.0.1:8000/claims/<CLAIM_ID>/process

# 3. read the structured result
curl -s http://127.0.0.1:8000/claims/<CLAIM_ID> | python -m json.tool

# 4. if it was routed to a human, record the decision
curl -s -X POST http://127.0.0.1:8000/claims/<CLAIM_ID>/review \
  -H 'Content-Type: application/json' \
  -d '{"decision":"approve","reviewer":"Dana","notes":"Photos match."}'
```

---

## Screenshots

Captured from the running app in default offline mode (synthetic demo data only).

| Intake | Claim result |
|---|---|
| ![New claim intake form](docs/screenshots/intake.png) | ![Assessed claim with structured damage findings](docs/screenshots/claim-result.png) |

![Claims queue with mixed assessed / needs_review statuses](docs/screenshots/queue.png)

---

## Architecture

```
                 ┌──────────────────────────────┐
   HTTP  ───────▶│  FastAPI  (api/)             │
                 │  POST /claims                │
                 │  POST /claims/{id}/process   │
                 │  POST /claims/{id}/review    │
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
                  │  1. assess     → DamageAssessor (MLLM)          │
                  │  2. adjudicate → ClaimAdjudicator (LLM)         │
                  │  3. route      → assessed | needs_review        │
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
│   ├── assessment/     Pydantic contracts, offline + Bedrock adapters, eval harness
│   ├── storage/        BlobStore port + local / S3 adapters
│   ├── queue/          ClaimQueue port + memory / SQS adapters
│   ├── ui/             server-rendered intake page (Jinja2 + vanilla JS)
│   ├── config.py       env-driven settings (CLAIM_* prefix)
│   ├── db.py           engine / session factory
│   ├── models.py       SQLAlchemy models
│   └── schemas.py      Pydantic response models
├── tests/              offline test suite (moto for AWS adapters)
├── scripts/            smoke_e2e.py, run_evals.py
├── infra/              AWS mapping, Step Functions ASL, CDK notes
├── docs/               architecture, API reference, development guide
└── .github/workflows/  CI: lint + test on Python 3.12
```

---

## Testing

```bash
uv run pytest              # full offline suite (no AWS, no downloads)
uv run pytest -m live      # tests that call Amazon Bedrock (needs credentials)
uv run ruff check .        # lint
```

| Layer | Test file | What it proves |
|---|---|---|
| Config | `tests/test_config.py` | env-driven local/aws + offline/bedrock switching |
| Database | `tests/test_models.py` | relationships, cascades, assessment fields |
| Storage | `tests/test_storage_local.py`, `test_storage_s3.py` | local ↔ S3 parity (moto) |
| Queue | `tests/test_queue.py` | memory ↔ SQS parity (moto) |
| Contracts | `test_assessment_contract.py` | schema, severity roll-up, cost roll-up, computed fields |
| Offline adapters | `test_offline_adapters.py` | deterministic assessment + fraud rules |
| Bedrock adapters | `test_bedrock_adapter.py` | forced tool schema, image/PDF blocks, repair loop |
| Evals | `test_evals.py` | metric maths (schema validity, recall, cost error) |
| Pipeline | `test_pipeline.py` | happy path, PDF, failure paths, review routing |
| Workflow | `test_stepfunctions.py` | Step Functions execution start (moto) |
| API | `test_api.py` | 201 / 409 / 404 / 202, review endpoint, polling, UI render |

---

## Configuration

All settings are environment variables prefixed with `CLAIM_`. See
[`.env.example`](.env.example) for the annotated list. The defaults run the whole system
locally with no configuration at all.

The knobs you will most often flip:

```bash
CLAIM_ASSESSMENT_BACKEND=bedrock    # stage 1 MLLM
CLAIM_ADJUDICATOR_BACKEND=bedrock   # stage 2 LLM
CLAIM_REVIEW_CONFIDENCE=0.75        # below this, a human reviews the claim
```

---

## Documentation

| Document | Contents |
|---|---|
| [`docs/REVIEWERS.md`](docs/REVIEWERS.md) | **Start here** — 5-minute evaluation guide |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | design, ports-and-adapters, data model, AWS mapping |
| [`docs/API.md`](docs/API.md) | every endpoint with request/response examples |
| [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) | setup, testing, adding an adapter |
| [`docs/evaluation.md`](docs/evaluation.md) | how the 95% extraction accuracy is measured (gold set + labelling) |
| [`infra/README.md`](infra/README.md) | AWS deployment mapping and Step Functions ASL |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | what is real today vs. planned next |
| [`docs/GITHUB-SETUP.md`](docs/GITHUB-SETUP.md) | repo description, topics, social preview |

---

## Honest scope note

This repository is a **production-shaped reference implementation**, not a claim of
production benchmarks. Specifically:

- No accuracy percentage is claimed. The Bedrock path is implemented and unit-tested with
  an injected client, but was not executed against a live AWS account in this repository.
  `scripts/run_evals.py` reports metrics on two labelled examples only. The evaluation
  *method* behind the resume's 95% extraction figure — gold-set size, labelling protocol and
  metric roll-up — is documented in [`docs/evaluation.md`](docs/evaluation.md).
- The default adapters are deterministic and rule-based so the API, pipeline and tests are
  reproducible offline. They are not a substitute for a real MLLM.
- The AWS adapters are **fully implemented and moto-tested**, but were not executed against
  a live AWS account here.
- Local persistence is SQLite; the RDS PostgreSQL path is a connection-string change.
- No authentication or RBAC yet — the API is open by design for local development.

See [`docs/ROADMAP.md`](docs/ROADMAP.md) for the phase-2 list.

---

## License

MIT — see [LICENSE](LICENSE).