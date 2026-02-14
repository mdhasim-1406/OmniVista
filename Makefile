.PHONY: install run worker migrate migration test test-unit test-integration lint format clean seed

install:
	pip install -e ".[dev]"

run:
	uvicorn src.main:app --host 127.0.0.1 --port 8001 --reload

worker:
	python -m src.workers.manager

migrate:
	alembic upgrade head

migration:
	alembic revision --autogenerate -m "$(name)"

test:
	pytest -q --cov=src

test-unit:
	pytest -q tests/unit/

test-integration:
	pytest -q tests/integration/ -m integration

lint:
	ruff check src/ tests/
	mypy src/

format:
	ruff format src/ tests/

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .coverage htmlcov .pytest_cache .mypy_cache

seed:
	python scripts/seed.py
