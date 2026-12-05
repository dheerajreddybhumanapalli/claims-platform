# Architecture

## 1. Design in one paragraph

The platform is a **ports-and-adapters (hexagonal) application**. The domain — claims,
evidence, damage findings, decisions — has no dependency on FastAPI, SQLAlchemy or boto3.
Every external concern (object storage, message queue, workflow orchestration, multimodal
inference, text generation) is expressed as a `typing.Protocol`, with a deterministic
offline adapter and an AWS adapter implementing it. A settings object selects which adapter
to build at startup. Consequently the same call sites run on a laptop with SQLite and
offline adapters, and in AWS with S3, SQS, Step Functions, RDS and Amazon Bedrock.

## 2. Component view

```
                          ┌───────────────────────────┐
   HTTP / browser  ──────▶│  api/  (FastAPI)          │
                          │  POST /claims             │
                          │  POST /claims/{id}/process│
                          │  POST /claims/{id}/review │
                          │  GET  /claims/{id}        │
                          │  GET  /claims/{id}/status │
                          │  GET  /claims/{id}/images │
                          └───────┬───────────┬───────┘
                                  │           │
                    ┌─────────────▼──┐   ┌────▼──────────────┐
                    │ storage/       │   │ queue/            │
                    │ BlobStore      │   │ ClaimQueue        │
                    │ local/ | s3/   │   │ memory/ | sqs/    │
                    └────────┬───────┘   └────┬──────────────┘
                             │                │
                    ┌────────▼────────────────▼─────────┐
                    │ pipeline/  Workflow               │
                    │  step_assess     → assessment/    │
                    │  step_adjudicate → assessment/    │
                    │  local/ (threads) | stepfunctions/│
                    └───────────────┬───────────────────┘
                                    │
                             ┌──────▼──────┐
                             │ models.py   │
                             │ SQLAlchemy  │
                             │ sqlite | RDS│
                             └─────────────┘
```

## 3. Ports and adapters

| Port | Module | Offline adapter | AWS adapter | Selected by |
|---|---|---|---|---|
| `BlobStore` | `storage/base.py` | `LocalBlobStore` (filesystem) | `S3BlobStore` | `CLAIM_BACKEND` |
| `ClaimQueue` | `queue/base.py` | `InMemoryQueue` | `SqsQueue` | `CLAIM_QUEUE_BACKEND` |
| `Workflow` | `pipeline/base.py` | `LocalWorkflow` (threads) | `StepFunctionsWorkflow` | `CLAIM_WORKFLOW_BACKEND` |
| `DamageAssessor` | `assessment/base.py` | `OfflineDamageAssessor` | `BedrockDamageAssessor` | `CLAIM_ASSESSMENT_BACKEND` |
| `ClaimAdjudicator` | `assessment/base.py` | `OfflineClaimAdjudicator` | `BedrockClaimAdjudicator` | `CLAIM_ADJUDICATOR_BACKEND` |
| DB | `db.py` | SQLite | RDS PostgreSQL | `CLAIM_DATABASE_URL` |

Adding a new backend means writing one class that satisfies the Protocol and adding one
branch to the corresponding `build_*` function. No call site changes.

## 4. Request lifecycle

**Intake (synchronous, fast).**

1. `POST /claims` (multipart) validates the form fields.
2. A `Claim` row is inserted; a uniqueness check on `claim_number` returns `409` on conflict.
3. Each uploaded file is written through the `BlobStore` under
   `claims/{claim_id}/{i}_{hex}_{filename}`; a `ClaimImage` row records the key.
4. `201 Created` returns the claim with its evidence metadata.

**Assessment (asynchronous).**

1. `POST /claims/{id}/process` calls `Workflow.start(claim_id)`.
   - Local: publishes to `InMemoryQueue`, starts a daemon worker thread if needed.
   - AWS: `stepfunctions.start_execution` with input `{"claim_id": "..."}`.
2. Returns `202 Accepted` with an execution id.
3. The worker / state machine runs `step_assess` then `step_adjudicate`.
4. `step_assess` loads every image/PDF from the store, validates that the bytes are
   readable, and calls the `DamageAssessor`. It replaces any previous findings (so a retry
   is idempotent), then stores `assessment_confidence`, the cost band and `risk_score`.
5. `step_adjudicate` calls the `ClaimAdjudicator` with the assessment and the adjuster's
   notes, persists the summary/fraud signals, and routes the claim:
   - `assessed` — approve, low fraud risk, confidence ≥ `CLAIM_REVIEW_CONFIDENCE`
   - `needs_review` — anything else
6. `Claim.status` moves `received → processing → assessed | needs_review`, or `failed` on
   error; a `ProcessingJob` row mirrors the state and captures the error string.
7. Callers poll `GET /claims/{id}/status` or re-read `GET /claims/{id}`.

