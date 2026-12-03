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
| `vision/hybrid.py::HybridDetector` (CPU) | *phase 2* `vision/sagemaker.py` | Amazon SageMaker | `sagemaker-runtime.invoke_endpoint` |
| `db.py` SQLite URL | `db.py` Postgres URL | Amazon RDS | SQLAlchemy connection string only |
| stdout logging | CloudWatch Logs | Amazon CloudWatch | `put_log_events` / `awslogs` driver |
| `scripts/train_yolo.py` | SageMaker Training Job | Amazon SageMaker | `create_training_job` |
| none (v1) | Model Monitor | SageMaker + CloudWatch | `create_model_monitor_schedule` |

## 2. Configuration for AWS

```bash
CLAIM_BACKEND=aws
CLAIM_QUEUE_BACKEND=sqs
CLAIM_WORKFLOW_BACKEND=stepfunctions
CLAIM_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/claims
CLAIM_AWS_REGION=us-east-1
CLAIM_S3_BUCKET=my-claims-bucket
CLAIM_SQS_QUEUE_URL=https://sqs.us-east-1.amazonaws.com/123456789012/claims
CLAIM_STATE_MACHINE_ARN=arn:aws:states:us-east-1:123456789012:stateMachine:claims-pipeline
```

No source file changes are required — only these variables.

## 3. Step Functions state machine

`stepfunctions/claims.asl.json` defines the same step order as `LocalWorkflow.run_claim`:

```
ParseClaim → DetectDamage → SummarizeClaim → PersistResult → Done
                                     ↘ Fail (Catch)
```

Each `Task` state invokes a Lambda (or ECS task) that reuses the same
`src/claims/pipeline/steps.py` functions, so local and AWS behaviour cannot drift.

```json
{
  "Comment": "Claims assessment pipeline — mirrors LocalWorkflow.run_claim",
  "StartAt": "ParseClaim",
  "States": {
    "ParseClaim": {
      "Type": "Task",
      "Resource": "${ParseClaimLambdaArn}",
      "Next": "DetectDamage",
      "Catch": [{ "ErrorEquals": ["States.ALL"], "Next": "Fail" }]
    },
    "DetectDamage": {
      "Type": "Task",
      "Resource": "${DetectDamageLambdaArn}",
      "Next": "SummarizeClaim",
      "Catch": [{ "ErrorEquals": ["States.ALL"], "Next": "Fail" }]
    },
    "SummarizeClaim": {
      "Type": "Task",
      "Resource": "${SummarizeClaimLambdaArn}",
      "Next": "PersistResult",
      "Catch": [{ "ErrorEquals": ["States.ALL"], "Next": "Fail" }]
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
- **Step Functions role:** `lambda:InvokeFunction` on the four task Lambdas.
- **SageMaker (phase 2):** `sagemaker:InvokeEndpoint` on the endpoint; `sagemaker:CreateTrainingJob`
  plus S3 read/write for the training job role.

## 5. Observability

| Signal | Local | AWS |
|---|---|---|
| Logs | stdout | CloudWatch Logs (structured JSON) |
| Pipeline failures | `processing_jobs.error` | same + Step Functions execution history |
| Model drift | not implemented | SageMaker Model Monitor → CloudWatch alarm → retrain trigger |
| Saturation | n/a | Lambda concurrency, SQS `ApproximateAgeOfOldestMessage` alarm |

## 6. Local vs AWS behaviour parity

| Aspect | Local | AWS | Same contract? |
|---|---|---|---|
| Claim id | UUID string | UUID string | yes |
| Image key | `claims/{id}/{i}_{hex}_{name}` | identical | yes |
| Execution id | `local-{claim_id}` | Step Functions ARN | opaque string, yes |
| Status values | received/processing/assessed/failed | same | yes |
| Job states | queued/running/succeeded/failed | same | yes |

## 7. What is *not* production-ready

- The AWS adapters are moto-tested but were not executed against a live account here.
- No infrastructure-as-code (CDK/Terraform) is included; the JSON above is the contract to
  implement against.
- No auth, no multi-tenancy, no rate limiting.