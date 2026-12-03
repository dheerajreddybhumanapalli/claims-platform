# Development

## Requirements

- Python **3.12** (pinned in `.python-version`)
- [uv](https://docs.astral.sh/uv/) for dependency management
- ~4 GB free disk for the PyTorch/transformers stack; ~600 MB more for the CLIP weights

## Setup

```bash
uv sync                 # install runtime + dev dependencies into .venv
uv run pytest           # verify the suite is green before you start
```

## Everyday commands

```bash
uv run uvicorn claims.api.main:app --reload     # API + UI on :8000
uv run pytest                                   # offline suite
uv run pytest -m slow                           # real CLIP + smoke
uv run pytest tests/test_api.py -k duplicate    # single test
uv run ruff check .                             # lint
uv run ruff format .                            # format
```

A `Makefile` wraps the common ones: `make test`, `make lint`, `make run`, `make smoke`.

## Configuration

Settings come from `CLAIM_*` environment variables (see `.env.example`). Copy it to `.env`
to override defaults; the app runs with no `.env` at all.

The two knobs you will most often flip:

```bash
CLAIM_VISION_BACKEND=mock   # skip the 600MB CLIP download, deterministic detector
CLAIM_SUMMARY_BACKEND=openai CLAIM_OPENAI_API_KEY=sk-...   # LLM-polished summaries
```

## Project conventions

- **Ports first.** A new external dependency is a `Protocol` in `base.py` plus adapters. Never
  import boto3, torch or transformers inside `api/`, `pipeline/steps.py` or `models.py`.
- **Type hints everywhere.** `Mapped[...]` for ORM columns, Pydantic models at the boundary.
- **Tests are offline by default.** Anything that downloads a model or hits the network is
  marked `@pytest.mark.slow`.
- **Small commits.** One logical change per commit, message in imperative mood.

## Adding a new adapter

Example: adding a `RedisQueue`.

1. Create `src/claims/queue/redis.py` with a class implementing
   `publish(claim_id: str) -> None` and `consume() -> str | None`.
2. Add a branch in `src/claims/queue/__init__.py::build_queue`.
3. Add `CLAIM_QUEUE_BACKEND=redis` handling and a `redis_queue_url` setting in `config.py`.
4. Add `tests/test_queue.py::test_redis_fifo` (mark `slow` if it needs a server).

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
causes: non-image bytes in an upload, an unreadable storage key, or a missing model download.

## Releasing

1. `uv run pytest && uv run ruff check .`
2. Bump `version` in `pyproject.toml`.
3. Tag: `git tag -a v0.2.0 -m "v0.2.0" && git push --tags`