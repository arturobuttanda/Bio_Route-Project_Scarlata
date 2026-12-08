# Auditoría Comparativa Final: `Proyecto_BioRoute` vs `Data_Mining_Project/Mineria_Datos`

**Fecha de auditoría:** 2026-12-08  
**Alcance:** Comparativa módulo por módulo (`backend/`, `frontend/`, `config/`, `docs/`, `outputs/corrida_final_bj/`, `data/`, `tests/`), verificación de integridad sobre artefactos DuckDB/JSON, inventario de datos faltantes y análisis de brechas técnicas.  
**Política de ingesta:** Cumplimiento estricto de *Blind Data Ingestion* (`Proyecto_BioRoute/AGENTS.md`) mediante inspección de esquemas, resúmenes JSON compactos y conteos agregados vía SQL.  
**Integridad del repositorio de referencia:** `Data_Mining_Project/Mineria_Datos` (remoto `Bio_Route-Project_Scarlata`) permaneció intacto durante toda la auditoría (uso exclusivo de lectura y del intérprete `.venv`).

---

## 1. Resumen Ejecutivo y Veredicto Objetivo

`Proyecto_BioRoute` representa una reestructuración arquitectónica de `Data_Mining_Project/Mineria_Datos` orientada a separar dominio, analítica, API web, herramientas CLI y vista estática (`backend/` + `frontend/`), incorporando mejoras funcionales sustanciales en el planificador interactivo y en el enrutamiento de itinerarios.

### Balance objetivo de cambios

- **Mejoras genuinas confirmadas:**
  1. **Arquitectura modular limpia:** Separación explícita en `backend/models/`, `backend/routing/`, `backend/sources/`, `backend/analytics/`, `backend/api/`, `backend/tools/` y `frontend/`, eliminando la mezcla entre scripts CLI, lógica HTTP y plantillas HTML que existía en `src/web/` y `src/core/`.
  2. **Planificador web con simulación dinámica (`frontend/route_requests.html`, `+487/-50` líneas):** Evoluciona de un selector estático de rutas a un simulador operativo con tráfico zonal cambiante cada 5 minutos (`trafficMultiplier`, `trafficSeconds`, botones `Avanzar 5 min` y `Reproducir`), seguimiento de viaje en curso con recálculo desde el siguiente cruce (`journey-follow`), y simulación horaria de demanda y despacho de flota con reutilización por ciclo ida/vuelta (`request-fleet`, `simulate-requests`).
  3. **Itinerarios con hora límite y desglose por tramo (`backend/analytics/service_query.py`, `+95/-19` líneas):** Añade los modelos `ItineraryStop`/`Itinerary`, `itinerary_details()`, `itinerary_request()`, `latest_departure()` (búsqueda regresiva que cruza fronteras horarias para cumplir una hora límite de llegada) y `answer_question()`.
  4. **Asistente estructurado con esquemas JSON (`backend/api/cube_assistant.py`):** Sustituye la generación libre por selección estricta sobre esquemas Pydantic (`Selection`, `Insights`) con Ollama (`/api/generate`, `qwen2.5:3b`, `temperature=0`, `seed=42`), añade intención de itinerarios Dijkstra (`route_answer`) y recomendación de planes factibles (`recommend_plan`), además de gráficas de barras CSS integradas en `frontend/dashboard.html` (`renderCharts`).
  5. **Rutas de salida desacopladas (`config/settings.py`):** `outputs_dir` apunta directamente a `base_dir / "outputs"` en lugar de `data/outputs`.

- **Paridad funcional confirmada:**
  - Los modelos multidimensionales (`backend/models/schemas.py`, `cubes.sql`), el motor de optimización (`NSGA-II`, `SPEA2`, búsqueda exacta, `Dijkstra` y restricción dura `1.5×`), los 16 módulos ETL en `backend/sources/`, las 13 consultas OLAP de `queries.py`, la configuración espacial (`config/spatial_params.yaml`) y los `44` artefactos de `outputs/` (incluyendo `outputs/corrida_final_bj/`, `outputs/comparacion_hospital_bj/`, `outputs/red_lineas_bj/` y `outputs/planificador_rutas_bj.html`) mantienen paridad exacta de resultados.

