PYTHON ?= python3
UV ?= uv
VENV ?= .venv
VENV_PYTHON := $(VENV)/bin/python

.PHONY: setup check-env validate prepare test lint typecheck format check clean-generated

setup:
	$(UV) sync --extra dev

check-env:
	$(PYTHON) scripts/check_environment.py

validate:
	$(VENV_PYTHON) -m supply_chain_contagion validate --config configs/baseline.toml

prepare:
	$(VENV_PYTHON) -m supply_chain_contagion prepare --config configs/baseline.toml

test:
	$(VENV_PYTHON) -m pytest

lint:
	$(VENV_PYTHON) -m ruff check .

typecheck:
	$(VENV_PYTHON) -m mypy src

format:
	$(VENV_PYTHON) -m ruff format .

check: lint typecheck test

clean-generated:
	$(PYTHON) -c 'from pathlib import Path; [p.unlink() for d in ("data/interim", "data/processed", "outputs/figures", "outputs/tables") for p in Path(d).glob("*") if p.is_file() and p.name not in {"README.md", ".gitkeep"}]'
