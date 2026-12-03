# Contributing

Thanks for your interest. This is a reference implementation, so the bar is "clear and
correct" rather than "large".

## Getting started

```bash
uv sync --extra dev
uv run pytest
```

Read [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) for conventions, and
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) before changing structure.

## Ground rules

1. **Ports first.** New external dependencies become a `Protocol` plus adapters — never a
   direct import inside `api/`, `pipeline/steps.py` or `models.py`.
2. **Tests are offline by default.** Anything that downloads a model or hits the network is
   marked `@pytest.mark.slow`.
3. **TDD.** Write the failing test first; the diff should show it.
4. **Small commits**, imperative subject lines, no co-author trailers.
5. **No fabricated numbers.** Do not add accuracy or latency claims that are not backed by a
   runnable benchmark in this repo.

## Pull requests

- Keep the change focused; one concern per PR.
- Include tests for new behaviour and for the failure path.
- `uv run ruff check .` and `uv run pytest` must pass.
- Update the relevant file in `docs/` when behaviour or configuration changes.

## Reporting bugs

Open an issue with: what you ran, what you expected, what happened, and the
`processing_jobs.error` text from `GET /claims/{id}/status` if the claim failed.