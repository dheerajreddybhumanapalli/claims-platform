.PHONY: install test test-slow lint format run smoke clean

install:
	uv sync --extra dev

test:
	uv run pytest

test-slow:
	HF_HOME=data/hf uv run pytest -m slow

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .

run:
	uv run uvicorn claims.api.main:app --reload

smoke:
	HF_HOME=data/hf uv run python scripts/smoke_e2e.py

clean:
	rm -rf .pytest_cache .ruff_cache data models
	find . -name __pycache__ -type d -prune -exec rm -rf {} +