- **Regresiones, divergencias y huecos detectados:**
  1. **Divergencia de contrato en `backend/api/cube_assistant.py` y `dashboard.py`:** Respecto a `src/web/llm_assistant.py` y `src/web/dashboard.py`, se perdieron el endpoint `GET /api/assistant/status` (`check_llm_status`), el conmutador `use_llm` (modo *RAG-only* sin Ollama), la clase `LLMConfig` / `resolve_llm_config` (variables `LLM_API_URL`/`LLM_MODEL`/`LLM_API_KEY` y compatibilidad OpenAI `/v1/chat/completions`), y el límite `MAX_POST_BYTES = 32_768` con código `413` (reemplazado por `8192` bytes y HTTP `400`). Además, ante caída de Ollama (`ModelUnavailable`), las consultas OLAP devuelven HTTP `503` en vez de degradar a evidencia RAG directa, aunque `explain()`, `route_answer()` y `recommend_plan()` sí degradan de forma segura mediante `" ".join(facts[-2:])`.
  2. **Ausencia de pruebas unitarias para el asistente (`tests/`):** Existen `33/33` pruebas aprobadas en `8` archivos (vs `39` en `9` en `Mineria_Datos`), faltando la cobertura equivalente a `test_web_assistant.py` para `cube_assistant.py` y `/api/assistant` (brecha programada para cierre en el hito **R2** con `tests/test_cube_assistant.py`).
  3. **Faltantes críticos en `data/`:** `data/raw/` está vacío (`7` insumos ausentes) y en `data/processed/` faltan `historico.duckdb` (`133 MB`), `peatonal.graphml` (`34 MB`), `road_network_lscc.graphml` (`5.9 MB`), `benito_juarez_500m.osm.pbf` (`16 MB`), `bj_boundary.gpkg` y `access_candidates.json`. Esto impide re-ejecutar el ETL, `make planner` y `ridership_dashboard`, aunque no afecta al tablero OLAP ni al planificador HTML precompilado.
  4. **Higiene de formateo (`ruff`):** `ruff check .` pasa con `0` errores, pero `ruff format --check .` reporta `26` archivos por reformatear (`38` ya formateados), por lo que `make lint` falla en su segundo comando.

### Veredicto de preparación (*Readiness*)

**APROBADO PARA DEMOSTRACIÓN ACADÉMICA, ANALÍTICA OLAP Y CONSULTA EN VIVO (con reservas para reproducción *end-to-end* desde datos crudos).**  
`Proyecto_BioRoute` es plenamente operativo para servir el tablero OLAP + asistente LLM + cubo horario (`backend.api.dashboard` sobre `outputs/corrida_final_bj/`), utilizar el planificador offline interactivo (`outputs/planificador_rutas_bj.html`) y validar la lógica central mediante `pytest`. No es autosuficiente para reconstruir grafos o procesar aforos desde `data/raw/` hasta restituir los archivos omitidos en `data/`, y requiere añadir `tests/test_cube_assistant.py` para cerrar su cobertura de pruebas.

---

## 2. Matriz Comparativa Módulo por Módulo

