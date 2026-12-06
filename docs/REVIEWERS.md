# Reviewer's guide (5 minutes)

You are a hiring manager or engineer evaluating this repo. Read this first, then
`docs/ARCHITECTURE.md` if you want depth.

## What to look at, in order

| # | File | Why it matters |
|---|---|---|
| 1 | `src/claims/assessment/base.py` | The whole contract: Pydantic models that generate the Bedrock tool schema and validate the response. |
| 2 | `src/claims/assessment/bedrock.py` | Two stages, one forced-tool helper, one repair attempt. No AWS import at module load. |
| 3 | `src/claims/pipeline/steps.py` | The business process in one screen: assess, adjudicate, route. |
| 4 | `src/claims/pipeline/local.py` vs `stepfunctions.py` | Same interface, two execution models. This is the design bet. |
| 5 | `src/claims/api/routers/claims.py` | 201/409/404/202, the review endpoint, polling contract. |
| 6 | `tests/test_pipeline.py` | Happy path, PDF path, failure paths and all three review-routing reasons. |
| 7 | `infra/stepfunctions/claims.asl.json` | The AWS state machine, mirroring the local step order. |

## What is genuinely implemented

- A two-stage Bedrock design: MLLM assessment → LLM adjudication, both with Pydantic
  structured outputs generated from one schema.
- Real S3 and SQS adapters, verified against `moto`.
- Real Step Functions execution start, verified against `moto`.
- Real FastAPI app: multipart upload, background worker, polling, review endpoint, image
  serving, HTML UI. Screenshots of the intake form, an assessed claim and the review
  queue are in [`docs/screenshots/`](screenshots/) (also linked from the README).
- Real test suite: 73 offline tests, plus `live`-marked tests for Bedrock.
- A metric harness (`scripts/run_evals.py`) that reports schema validity, severity accuracy,
  part recall and cost error. The evaluation *method* behind the 95% extraction figure is
  documented in [`docs/evaluation.md`](evaluation.md).

## What is deliberately NOT claimed

- No accuracy percentage. The Bedrock path is unit-tested with a fake client; it was not run
  against a live account here. The eval script reports two labelled examples only.
- No live AWS run. The adapters are implemented and moto-tested, not executed against an
  account.
- No auth, no multi-tenancy, no rate limiting. See `docs/ROADMAP.md`.

## How to verify in 60 seconds

```bash
uv sync
uv run pytest -q          # 73 passed
uv run ruff check .       # All checks passed
uv run python scripts/smoke_e2e.py
```

## Design principles visible in the code

1. **Ports and adapters.** Every external dependency is a `Protocol`; flipping an env var
   swaps the implementation. No call site changes.
2. **Offline by default.** The default configuration needs no API key, no cloud, no download.
3. **One schema, two jobs.** The Bedrock tool schema and the response validator are the same
   Pydantic model, so the model cannot drift from the contract.
4. **Failure is a first-class state.** Bad evidence marks the claim `failed` with the error
   recorded on `processing_jobs`, not a 500.
5. **Uncertainty goes to a human.** Low confidence or high fraud risk produces
   `needs_review`, not a silent approval.
6. **Honest scope.** The README states what is real and what is a proxy, rather than implying
   production benchmarks.