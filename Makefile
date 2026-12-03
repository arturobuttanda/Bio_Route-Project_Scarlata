.PHONY: setup install dashboard planner run-pipeline map docker-up docker-down test lint pack-context clean

ifeq ($(OS),Windows_NT)
	VENV_BIN := .venv/Scripts
	PYTHON_BIN := $(VENV_BIN)/python.exe
	PYTEST_BIN := $(VENV_BIN)/pytest.exe
	RUFF_BIN := $(VENV_BIN)/ruff.exe
	PYTHON ?= python
	RM_RF := $(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True) for p in map(pathlib.Path, ['__pycache__', '.pytest_cache', 'context_pack.md'])]"
else
	VENV_BIN := .venv/bin
	PYTHON_BIN := $(VENV_BIN)/python
	PYTEST_BIN := $(VENV_BIN)/pytest
	RUFF_BIN := $(VENV_BIN)/ruff
	PYTHON ?= python3
	RM_RF := rm -rf __pycache__ .pytest_cache context_pack.md
endif

UV ?= uv
COMPOSE ?= $(shell command -v docker >/dev/null 2>&1 && echo "docker compose" || echo "podman compose")

setup:
	@echo "==> Configurando entorno virtual (Python 3.11) e instalando dependencias con uv..."
	$(UV) venv --python 3.11 .venv
	$(UV) pip install --python $(PYTHON_BIN) -r requirements.txt
	$(UV) pip install --python $(PYTHON_BIN) -e .

install:
	@echo "==> Instalando dependencias con pip..."
	$(PYTHON_BIN) -m pip install -r requirements.txt
	$(PYTHON_BIN) -m pip install -e .

dashboard:
	@echo "==> Iniciando tablero local OLAP + Oferta y demanda por hora (http://127.0.0.1:8765)..."
	$(PYTHON_BIN) -m src.web.dashboard outputs/corrida_final_bj/pilot.duckdb --port 8765 --service-db outputs/corrida_final_bj/servicio.duckdb --comparison outputs/comparacion_hospital_bj/index.html

planner:
	@echo "==> Regenerando planificador interactivo offline..."
	$(PYTHON_BIN) -m src.web.route_requests --run outputs/corrida_final_bj --output outputs/planificador_rutas_bj.html

run-pipeline:
	@echo "==> Ejecutando pipeline legado (Ingesta -> Demanda -> NSGA-II -> Mapa)..."
	$(PYTHON_BIN) -m src.legacy.graph.builder
	$(PYTHON_BIN) -m src.legacy.demand.pipeline
	$(PYTHON_BIN) -m src.legacy.optimization.pipeline
	$(PYTHON_BIN) -m src.legacy.export.quick_map

map:
	@echo "==> Regenerando mapa interactivo HTML legado..."
	$(PYTHON_BIN) -m src.legacy.export.quick_map

docker-up:
	$(COMPOSE) -f docker/docker-compose.yml up -d

docker-down:
	$(COMPOSE) -f docker/docker-compose.yml down

test:
	$(PYTEST_BIN) -v

lint:
	$(RUFF_BIN) check .
	$(RUFF_BIN) format --check .

pack-context:
	$(PYTHON_BIN) scripts/pack_context.py

clean:
	$(RM_RF)
