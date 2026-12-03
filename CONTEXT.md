# Contexto del piloto de movilidad

- Benito Juárez, CDMX. Repositorio compacto de **6 carpetas** (`config/`, `data/`, `docs/`, `outputs/`, `src/`, `tests/`) compatible con Linux (Fedora) y Windows (Python 3.11 + `uv` + `Makefile`).
- Arquitectura activa en `src/`: `etl/` (OSM peatonal, catálogo CDMX, accesos, afluencia Metro), `core/` (motor, optimizador NSGA-II/SPEA2, runners), `analytics/` (DuckDB `cubes.sql`, 13 consultas OLAP, RAG, `cube_service`, brechas) y `web/` (dashboards, planificador offline con Leaflet, `fixed_network.js`).
- Corrida oficial limpia (`outputs/corrida_final_bj/`, `run_id=8060b0ba42bb1775`): variante hospital lateral, 112 planes, NSGA-II 55/427 (12.88%, 689.23 s) vs Dijkstra 17/427 (3.98%, 549.25 s), 0 excesos >1.5×, 13 consultas OLAP, 106 celdas.
- Planificador `outputs/planificador_rutas_bj.html` (`make planner`): Leaflet offline, importar/exportar red JSON, demanda horaria persistida ida/vuelta. Tablero (`make dashboard`): 13 consultas OLAP + oferta/demanda por hora.
- Calidad verificada: pruebas 100% en verde (`pytest`), `ruff check` 0 errores, 12/12 RAG PASS (`evaluacion_rag_12.json`). Blind Data: usar solo esquemas y resúmenes JSON.
