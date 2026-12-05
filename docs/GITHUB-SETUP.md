# GitHub repo metadata (paste into the repo's About / settings panel)

Set these in the browser: GitHub → repo → **About** (gear icon) and **Settings**.

## Description (About → Description)

```
Two-stage MLLM + LLM insurance claims assessment on Amazon Bedrock: Pydantic structured damage findings, fraud cross-checks against adjuster notes, and confidence-based human review. FastAPI + Step Functions + SQS behind ports-and-adapters.
```

Short variant if the field feels tight (GitHub allows ~350 chars):

```
Two-stage MLLM + LLM claims assessment on Amazon Bedrock — structured damage findings, fraud cross-checks, human-in-the-loop review. FastAPI, Step Functions, SQS.
```

## Topics (About → Topics)

```
fastapi
bedrock
mllm
llm
pydantic
structured-outputs
insurance
claims
fraud-detection
human-in-the-loop
llm-evals
aws
step-functions
sqs
serverless
python-312
ports-and-adapters
```

## Social preview (Settings → General → Social preview)

Add a fresh screenshot of the intake dashboard after the next UI change; it renders at
1280×640 in link unfurls. The previous screenshots were removed with the YOLO/CLIP UI.

## README badge already wired

`ci.yml` runs lint + pytest on Python 3.12, so the CI badge in the README goes green
after the first Actions run on `main`.