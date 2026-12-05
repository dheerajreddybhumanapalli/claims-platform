# AWS Deployment Mapping

This repository runs locally with **no AWS account**. Every AWS service is an adapter
selected by configuration; this document maps each local adapter to its AWS counterpart,
names the exact API calls, and provides the Step Functions state machine definition.

Nothing in this directory is executed by the test suite or by `uv sync`.

---

## 1. Adapter mapping

| Local adapter | AWS adapter | Service | API calls used |
|---|---|---|---|
| `storage/local.py::LocalBlobStore` | `storage/s3.py::S3BlobStore` | Amazon S3 | `put_object`, `get_object`, `head_object`, `generate_presigned_url` |
| `queue/memory.py::InMemoryQueue` | `queue/sqs.py::SqsQueue` | Amazon SQS | `send_message`, `receive_message`, `delete_message` |
| `pipeline/local.py::LocalWorkflow` | `pipeline/stepfunctions.py::StepFunctionsWorkflow` | AWS Step Functions | `start_execution` |
| `assessment/offline.py::OfflineDamageAssessor` | `assessment/bedrock.py::BedrockDamageAssessor` | Amazon Bedrock | `bedrock-runtime.converse` (forced tool, MLLM) |
| `assessment/offline.py::OfflineClaimAdjudicator` | `assessment/bedrock.py::BedrockClaimAdjudicator` | Amazon Bedrock | `bedrock-runtime.converse` (forced tool, LLM) |
| `db.py` SQLite URL | `db.py` Postgres URL | Amazon RDS | SQLAlchemy connection string only |
| stdout logging | CloudWatch Logs | Amazon CloudWatch | `put_log_events` / `awslogs` driver |

## 2. Configuration for AWS

```bash
CLAIM_BACKEND=aws
CLAIM_QUEUE_BACKEND=sqs
CLAIM_WORKFLOW_BACKEND=stepfunctions
CLAIM_ASSESSMENT_BACKEND=bedrock
CLAIM_ADJUDICATOR_BACKEND=bedrock
CLAIM_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/claims
CLAIM_AWS_REGION=us-east-1
CLAIM_S3_BUCKET=my-claims-bucket
CLAIM_SQS_QUEUE_URL=https://sqs.us-east-1.amazonaws.com/123456789012/claims
CLAIM_STATE_MACHINE_ARN=arn:aws:states:us-east-1:123456789012:stateMachine:claims-pipeline
CLAIM_MLLM_MODEL_ID=us.anthropic.claude-sonnet-4-20250514-v1:0
CLAIM_LLM_MODEL_ID=us.anthropic.claude-sonnet-4-20250514-v1:0
CLAIM_REVIEW_CONFIDENCE=0.75
```

No source file changes are required — only these variables.

## 3. Step Functions state machine

`stepfunctions/claims.asl.json` defines the same step order as `LocalWorkflow.run_claim`:

```
ParseClaim → AssessDamage → AdjudicateClaim → PersistResult → Done
                                     ↘ Fail (Catch)
```

Each `Task` state invokes a Lambda (or ECS task) that reuses the same
`src/claims/pipeline/steps.py` functions, so local and AWS behaviour cannot drift.

```json
{
  "Comment": "Claims assessment pipeline - mirrors LocalWorkflow.run_claim step order",
  "StartAt": "ParseClaim",
  "States": {
    "ParseClaim": {
      "Type": "Task",
      "Resource": "${ParseClaimLambdaArn}",
      "TimeoutSeconds": 300,
      "Next": "AssessDamage",
      "Catch": [{ "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "Fail" }]
    },
    "AssessDamage": {
      "Type": "Task",
      "Resource": "${AssessDamageLambdaArn}",
      "TimeoutSeconds": 900,
      "Next": "AdjudicateClaim",
      "Catch": [{ "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "Fail" }]
    },
    "AdjudicateClaim": {
      "Type": "Task",
      "Resource": "${AdjudicateClaimLambdaArn}",
      "TimeoutSeconds": 300,
      "Next": "PersistResult",
      "Catch": [{ "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "Fail" }]
    },
    "PersistResult": {
      "Type": "Task",
      "Resource": "${PersistResultLambdaArn}",
      "End": true
    },
    "Fail": {
      "Type": "Task",
      "Resource": "${FailLambdaArn}",
      "End": true
    }
  }
}
```

## 4. IAM (least privilege sketch)

- **API/Lambda compute:** `s3:GetObject`, `s3:PutObject` on `claims/*` in the bucket;
  `sqs:SendMessage`, `sqs:ReceiveMessage`, `sqs:DeleteMessage` on the queue;
  `states:StartExecution` on the state machine; `rds-db:connect`.
- **Assessment/Adjudication Lambdas:** `bedrock:InvokeModel` on the two model ids (or their
  inference profiles) only.
- **Step Functions role:** `lambda:InvokeFunction` on the task Lambdas.

## 5. Observability

| Signal | Local | AWS |
|---|---|---|
| Logs | stdout | CloudWatch Logs (structured JSON) |
| Pipeline failures | `processing_jobs.error` | same + Step Functions execution history |
| Model quality | `scripts/run_evals.py` output | scheduled eval job → CloudWatch metric |
| Saturation | n/a | Lambda concurrency, SQS `ApproximateAgeOfOldestMessage` alarm |

## 6. Local vs AWS behaviour parity

| Aspect | Local | AWS | Same contract? |
|---|---|---|---|
| Claim id | UUID string | UUID string | yes |
| Evidence key | `claims/{id}/{i}_{hex}_{name}` | identical | yes |
| Execution id | `local-{claim_id}` | Step Functions ARN | opaque string, yes |
| Status values | received/processing/assessed/needs_review/approved/denied/escalated/failed | same | yes |
| Job states | queued/running/succeeded/failed | same | yes |
| Structured output | Pydantic validation | Pydantic validation + Bedrock tool schema | yes |

## 7. What is *not* production-ready

- The AWS adapters are moto-tested but were not executed against a live account here.
- No infrastructure-as-code (CDK/Terraform) is included; the JSON above is the contract to
  implement against.
- No auth, no multi-tenancy, no rate limiting.