| Módulo en `Proyecto_BioRoute` | Equivalente en `Mineria_Datos` | Delta de código / archivos | Detalle técnico observado | Veredicto |
|---|---|---|---|---|
| `backend/models/` (`schemas.py`, `cubes.sql`) | `src/core/schemas.py`, `src/analytics/cubes.sql` | `+0/-0` líneas (`44` y `49` líneas) | Extraídos a paquete propio sin alterar contratos Pydantic ni DDL de cubos DuckDB. | **Mejora estructural (paridad funcional)** |
| `backend/routing/` (`6` módulos: `engine.py`, `exploratory.py`, `hospital_batch.py`, `pilot.py`, `pipeline.py`, `prepare.py`) | `src/core/` (`8` módulos, incluyendo `schemas.py` y `pack_context.py`) | `+1/-1` a `+12/-11` por archivo | Refactor de imports hacia `backend.*` y reubicación de `schemas.py` y `pack_context.py`. Algoritmos `NSGA-II`, `SPEA2`, `Exact`, `Dijkstra` y tope `1.5×` intactos. | **Paridad + mejor modularización** |
| `backend/sources/` (`16` módulos ETL) | `src/etl/` (`16` módulos) | `12` idénticos; `4` con `+1/-1` a `+3/-3` | Solo actualización de imports `backend.*` en `access_review.py`, `build_pedestrian_network.py`, `finalize_access_review.py` y `pedestrian.py`. | **Paridad + mejor modularización** |
| `backend/analytics/` (`analytics.py`, `compare_runs.py`, `coverage_evidence.py`, `queries.py`, `service_query.py`) | `src/analytics/` | `service_query.py`: **`+95/-19`** (`278` vs `202` líneas); resto `0` a `+6/-6` | `service_query.py` incorpora `ItineraryStop`, `Itinerary`, `itinerary_details()`, `itinerary_request()`, `latest_departure()` (cruce de cambio horario) y `answer_question()`. `queries.py` (`154` líneas, 13 consultas) y `compare_runs.py` idénticos. | **Mejora confirmada** |
| `backend/api/cube_assistant.py` | `src/web/llm_assistant.py` | `+331/-579` (`349` vs `597` líneas) | **Divergencia arquitectónica:** `BioRoute` usa `/api/generate` con esquemas estrictos `Selection` e `Insights`, atajo por `QUERY_TERMS`, enrutamiento Dijkstra (`route_answer`) y recomendación SQL (`recommend_plan`). Pierde `LLMConfig`, env vars, soporte OpenAI y modo *RAG-only* (`use_llm=False`). | **Mixto: mejor enrutamiento/itinerarios; menor flexibilidad LLM** |
| `backend/api/dashboard.py` & `ridership_dashboard.py` | `src/web/dashboard.py` & `ridership_dashboard.py` | `dashboard.py`: `+41/-103` (`144` vs `206`); `ridership`: `+2/-2` | `dashboard.py` sirve `frontend/dashboard.html`, `route_places` en `/api/menu` y `network` para itinerarios; elimina `/api/assistant/status`, `MAX_POST_BYTES=32768` (usa `8192`) y código HTTP `413` (usa `400`). | **Divergencia de contrato API** |
| `backend/tools/` (`pack_context.py`, `route_requests.py`) | `src/core/pack_context.py`, `src/web/route_requests.py` | `pack_context`: `+7/-4`; `route_requests`: `+19/-9` | CLI separados del servidor HTTP. `route_requests.py` carga plantilla/JS desde `frontend/` y añade `road_class` por arista para el simulador de tráfico. | **Mejora estructural** |
| `frontend/dashboard.html` | `src/web/dashboard.html` | `+87/-200` (`204` vs `317` líneas) | Conserva cromática nativa azul marino/petróleo/ladrillo (`#102437`, `#005e54`, `#087f70`, `#a14432`, `#f4f7f8`). Añade gráficas de barras CSS (`renderCharts`) y ayuda de lugares (`route-help`); elimina chat multi-turno, *chips*, badge de estado LLM y selector de modelo. | **Divergencia de UI (simplificada con gráficas)** |
| `frontend/route_requests.html` & `fixed_network.js` | `src/web/route_requests.html` & `fixed_network.js` | `route_requests.html`: **`+487/-50`** (`1,096` vs `659`); `fixed_network.js`: `+7/-4` | Implementa tráfico dinámico zonal cada 5 min (`trafficMultiplier`, `trafficSeconds`, `Avanzar 5 min`, `Reproducir`), viaje simulado (`journey-follow`), despacho horario con flota finita (`request-fleet`, `simulate-requests`), y paleta semántica con naranja/ámbar (`#ed8a13`, `#de642c`, `#dc552c`, `#d49a16`). `fixed_network.js` persiste `edge_seconds` y exige `currentRoute?.eligible`. | **Mejora mayor confirmada** |
| `frontend/ridership_dashboard.html` | `src/web/ridership_dashboard.html` | `+0/-0` (`50` líneas) | Idéntica vista tabular para el histórico del Metro. | **Paridad** |
| `config/` (`settings.py`, `spatial_params.yaml`, `docker/`) | `config/` | `settings.py`: `+1/-1`; resto `+0/-0` | `outputs_dir` actualizado de `data_dir / "outputs"` a `base_dir / "outputs"`. Parámetros espaciales (`400 m`, `1.5×`, `EPSG:32614`) idénticos. | **Mejora confirmada** |
| `docs/` (`10` archivos) | `docs/` (`29` archivos) | Faltan `19` artefactos de `practica06_final/` | Documentación Markdown sincronizada (`backend/` en lugar de `src/`). No incluye los entregables compilados `.docx`/`.pdf`/`.pptx`/`.png` de `docs/entregables/practica06_final/`. | **Paridad documental (sin binarios finales)** |
| `outputs/corrida_final_bj/` y `outputs/` | `outputs/` | `44` archivos comunes; solo falta borrador `.pptx` | Mismos resultados DuckDB, Parquet, SQLite, HTML y JSON que la versión de referencia. | **Paridad total de corrida** |
| `tests/` (`8` archivos de prueba, `33` tests) | `tests/` (`9` archivos de prueba, `39` tests) | `test_service_query.py`: `+24/-3`; falta `test_web_assistant.py` | `33/33` pasan en `3.91 s`. Se amplió `test_service_query.py` para `itinerary_details` y `latest_departure`, pero no existe prueba para `cube_assistant.py`. | **Brecha crítica de cobertura (cierre en R2)** |

