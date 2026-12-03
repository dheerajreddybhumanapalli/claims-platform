# Architecture

## 1. Design in one paragraph

The platform is a **ports-and-adapters (hexagonal) application**. The domain — claims,
images, detections, summaries — has no dependency on FastAPI, SQLAlchemy, boto3 or PyTorch.
Every external concern (object storage, message queue, workflow orchestration, model
inference, text generation) is expressed as a `typing.Protocol` in a `base.py` module, with
a local in-process adapter and an AWS adapter implementing it. A settings object selects
which adapter to build at startup. Consequently the same call sites run on a laptop with
SQLite and local CPU inference, and in AWS with S3, SQS, Step Functions, RDS and SageMaker.

## 2. Component view

```
                          ┌───────────────────────────┐
   HTTP / browser  ──────▶│  api/  (FastAPI)          │
                          │  POST /claims             │
                          │  POST /claims/{id}/process│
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
                    │  steps.step_detect  → vision/     │
                    │  steps.step_summarize → nlp/      │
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

| Port | Module | Local adapter | AWS adapter | Selected by |
|---|---|---|---|---|
| `BlobStore` | `storage/base.py` | `LocalBlobStore` (filesystem) | `S3BlobStore` | `CLAIM_BACKEND` |
| `ClaimQueue` | `queue/base.py` | `InMemoryQueue` | `SqsQueue` | `CLAIM_QUEUE_BACKEND` |
| `Workflow` | `pipeline/base.py` | `LocalWorkflow` (threads) | `StepFunctionsWorkflow` | `CLAIM_WORKFLOW_BACKEND` |
| `DamageDetector` | `vision/base.py` | `HybridDetector` + CLIP | SageMaker endpoint (phase 2) | `CLAIM_VISION_BACKEND` |
| `Summarizer` | `nlp/base.py` | `ExtractiveSummarizer` | `OpenAIRefiner` | `CLAIM_SUMMARY_BACKEND` |
| DB | `db.py` | SQLite | RDS PostgreSQL | `CLAIM_DATABASE_URL` |

Adding a new backend means writing one class that satisfies the Protocol and adding one
branch to the corresponding `build_*` function. No call site changes.

## 4. Request lifecycle

**Intake (synchronous, fast).**

1. `POST /claims` (multipart) validates the form fields.
2. A `Claim` row is inserted; a uniqueness check on `claim_number` returns `409` on conflict.
3. Each uploaded file is written through the `BlobStore` under
   `claims/{claim_id}/{i}_{hex}_{filename}`; a `ClaimImage` row records the key.
4. `201 Created` returns the claim with its image metadata.

**Assessment (asynchronous).**

1. `POST /claims/{id}/process` calls `Workflow.start(claim_id)`.
   - Local: publishes to `InMemoryQueue`, starts a daemon worker thread if needed.
   - AWS: `stepfunctions.start_execution` with input `{"claim_id": "..."}`.
2. Returns `202 Accepted` with an execution id.
3. The worker / state machine runs `step_detect` then `step_summarize`.
4. `step_detect` loads each image from the store, runs the detector, and inserts one
   `DamageDetection` per region (label, confidence, severity, bbox, model id).
5. `step_summarize` builds the summary + reviewer report and sets
   `Claim.risk_score` from the worst severity.
6. `Claim.status` moves `received → processing → assessed`, or `failed` on error; a
   `ProcessingJob` row mirrors the state and captures the error string.
7. Callers poll `GET /claims/{id}/status` or re-read `GET /claims/{id}`.

## 5. Vision pipeline

```
image ──▶ RegionProposer ──▶ [Region] ──▶ crop ──▶ ClipSeverityScorer ──▶ (severity, conf)
              │                                 │
        TilingProposer                    ViT (CLIP) zero-shot
        (default, deterministic)          prompts per severity level
              │
        YoloProposer (opt-in)
        requires fine-tuned weights
```

- **Why tiling by default:** a COCO-pretrained YOLOv8 has no `roof_damage` or
  `window_damage` class, so its proposals are not meaningful for insurance damage. Tiling is
  deterministic, dependency-free, and gives the ViT scorer a fixed set of crops.
- **Why CLIP:** zero-shot severity scoring needs no labelled training data, which makes the
  system useful on day one. It is an untrained proxy — swap `ClipSeverityScorer` for a
  fine-tuned classifier without touching `HybridDetector`.
- **Severity roll-up:** `overall_severity` takes the max over
  `none < minor < moderate < severe`; `risk_score` maps that to `0.0 / 0.25 / 0.5 / 1.0`.

## 6. Data model

```
claims ──1:N── claim_images
   │──1:N── damage_detections
   │──1:1── claim_summaries
   └──1:N── processing_jobs
```

- All primary keys are UUID strings, so a claim id is directly usable as an SQS message
  body, a Step Functions execution input, and a REST path segment.
- `damage_detections.bbox` is JSON (`{x1,y1,x2,y2}`) — portable across SQLite and Postgres.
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
| Model hosting | local PyTorch CPU | SageMaker real-time endpoint (phase 2) |
| Database | SQLite | RDS PostgreSQL (connection string only) |
| Logs / metrics | stdout | CloudWatch Logs + Model Monitor (phase 2) |

## 8. Testing strategy

- **No cloud account required.** S3 and SQS adapters are exercised against
  [moto](https://github.com/getmoto/moto), which emulates the AWS APIs in-process. This
  proves the boto3 calls and error handling are correct without credentials.
- **Deterministic core.** `MockDetector` and `ExtractiveSummarizer` make the pipeline and API
  tests reproducible with no model downloads.
- **`slow` marker.** Real CLIP inference and the end-to-end smoke script are marked `slow`
  and excluded from the default run.
- **Failure paths are tested**, not just happy paths: unreadable image bytes must mark the
  claim `failed` with a populated `ProcessingJob.error`.

## 9. Known limitations

1. CLIP zero-shot severity is a proxy, not a trained severity model.
2. Tiling proposals are coarse; YOLO proposals require a fine-tuning run
   (`scripts/train_yolo.py`) and a labelled dataset.
3. The AWS adapters are implemented and moto-tested but were not run against a live account
   in this repository.
4. `create_app` stores the container on a module-level singleton; multi-process deployments
   should build the container per worker (phase 2).
5. No authentication or RBAC yet — the API is open by design for local development.