**Human review (synchronous).**

`POST /claims/{id}/review` accepts `{decision, reviewer, notes}` where decision is
`approve | deny | escalate`. It sets the claim status to `approved | denied | escalated`,
records who reviewed it and when, and rejects a second review with `409`.

## 5. Two-stage assessment

```
photos / PDFs ──▶ BedrockDamageAssessor ──▶ DamageAssessment
(MLLM, forced tool)                         (parts, severity, confidence, cost)
                                                   │
adjuster notes ──────────────────────┐             │
                                     ▼             ▼
                          BedrockClaimAdjudicator ──▶ ClaimDecision
                          (LLM, forced tool)          (fraud signals, risk,
                                                      recommendation)
```

### Stage 1 — `DamageAssessment`

- `damaged_parts[]`: `part`, `damage_type`, `severity`, `confidence`, `description`,
  `repair_cost_low`, `repair_cost_high`.
- `confidence` and `evidence` (what the model actually looked at).
- Computed at validation time: `overall_severity` (max of `none < minor < moderate <
  severe`) and `total_repair_cost_low/high` (sum of the parts). Computed fields are excluded
  from the Bedrock tool schema, so the model cannot invent them.

### Stage 2 — `ClaimDecision`

- `summary`, `reviewer_report`, `fraud_signals[]`, `fraud_risk`, `recommendation`,
  `confidence`.
- Fraud codes are a closed enum: `notes_understate_damage`, `notes_overstate_damage`,
  `loss_type_mismatch`, `implausible_cost`, `prior_claim_language`, `no_evidence`,
  `missing_adjuster_notes`.

### Structured-output contract

Both stages call `bedrock-runtime.converse` with `toolChoice` pinned to one tool. The tool's
`inputSchema` is `Model.model_json_schema(mode="validation")`; the returned
`toolUse.input` is validated by `Model.model_validate`. If validation fails, the adapter
sends the error back as a `toolResult` with `status: "error"` and retries once. A second
failure raises `StructuredOutputError`, which the workflow records as a failed job.

The adjuster notes and document text are treated as **untrusted data**: the system prompts
say so explicitly, and the notes are only ever interpolated as evidence, never as
instructions.

## 6. Data model

```
claims ──1:N── claim_images
   │──1:N── damage_findings
   │──1:1── claim_summaries
   └──1:N── processing_jobs
```

- All primary keys are UUID strings, so a claim id is directly usable as an SQS message
  body, a Step Functions execution input, and a REST path segment.
- `damage_findings` stores one row per damaged part with its own severity and cost band.
- `claim_summaries.fraud_signals` is JSON, portable across SQLite and Postgres.
- `processing_jobs` is the audit trail: one row per execution attempt with `state` and
  `error`, which is what makes failures diagnosable without a log search.

## 7. AWS deployment mapping

The adapters are written so that flipping configuration is the only change required. Full
detail, including the state machine definition, is in [`../infra/README.md`](../infra/README.md).

| Concern | Local | AWS |
|---|---|---|
| Object storage | `LocalBlobStore` | S3 (`put_object` / `get_object` / `head_object` / presigned URL) |
| Queue | `InMemoryQueue` | SQS (`send_message` / `receive_message` / `delete_message`) |
| Orchestration | `LocalWorkflow` threads | Step Functions (`start_execution`) + Lambda/ECS task states |
| Stage 1 model | `OfflineDamageAssessor` | Bedrock `converse` (MLLM) |
| Stage 2 model | `OfflineClaimAdjudicator` | Bedrock `converse` (LLM) |
| Database | SQLite | RDS PostgreSQL (connection string only) |
| Logs / metrics | stdout | CloudWatch Logs |

## 8. Testing strategy

- **No cloud account required.** S3 and SQS adapters are exercised against
  [moto](https://github.com/getmoto/moto), which emulates the AWS APIs in-process.
- **Deterministic core.** The offline adapters make the pipeline and API tests reproducible
  with no network access.
- **Bedrock adapters are unit-tested with a fake client.** The tests assert the forced tool
  schema, the image/document block shapes, and the one-shot repair loop — without AWS.
- **`live` marker.** Tests that call Bedrock are marked `live` and excluded from the default
  run.
- **Failure paths are tested**, not just happy paths: unreadable image bytes and unsupported
  evidence types must mark the claim `failed` with a populated `ProcessingJob.error`.

## 9. Known limitations

1. The Bedrock path is implemented and unit-tested but was not run against a live account
   in this repository.
2. No accuracy percentage is claimed; `scripts/run_evals.py` reports metrics on two
   labelled examples only.
3. The AWS adapters are implemented and moto-tested but were not run against a live account.
4. `create_app` stores the container on a module-level singleton; multi-process deployments
   should build the container per worker.
5. No authentication or RBAC yet — the API is open by design for local development.