---

## 3. Verificación de Integridad de `outputs/corrida_final_bj/` y Salidas Asociadas

La inspección directa mediante Python, DuckDB (solo lectura) y modelos Pydantic confirma la integridad matemática y relacional completa de la corrida archivada:

### 3.1 Metadatos y tablas de `outputs/corrida_final_bj/pilot.duckdb`

- **Corrida registrada (`dim_run`):** `1` fila con `run_id = 8060b0ba42bb1775`, `demand_basis = "exploratory"`, `walk_access_equivalent_m = 400.0`, `access_profile = "distance"`.
- **Planes evaluados (`fact_plan`):** **`112` planes** totales, distribuidos simétricamente en **`56` nominales** y **`56` con demora simulada** (`1` `dijkstra`, `1` `exact`, `27` `nsga2` y `27` `spea2` por escenario). El **100% (`112/112`)** cumple `feasible = expected`.
- **Rutas por corredor (`fact_route`):** **`224` filas** (`112` planes × `2` corredores: `oeste-este` y `acceso-hospital`).
- **Puntos de interés (`dim_poi`):** **`427` POIs** (`370` `escuela`, `30` `metrobus`, `26` `metro`, `1` `hospital`).
- **Matriz de cobertura (`fact_coverage`):** **`47,824` filas** (`112 × 427`, consistencia exacta).
- **Vínculos parada–POI y cubos materializados:** `bridge_stop_poi` (`5,218` filas), `cube_coverage` / `coverage_rollup` (`1,120` filas cada una), `cube_feasibility` (`224` filas), `cube_methods` (`8` filas), `selected_plans` (`16` filas).

### 3.2 Métricas clave verificadas (`pilot.duckdb` y `pilot_summary.json`)

| Plan (`plan_id`) | Escenario | Método | Cobertura (`coverage_pct`) | Tiempo medio (`mean_time_s`) | Traslape (`overlap_m`) | Factibilidad (`feasible/expected`) | Razón máx. (`max_ratio`) |
|---|---|---|---:|---:|---:|---:|---:|
| `nominal:dijkstra:None:0-0` | `nominal` | `dijkstra` | `3.981%` (`17/427`) | `549.25 s` | `0.0 m` | `2/2` | `1.0000` |
| `demora_simulada:dijkstra:None:0-0` | `demora_simulada` | `dijkstra` | `3.981%` (`17/427`) | `552.36 s` | `0.0 m` | `2/2` | `1.0075` |
| `nominal:nsga2:42:1-1` | `nominal` | `nsga2` | **`12.881%`** (`55/427`, `+3.24×`) | `689.23 s` | `0.0 m` | `2/2` | **`1.4572`** |
| `demora_simulada:nsga2:42:1-1` | `demora_simulada` | `nsga2` | **`12.881%`** (`55/427`) | `691.64 s` | `0.0 m` | `2/2` | **`1.4572`** |

- El máximo global de `scenario_s / reference_s` entre todos los planes factibles es **`1.4572`** (`<= 1.50`), confirmando **`0` excesos** sobre el límite operativo.

### 3.3 Cubo de servicio, red de líneas y evaluación RAG

