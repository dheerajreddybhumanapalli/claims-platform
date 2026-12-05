.PHONY: install test test-live lint format run smoke clean

install:
	uv sync --extra dev

test:
	uv run pytest

test-live:
	uv run pytest -m live

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .

run:
	uv run uvicorn claims.api.main:app --reload

smoke:
	uv run python scripts/smoke_e2e.py

clean:
	rm -rf .pytest_cache .ruff_cache data
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
