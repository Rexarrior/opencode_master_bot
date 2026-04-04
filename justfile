default:
    @just --list

test:
    pytest tests/ -v --cov=src/bot --cov-report=term-missing

lint:
    ruff check src/ tests/

format:
    ruff format src/ tests/

typecheck:
    mypy src/bot

run:
    python -m src.bot
