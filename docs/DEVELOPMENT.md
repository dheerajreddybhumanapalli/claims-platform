# Development

## Requirements

- Python **3.12** (pinned in `.python-version`)
- [uv](https://docs.astral.sh/uv/) for dependency management
- No model downloads and no AWS account are needed for the default workflow

## Setup

```bash
uv sync                 # install runtime + dev dependencies into .venv
uv run pytest           # verify the suite is green before you start
```

## Everyday commands

```bash
uv run uvicorn claims.api.main:app --reload     # API + UI on :8000
uv run pytest                                   # offline suite
uv run pytest -m live                           # Bedrock tests (needs credentials)
uv run pytest tests/test_api.py -k review       # single test
uv run ruff check .                             # lint
uv run ruff format .                            # format
uv run python scripts/smoke_e2e.py              # end-to-end offline smoke
uv run python scripts/run_evals.py              # eval harness on labelled examples
```

A `Makefile` wraps the common ones: `make test`, `make lint`, `make run`, `make smoke`.

## Configuration

Settings come from `CLAIM_*` environment variables (see `.env.example`). Copy it to `.env`
to override defaults; the app runs with no `.env` at all.

The knobs you will most often flip:

```bash
CLAIM_ASSESSMENT_BACKEND=bedrock   # stage 1 MLLM
CLAIM_ADJUDICATOR_BACKEND=bedrock  # stage 2 LLM
CLAIM_REVIEW_CONFIDENCE=0.75       # below this, a human reviews the claim
```

## Project conventions

- **Ports first.** A new external dependency is a `Protocol` in `base.py` plus adapters. Never
  import boto3 inside `api/`, `pipeline/steps.py` or `models.py`.
- **Type hints everywhere.** `Mapped[...]` for ORM columns, Pydantic models at the boundary.
- **Tests are offline by default.** Anything that calls AWS is marked `@pytest.mark.live`.
- **Small commits.** One logical change per commit, message in imperative mood.

## Adding a new adapter

Example: adding a `RedisQueue`.

1. Create `src/claims/queue/redis.py` with a class implementing
   `publish(claim_id: str) -> None` and `consume() -> str | None`.
2. Add a branch in `src/claims/queue/__init__.py::build_queue`.
3. Add `CLAIM_QUEUE_BACKEND=redis` handling and a `redis_queue_url` setting in `config.py`.
4. Add `tests/test_queue.py::test_redis_fifo` (mark `live` if it needs a server).

No other file changes. That is the point of the design.

## Adding a pipeline step

1. Write `step_<name>(session, claim, *deps) -> None` in `pipeline/steps.py`.
2. Call it from `LocalWorkflow.run_claim` in the right order.
3. Add a task state to `infra/stepfunctions/claims.asl.json` for the AWS path.
4. Test the step directly, then test it through `run_claim`.

## Debugging a failed claim

```bash
curl -s http://127.0.0.1:8000/claims/<id>/status | python -m json.tool
```

`job.error` carries the exception type and message. The claim status will be `failed`. Common
causes: non-image bytes in an upload, an unreadable storage key, an unsupported evidence
type, or a Bedrock model that returned output failing Pydantic validation twice.

## Releasing

1. `uv run pytest && uv run ruff check .`
2. Bump `version` in `pyproject.toml`.
3. Tag: `git tag -a v0.2.0 -m "v0.2.0" && git push --tags`