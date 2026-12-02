.PHONY: setup install run-pipeline map docker-up docker-down test lint pack-context clean

PYTHON ?= python

setup:
	@echo "==> Configurando entorno virtual e instalando dependencias con uv..."
	$(PYTHON) -m uv venv --python 3.11 .venv
	$(PYTHON) -m uv pip install -r requirements.txt --python .venv/Scripts/python.exe
	$(PYTHON) -m uv pip install -e . --python .venv/Scripts/python.exe

install:
	@echo "==> Instalando dependencias con pip..."
	pip install -r requirements.txt
	pip install -e .

run-pipeline:
	@echo "==> Ejecutando pipeline completo (Ingesta -> Demanda -> NSGA-II -> Mapa)..."
	.venv/Scripts/python -m src.graph.builder
	.venv/Scripts/python -m src.demand.pipeline
	.venv/Scripts/python -m src.optimization.pipeline
	.venv/Scripts/python -m src.export.quick_map

map:
	@echo "==> Regenerando mapa interactivo HTML..."
	.venv/Scripts/python -m src.export.quick_map

docker-up:
	docker compose -f docker/docker-compose.yml up -d

docker-down:
	docker compose -f docker/docker-compose.yml down

test:
	.venv/Scripts/pytest -v

lint:
	.venv/Scripts/ruff check .
	.venv/Scripts/ruff format --check .

pack-context:
	$(PYTHON) pack_context.py

clean:
	rm -rf __pycache__ .pytest_cache context_pack.md