- **`outputs/corrida_final_bj/servicio.duckdb`:** Tabla base `service_hour` y vista `cube_service` con **`95` franjas línea-hora** (`5` líneas × `19` horas continuas de `05:00` a `23:00`).
- **`outputs/red_lineas_bj/red_ejemplo.json`:** Validado sin errores mediante `ServiceNetwork.model_validate_json()` (`version = 566091fe53dbc2ab`, **`5` líneas** —*Acceso al hospital*, *Corredor escolar*, *Conexión con el Metro*, *Conexión con Metrobús*, *Escuela y transporte*— y **`50` lugares** indexados).
- **`outputs/corrida_final_bj/evaluacion_rag_12.json`:** **`12/12` pruebas aprobadas (`passed = 12, total = 12`)** de `Q01_limite_nominal` a `Q12_datos_insuficientes`, ancladas a `run_id = 8060b0ba42bb1775` y `plan_id = nominal:nsga2:42:1-1` (incluye verificación de paridad de itinerario `Miguel Laurent → Hospital General Xoco · 07:00 · 10.2 min`).
- **`outputs/corrida_final_bj/evidencia/consultas_summary.json`:** Confirma la malla espacial de **`106` celdas de `500 m`** (`427` elegibles, `55` cubiertos, `max_gap = 13` en una celda) y las brechas por equipamiento (`hospital`: `100.0%` [1/1], `metro`: `34.62%` [9/26], `metrobus`: `16.67%` [5/30], `escuela`: `10.81%` [40/370]).
- **`data/processed/bj_catalog.duckdb`:** Presente e íntegra (`dim_poi`: `371`, `dim_stop_candidate`: `56`, `source_audit`: `6` fuentes oficiales).

---

## 4. Inventario Explícito de Archivos Faltantes en `data/` y su Impacto Real

| Carpeta | Presente en `Proyecto_BioRoute/data/` | Faltante respecto a `Mineria_Datos/data/` | Tamaño faltante |
|---|---|---|---:|
| `data/raw/` | Vacío (solo `.gitkeep`) | `afluencia_metro_20261119.csv` (`21M`), `alcaldias_marco_2020.zip` (`193K`), `escuelas_privadas_cdmx.zip` (`255K`), `escuelas_publicas_cdmx.zip` (`145K`), `hospitales_cdmx.csv` (`6.2K`), `metrobus_estaciones_lineas.zip` (`51K`), `metro_estaciones_lineas.zip` (`42K`) — **7 archivos** | `~22 MB` |
| `data/interim/` | Vacío (solo `.gitkeep`) | Ninguno (también vacío en `Mineria_Datos`) | `0 B` |
| `data/processed/` | `bj_catalog.duckdb` (`1.8M`), `bj_catalog_summary.json` (`4.4K`), `afluencia_357c406ceadd_summary.json` (`621B`), `peatonal.summary.json` (`1.1K`) | `historico.duckdb` (`133M`), `peatonal.graphml` (`34M`), `benito_juarez_500m.osm.pbf` (`16M`), `road_network_lscc.graphml` (`5.9M`), `access_candidates.json` (`354K`), `bj_boundary.gpkg` (`100K`), `baseline_od_routes.parquet` (`16K`), `peatonal.etl.summary.json` (`1.8K`), `benito_juarez_500m.osm.summary.json` (`554B`), `access_candidates.summary.json` (`517B`), `network_summary.json` (`428B`) — **11 archivos** | `~190 MB` |

### Impacto operativo real

- **Flujos que FALLAN en el estado actual:**
  1. **Tablero histórico del Metro (`backend.api.ridership_dashboard`):** Falla por ausencia de `data/processed/historico.duckdb` (`133 MB`).
  2. **Regeneración del planificador (`make planner` / `backend.tools.route_requests`):** Falla al exigir `--road` (`road_network_lscc.graphml`), `--walk` (`peatonal.graphml`), `--medical-pbf` (`benito_juarez_500m.osm.pbf`) y `--boundary` (`bj_boundary.gpkg`).
  3. **Reconstrucción ETL desde cero (`backend.sources.cdmx_catalog`, `ridership`, `extract_benito_juarez_pbf`, `build_pedestrian_network`):** Imposible sin los `7` archivos de `data/raw/` y el `.osm.pbf`.
  4. **Re-ejecución del pipeline de grafos reales (`backend.routing.pipeline`, `prepare`, `exploratory`, `access_candidates`):** Bloqueada sin `road_network_lscc.graphml`, `peatonal.graphml` y `access_candidates.json`.

