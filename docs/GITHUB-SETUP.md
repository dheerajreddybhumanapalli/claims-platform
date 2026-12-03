# GitHub repo metadata (paste into the repo's About / settings panel)

Set these in the browser: GitHub → repo → **About** (gear icon) and **Settings**.

## Description (About → Description)

```
AI-powered insurance claims assessment: hybrid YOLOv8 + ViT damage detection, automated claim summaries, and an AWS-ready serverless pipeline (S3/SQS/Step Functions/SageMaker) behind ports-and-adapters.
```

Short variant if the field feels tight (GitHub allows ~350 chars):

```
AI claims assessment platform — hybrid YOLOv8 + ViT damage detection, LLM claim summaries, and a local/AWS-swappable serverless pipeline. FastAPI + SageMaker + Step Functions.
```

## Topics (About → Topics)

```
fastapi
computer-vision
yolo
vit
clip
llm
insurance
claims
aws
sagemaker
step-functions
serverless
mlops
python-312
ports-and-adapters
```

## Social preview (Settings → General → Social preview)

Upload `docs/screenshots/dashboard.png`. It renders at 1280×640 in link unfurls.

## README badge already wired

`ci.yml` runs lint + pytest on Python 3.12, so the CI badge in the README goes green
after the first Actions run on `main`.