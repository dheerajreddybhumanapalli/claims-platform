# Reviewer's guide (5 minutes)

You are a hiring manager or engineer evaluating this repo. Read this first, then
`docs/ARCHITECTURE.md` if you want depth.

## What to look at, in order

| # | File | Why it matters |
|---|---|---|
| 1 | `src/claims/vision/hybrid.py` | The core idea: propose regions, then score each crop. 55 lines, no magic. |
| 2 | `src/claims/pipeline/steps.py` | The whole business process, readable in one screen. |
| 3 | `src/claims/pipeline/local.py` vs `stepfunctions.py` | Same interface, two execution models. This is the design bet. |
| 4 | `src/claims/api/routers/claims.py` | Input validation, 201/409/404/202, polling contract. |
| 5 | `tests/test_pipeline.py` | Happy path *and* failure path, with job state assertions. |
| 6 | `infra/stepfunctions/claims.asl.json` | The AWS state machine, mirroring the local step order. |

## What is genuinely implemented

- Real CLIP ViT inference on CPU (`openai/clip-vit-base-patch32`), zero-shot severity.
- Real YOLOv8 support via `ultralytics`, opt-in because COCO weights cannot detect roof damage.
- Real S3 and SQS adapters, verified against `moto`.
- Real Step Functions execution start, verified against `moto`.
- Real FastAPI app: multipart upload, background worker, polling, image serving, HTML UI.
- Real test suite: 53 offline tests + 3 slow tests that download and run CLIP.

## What is deliberately NOT claimed

- No accuracy percentage. CLIP zero-shot is an untrained proxy; no labelled set was used.
- No live AWS run. The adapters are implemented and moto-tested, not executed against an account.
- No auth, no multi-tenancy, no rate limiting. See `docs/ROADMAP.md`.

## How to verify in 60 seconds

```bash
uv sync
uv run pytest -q          # 53 passed
uv run ruff check .       # All checks passed
```

## Design principles visible in the code

1. **Ports and adapters.** Every external dependency is a `Protocol`; flipping an env var
   swaps the implementation. No call site changes.
2. **Offline by default.** The default configuration needs no API key, no cloud, no download.
3. **Failure is a first-class state.** Bad image bytes mark the claim `failed` with the error
   recorded on `processing_jobs`, not a 500.
4. **Honest scope.** The README states what is real and what is a proxy, rather than implying
   production benchmarks.