- **Flujos que FUNCIONAN limpiamente sin cambios:**
  1. **Tablero OLAP, asistente Ollama, itinerarios y servicio (`make dashboard` / `python -m backend.api.dashboard`):** Opera al 100% sobre `outputs/corrida_final_bj/pilot.duckdb`, `servicio.duckdb`, `outputs/comparacion_hospital_bj/index.html` y `outputs/red_lineas_bj/red_ejemplo.json`.
  2. **Planificador interactivo offline (`outputs/planificador_rutas_bj.html`):** El HTML compilado es autocontenido (embebe grafo vial, POIs, líneas de transporte, Leaflet y `fixed_network.js`), por lo que ejecuta tráfico en bloques de 5 min y simulación de flota directamente en navegador.
  3. **Catálogo espacial y resúmenes (`data/processed/bj_catalog.duckdb` y `*.summary.json`):** Consultables directamente para auditoría y evidencia.
  4. **Suite de pruebas (`pytest`):** Las `33` pruebas actuales usan fixtures sintéticos en memoria/temporales y pasan en su totalidad (`33/33`).

---

## 5. Huecos Detectados y Estado de Mitigación

1. **Ausencia de `tests/test_cube_assistant.py` (Severidad: Alta — En mitigación en R2):**
   - `Proyecto_BioRoute/tests/` no cubre `backend/api/cube_assistant.py` ni el endpoint `POST /api/assistant` de `backend/api/dashboard.py`.
   - **Acción:** El hito **R2** incorpora `Proyecto_BioRoute/tests/test_cube_assistant.py` cubriendo selección OLAP por catálogo, itinerarios Dijkstra (salida dada y llegada límite), recomendación de planes factibles, degradación segura ante indisponibilidad de Ollama (`ModelUnavailable`) e integración HTTP.

2. **Estado de `ruff check .` vs `ruff format --check .` (Severidad: Media — Documentada):**
   - `ruff check .` reporta **`0` errores** en todo `Proyecto_BioRoute`.
   - `ruff format --check .` reporta **`26` archivos por reformatear** (`38` ya conformes), lo que provoca que la regla `lint` del `Makefile` retorne código distinto de cero. Se recomienda no aplicar reformateo masivo fuera de los archivos en edición activa, pero exigir `ruff check` + `ruff format --check` limpios sobre todo código nuevo.

3. **Diferencias menores y detalle de código en `cube_assistant.py` / `dashboard.py` (Severidad: Baja-Media):**
   - En `backend/api/cube_assistant.py:274` existe una errata tipográfica menor (`"cobertura de..."` en minúscula tras punto seguido en `recommend_plan()`).
   - La eliminación de `/api/assistant/status`, `use_llm`, `LLMConfig` (soporte env/OpenAI) y el tope de `8192` bytes (HTTP `400` vs `32_768` / `413`) reduce la interoperabilidad del tablero respecto a `Mineria_Datos` y obliga a contar con Ollama activo para consultas OLAP vía asistente (aunque las tablas OLAP directas vía `/api/query` siguen funcionando sin LLM).

4. **Aclaración explícita sobre paleta visual en `frontend/` (Severidad: Informativa):**
   - `frontend/dashboard.html` **conserva su paleta nativa** en azul marino, verde petróleo y ladrillo (`#102437`, `#005e54`, `#087f70`, `#a14432`, `#f4f7f8`).
   - La nueva paleta naranja/ámbar/coral (`#ed8a13`, `#de642c`, `#dc552c`, `#d49a16`, `#b66a00`) proviene específicamente de **`frontend/route_requests.html`** (marcadores de Metro/Hospitales y escala de tráfico zonal). Esta distinción debe mantenerse explícita tanto en la presentación Editorial v2 como en las notas de QA visual.

5. **Confirmación de integridad del repositorio Git de referencia:**
   - `git -C Data_Mining_Project/Mineria_Datos status --short` conserva exactamente su estado inicial previo a la auditoría (`M CONTEXT.md`, `M src/web/dashboard.html`, `M src/web/dashboard.py`, `?? src/web/llm_assistant.py`, `?? tests/test_web_assistant.py`), sin ninguna escritura sobre `Bio_Route-Project_Scarlata`.
