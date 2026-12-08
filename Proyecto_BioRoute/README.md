# BioRoute · Planeación de movilidad en Benito Juárez

BioRoute integra fuentes públicas de movilidad, análisis OLAP y un piloto exploratorio de rutas en Benito Juárez, CDMX. Incluye un planificador offline con Leaflet, simulación de tráfico y demanda, un tablero DuckDB y un asistente local con Ollama.

La corrida archivada 8060b0ba42bb1775 y las simulaciones interactivas representan ejercicios distintos. Los horarios, la demanda y el tráfico del planificador son supuestos de simulación. La cobertura peatonal y los accesos requieren validación en campo.

## 🚀 Guía de Instalación Rápida

### Opción A: Con `pip` estándar (Recomendada para compartir)
Requiere **Python 3.11+**:

```bash
# 1. Crear entorno virtual
python -m venv .venv

# 2. Activar entorno virtual
# En Windows (PowerShell):
.venv\Scripts\Activate.ps1
# En Linux/Mac:
source .venv/bin/activate

# 3. Instalar dependencias exactas
pip install -r requirements.txt

# 4. Instalar el paquete en modo editable
pip install -e .
```

### Opción B: Con `uv` (Ultra rápido)
```bash
python -m uv venv --python 3.11 .venv
python -m uv pip install -r requirements.txt --python .venv/Scripts/python.exe
python -m uv pip install -e . --python .venv/Scripts/python.exe
```

---

## Ejecutar BioRoute

Con Python 3.11 y las dependencias instaladas:

```powershell
python -m backend.api.dashboard outputs/corrida_final_bj/pilot.duckdb --port 8765 --service-db outputs/corrida_final_bj/servicio.duckdb --comparison outputs/comparacion_hospital_bj/index.html
```

Abre el tablero en http://127.0.0.1:8765. Para usar el asistente, inicia Ollama con qwen2.5:3b disponible. El planificador offline ya generado se abre desde `outputs/planificador_rutas_bj.html`. También puedes iniciar el tablero con `make dashboard`. Abre la sandbox con chat en http://127.0.0.1:8765/sandbox. Para habilitar la vista Metro con una base histórica ubicada fuera del proyecto, agrega `--metro-db RUTA_A_HISTORICO_DUCKDB` al comando de inicio.

## Piloto de planeación urbana

El piloto aplica el límite de 1.5× por corredor con Dijkstra nominal como referencia. Evalúa cierres y demoras, compara Dijkstra, NSGA-II y SPEA2 sobre los mismos candidatos de parada y contabiliza una sola vez el peso de cada punto cubierto a 400 m caminables. El tiempo por ahora usa segundos viales y excluye demoras de ascenso y descenso.

Con Python 3.11 y las dependencias instaladas desde este repositorio:

```powershell
python -m backend.routing.pipeline --synthetic --output .pilot-demo
python -m backend.routing.pipeline --output .pilot-demo --question "¿Cómo funciona la cobertura?"
```

El resultado incluye `mapa.html`, `pilot.duckdb`, hechos Parquet, `manifest.json`, `pilot_summary.json` y el corpus SQLite. Los resultados de esta demostración pertenecen a una red artificial. El mapa usa los extremos de las aristas como trazado esquemático.

Para incluir evidencia de los resúmenes ETL/perfiles en el índice RAG (sin cargar CSV ni exponer datos crudos), añade los JSON compactos al crear la corrida:

```powershell
python -m backend.routing.pipeline --synthetic --output .pilot-demo `
  --evidence-summary data/processed/afluencia_357c406ceadd_summary.json `
  --evidence-summary outputs/perfiles_metro_2025/profiles_summary.json `
  --evidence-summary data/processed/bj_catalog_summary.json
```

El RAG recupera esos documentos como contexto y las respuestas sobre cobertura, factibilidad, cambios y métodos consultan vistas SQL parametrizadas. Los resúmenes de afluencia corresponden a toda la red del Metro CDMX; no representan demanda local de Benito Juárez ni se suman a la cobertura sintética del piloto.

Para consultar cifras, copia un `run_id` y un `plan_id` de `pilot_summary.json`:

```powershell
python -m backend.routing.pipeline --output .pilot-demo --question "¿Cuántos corredores son factibles y qué porcentaje se cubre?" --run-id ID_CORRIDA --plan-id ID_PLAN
```

Las cifras se obtienen de SQL parametrizado. Las explicaciones citan fragmentos recuperados del corpus. Si el equipo tiene Ollama local y un modelo ya instalado, puede pasar `--model NOMBRE` para generar explicaciones a partir de esos fragmentos. Si falla el servicio local, la consulta muestra la evidencia textual.

Las preguntas históricas pasan a consultas SQL fijas del cubo de Metro cuando se proporciona su base. Por ejemplo:

```powershell
python -m backend.routing.pipeline --output .pilot-demo --ridership-db data/processed/historico.duckdb `
  --question "Muestra la tendencia mensual de afluencia del Metro en 2025"
python -m backend.routing.pipeline --output .pilot-demo --catalog-db data/processed/bj_catalog.duckdb `
  --question "¿Cuántas escuelas públicas hay en BJ?"
```

También están disponibles `totales_linea`, `ranking_estaciones` y `perfil_anual` desde `backend.sources.ridership_queries`. El perfil requiere año; las demás aceptan `--ridership-year`, `--ridership-month`, `--ridership-line` y `--ridership-snapshot`. Si hay varias instantáneas, el RAG pide que se elija una explícitamente. Para el catálogo local se habilitan conteos y búsquedas sin exponer coordenadas; estaciones se reportan como candidatas y con acceso pendiente de verificar.

### Consultas OLAP y tablero

Las diez consultas disponibles son `cobertura`, `comparacion`, `sin_servicio`, `factibilidad`, `margen`, `cambio_cobertura`, `traslape`, `paradas`, `mas_rapido` y `estabilidad`. Se pueden ejecutar desde Python o abrir en un tablero local (solo escucha en `127.0.0.1`):

```powershell
python -m backend.analytics.queries .pilot-demo/pilot.duckdb cobertura --run-id ID_CORRIDA --scenario nominal
python -m backend.api.dashboard .pilot-demo/pilot.duckdb
python -m backend.api.ridership_dashboard data/processed/historico.duckdb
```

El tablero de afluencia incluye tendencia mensual y tablas por línea/estación; ambos tableros solo escuchan en loopback. El modelo y los granos de cada hecho se describen en [`docs/ARQUITECTURA_CUBO_RAG.md`](docs/ARQUITECTURA_CUBO_RAG.md), que también lista los parámetros operativos que requieren confirmación antes de interpretar resultados locales. El histórico de Metro usa su propia base y su propio esquema; no debe combinarse con el cubo de rutas.

Para ubicar brechas académicas, consulta [`docs/RUBRICA_PRACTICA6.md`](docs/RUBRICA_PRACTICA6.md), el [borrador del reporte final](docs/REPORTE_FINAL_BORRADOR.md), el [guion de 12 diapositivas](docs/PRESENTACION_GUION.md) y el [borrador editable PPTX](outputs/presentacion_borrador/presentacion_benito_juarez_borrador_v2.pptx). Distinguen evidencia disponible, resultados heredados y datos aún pendientes de validación local.

### Preparar una corrida con datos de Benito Juárez

Antes de anclar POI/transporte, genera el catálogo geoespacial con las fuentes abiertas descargadas en `data/raw/`:

```powershell
python -m backend.sources.cdmx_catalog
python -m backend.sources.catalog_map
```

Escribe `data/processed/bj_catalog.duckdb`, el polígono de trabajo en `bj_boundary.gpkg`, el reporte `bj_catalog_summary.json` y `outputs/mapa_catalogos_bj.html`. Filtra escuelas y centros de salud al polígono oficial y estaciones Metro/Metrobús al polígono más 500 m en UTM 14N. Los pesos de POI empiezan en 1; los accesos quedan sin verificar hasta revisión. Consulta el resumen y el mapa antes de usar esos puntos como demanda del piloto.

1. Prepara una red vial dirigida legal para el vehículo y una red peatonal independiente en GraphML. Ambas requieren IDs enteros y coordenadas `x/y` en WGS84 para el mapa. La red vial requiere `travel_time_s` y `length_m`. La red peatonal requiere `length_m` calculado en UTM 14N. Conserva los sentidos y las claves de arista.

   ```powershell
   python -m backend.sources.pedestrian --output data/processed/peatonal.graphml
   ```

   El constructor consulta OpenStreetMap y mide las aristas, incluidas las curvas, en UTM 14N. Guarda un resumen con conteos y procedencia del límite. El perfil peatonal de OSMnx usa circulación bidireccional por defecto. Revisa las restricciones de acceso en los corredores piloto. Si la geocodificación falla, solo se usa un rectángulo aproximado cuando se solicita con `--allow-bbox`.

   Para delimitar primero el PBF nacional con el límite oficial local, Pyrosm aplica el buffer de 500 m en EPSG:32614 y recorta el PBF con el polígono exacto en EPSG:4326. `complete_ways` conserva los nodos de las vías que cruzan el límite. No uses un archivo `.opdownload`: indica que la descarga sigue incompleta.

   ```powershell
   uv pip install --break-system-packages --python .pilot-python/cpython-3.11.17-windows-x86_64-none/python.exe -e ".[pbf]"
   $python311 = ".\.pilot-python\cpython-3.11.17-windows-x86_64-none\python.exe"
   & $python311 -m backend.sources.extract_benito_juarez_pbf --source data/raw/mexico-261130.osm.pbf --boundary data/processed/bj_boundary.gpkg --output data/processed/benito_juarez_500m.osm.pbf --buffer-m 500
   ```

   La salida regional es un extracto espacial de OSM; aún debe filtrarse por acceso peatonal para crear el GraphML de la red caminable.

   Importa ese PBF regional. Pyrosm aplica el perfil `walking`, fuerza circulación bidireccional, conserva todas las componentes para medir desconexiones y deja cada segmento sin simplificar. El lector out-of-core reduce la memoria usada al decodificar; el grafo NetworkX final sí reside en RAM. La ruta métrica se vuelve a medir en UTM 14N. El GraphML conserva etiquetas OSM como `highway`, `surface`, `smoothness`, `lit`, `foot`, `access`, `sidewalk`, cruces y escaleras, además de longitud. También agrega costos peatonales experimentales: tiempo base, costo general con penalización configurable de superficie, costo nocturno con penalización para tramos explícitamente no iluminados y costo step-free que omite escaleras conocidas. El resumen reporta cobertura de etiquetas y conectividad. Los coeficientes (por defecto 1.25 m/s y multiplicador nocturno 1.2) son supuestos de escenario, no velocidades ni riesgos medidos en Benito Juárez. `step_free` no certifica accesibilidad universal; faltan vados, pendientes, anchos y continuidad de banqueta.

   ```powershell
   & $python311 -m backend.sources.pedestrian --osm-pbf data/processed/benito_juarez_500m.osm.pbf --buffer-m 500 --output data/processed/peatonal.graphml
   ```

   Para correr ambos pasos en orden y recibir un manifiesto combinado, usa el orquestador. `--walking-speed-mps` y `--night-unlit-multiplier` ajustan los supuestos del costo peatonal. Las salidas existentes se protegen; solo `--overwrite` permite regenerarlas. Si el filtrado falla después del recorte, el PBF regional se conserva. Reanuda el filtro sin repetir la delimitación con `--use-existing-regional`.

   ```powershell
   & $python311 -m backend.sources.build_pedestrian_network --source data/raw/mexico-261130.osm.pbf --boundary data/processed/bj_boundary.gpkg --regional-pbf data/processed/benito_juarez_500m.osm.pbf --output data/processed/peatonal.graphml --buffer-m 500
   ```

   ```powershell
   & $python311 -m backend.sources.build_pedestrian_network --source data/raw/mexico-261130.osm.pbf --boundary data/processed/bj_boundary.gpkg --regional-pbf data/processed/benito_juarez_500m.osm.pbf --output data/processed/peatonal.graphml --buffer-m 500 --use-existing-regional
   ```

   El orquestador escribe `peatonal.etl.summary.json` con los resúmenes de las dos etapas. Para una segunda corrida intencional sobre los mismos paths, agrega `--overwrite`.

   El resumen `peatonal.summary.json` registra conteos, componentes, longitud dirigida, perfil de filtro y checksum. La selección usa las etiquetas OSM de acceso peatonal; no certifica que existan banquetas continuas, cruces seguros o accesos correctos en campo. El GraphML conserva los atributos topológicos y métricos requeridos para el optimizador, y declara la atribución ODbL.

   Una vez generado el GraphML, prepara una lista de anclajes candidatos para los POI y las estaciones. La distancia se mide en UTM 14N contra el nodo más cercano; el informe también identifica el componente débil del grafo. Todos los accesos permanecen `access_verified=false` hasta que una persona confirme el punto físico y su conexión peatonal.

   ```powershell
   python -m backend.sources.access_candidates --catalog data/processed/bj_catalog.duckdb --walk data/processed/peatonal.graphml --output data/processed/access_candidates.json --max-snap-m 50
   ```

   Se escriben el detalle `access_candidates.json` y el resumen `access_candidates.summary.json`. La distancia geométrica sirve para priorizar la revisión; no comprueba cruces, barreras, banquetas ni entradas de estaciones.

   Para revisar los 427 candidatos en un mapa, generar el paquete local de revisión:

   ```powershell
   python -m backend.sources.access_review --candidates data/processed/access_candidates.json --output outputs/access_review_bj.html
   ```

   Abre `outputs/access_review_bj.html` en un navegador con internet para cargar la cartografía base. Cada fila muestra la categoría esperada del catálogo y tiene una casilla. Al pulsar un punto del mapa se selecciona su ficha; el popup permite incluirlo rápidamente. Las casillas marcadas se descargan con **Guardar selección temporal** en `access_candidates_seleccionados.json`; las no marcadas se excluyen de ese archivo. Esta lista temporal no verifica accesos ni se puede usar como manifiesto de ruteo.

   La misma página conserva el flujo detallado de acceso físico: coordenadas de la entrada, revisor, evidencia y estado verificado/rechazado/pendiente, con importación/exportación JSON amarrada a checksums. Ese informe, no la selección temporal, es el que acepta el finalizador para preparar rutas.

   Después de la revisión humana, valida el archivo y recalcula el nodo más cercano usando las coordenadas confirmadas. Este paso rechaza decisiones incompletas, checksums desactualizados, duplicados y anclajes que no coincidan con el registro original.

   ```powershell
   python -m backend.sources.finalize_access_review --candidates data/processed/access_candidates.json --decisions outputs/access_review_decisions.json --walk data/processed/peatonal.graphml --output data/processed/accesses_reviewed.json --max-snap-m 50
   ```

   El resumen `accesses_reviewed.summary.json` distingue accesos revisados de accesos elegibles: para entrar al piloto deben quedar a ≤50 m y en la componente mayor. Los pendientes y rechazados no se incorporan.

   También puedes importar un extracto OSM XML de la zona, previamente filtrado para conservar vías peatonales permitidas y sus nodos referenciados. El importador conserva el checksum y registra que el recorte proviene del archivo.

   ```powershell
   python -m backend.sources.pedestrian --osm-xml data/raw/benito_juarez_peatonal.osm --output data/processed/peatonal.graphml
   ```
2. Para crear un catálogo candidato, usa el normalizador con un CSV DENUE o con el `stops.txt` GTFS previamente filtrado al modo correspondiente. Sustituye los cuatro límites por la ventana confirmada y registra la versión de la fuente.

   ```powershell
   python -m backend.sources.catalog denue denue.csv candidatos.json --source "DENUE, versión y URL" --bounds -99.20 19.35 -99.12 19.42
   python -m backend.sources.catalog metro stops.txt estaciones.json --source "GTFS Metro, versión y URL" --bounds -99.20 19.35 -99.12 19.42
   ```

3. Usa el objeto `config` de `.pilot-demo/manifest.json` como plantilla para `piloto.json`. Sustituye los IDs sintéticos, verifica cada acceso y ancla los POI y paradas a nodos peatonales. Vincula cada parada con su arista vial de llegada. Define terminales, zona, peso, fuente, franja, exclusiones permanentes y escenarios. Documenta si una demora proviene de una simulación o una observación. Los pesos del piloto representan demanda estimada y el manifiesto conserva el checksum de cada entrada.

   ```powershell
   python -m backend.routing.pipeline --road vial.graphml --walk peatonal.graphml --config piloto.json --reviewed-accesses data/processed/accesses_reviewed.json --output outputs/piloto
   ```

Para sensibilidad, duplica la configuración, fija los pesos de POI a 1 o modifica los multiplicadores de congestión y ejecuta en otra carpeta. Compara resultados con el mismo universo de POI, terminales, paradas y semillas.

Para automatizar el anclaje peatonal, prepara `borrador.json` con los mismos campos generales de `piloto.json`. En cada POI y parada, sustituye `walk_node` y `access_offset_m` por `longitude`, `latitude` y `access_verified`. Conserva `weight` y `zone` en los POI, y `arrival` en las paradas. Ajusta `max_snap_m` según la calidad de la red (50 m por defecto).

```powershell
python -m backend.routing.prepare --walk peatonal.graphml --draft borrador.json --reviewed-accesses data/processed/accesses_reviewed.json --output piloto.json
```

El comando requiere el manifiesto final de revisión y rechaza accesos que no estén verificados/elegibles o que pertenezcan a otra versión del GraphML. Reancla las coordenadas del acceso confirmadas y guarda el checksum del manifiesto en el piloto. El costo peatonal suma los dos ajustes de acceso en línea recta al recorrido por la red. Verifica que el nodo más cercano y el acceso estén del mismo lado de cualquier barrera física. En `config` se puede elegir `access_profile`: `distance` conserva el criterio histórico de 400 m por longitud; `general_time` y `night_time` usan los costos experimentales; `step_free_time` excluye escaleras conocidas.

## Mapas publicados

- `outputs/planificador_rutas_bj.html` abre el planificador offline con tráfico y simulación de demanda.
- `outputs/mapa_catalogos_bj.html` muestra el catálogo geográfico.
- `outputs/corrida_final_bj/mapa.html` muestra los resultados de la corrida archivada.
- `outputs/comparacion_hospital_bj/index.html` compara las variantes de acceso al hospital.

## 🧪 Pruebas Unitarias y Calidad de Código
El repositorio contiene pruebas automatizadas para componentes del proyecto. La cifra de pruebas aprobadas que aparecía en versiones anteriores de esta guía no se considera evidencia vigente hasta volver a ejecutar la suite en el entorno actual. Comandos disponibles:

```bash
# Ejecutar la suite disponible
.venv/Scripts/pytest -v

# Verificar calidad de código y formateo con Ruff
.venv/Scripts/ruff check .
.venv/Scripts/ruff format --check .
```

---

## Estructura del repositorio

| Carpeta | Responsabilidad |
|---|---|
| backend/sources | Fuentes, validación, acceso espacial y ETL del Metro y OSM |
| backend/models | Esquemas de rutas y definiciones SQL del cubo |
| backend/routing | Dijkstra, NSGA-II, SPEA2, preparación y ejecución del piloto |
| backend/analytics | Consultas OLAP, itinerarios, comparaciones y evidencia RAG |
| backend/api | Servidores locales y asistente de Ollama |
| backend/tools | Generación del planificador y empaquetado de contexto |
| frontend | Vistas HTML, JavaScript y Leaflet |
| data | Datos y catálogos preparados |
| outputs | Planificador, bases y evidencias de las corridas |
| config | Configuración espacial y Docker |
| docs y tests | Documentación y pruebas automatizadas |
| docs/practica06 | Entregables finales de Práctica 6 (Reporte, Presentación, Acta y Guías PDF) |
| practice06_scripts | Scripts reproducibles de generación de reportes, gráficas y empaquetado |

[Índice de documentación](docs/README.md)

---

## 📦 Práctica 6 — Proyecto Integrador Final (Arquitectura de Minería de Datos)

Integración completa de los módulos ETL, almacenamiento aislado en cuatro motores (`historico.duckdb`, `bj_catalog.duckdb`, `pilot/servicio.duckdb`, `corpus.sqlite`), cubos OLAP (`Lattice 2³` + 3 cubos piloto), optimización bioinspirada certificada (`NSGA-II` y `SPEA2` vs. búsqueda exacta `8×8`), clustering (`K-Means` + `DBSCAN`), tablero web con asistente RAG (`qwen2.5:3b`) y arquitectura serverless en **Google Cloud Platform** (Actividad Extra 24).

### Resultados verificados
- **ETL Metro CDMX (2021–2026):** `415,350` registros auditados (`0` inválidas, `0` duplicados, `0` conflictos), `12` líneas, `449` pares.
- **Red Peatonal OSM (`EPSG:32614`):** `23,334` nodos, `58,258` aristas, `95.54 %` componente mayor (`LSCC`), `427` POIs en Benito Juárez (`+500 m`).
- **Optimización Multiobjetivo (`run_id = 8060b0ba42bb1775`):** cobertura peatonal sube de `3.98 %` (Dijkstra) a **`12.88 %`** (`55/427` POIs, **`+3.24×`**) con **`0` excesos `> 1.5×`** (`max_ratio = 1.4572`) y `100 %` del óptimo exacto en 3 semillas.
- **Clustering Metro 2025 (`195` pares):** `K-Means` (`k=2`, Silhouette `0.796`) + `DBSCAN (eps=1.2)` aíslan `7` estaciones atípicas reales ligadas a cierres de Línea 1.
- **Calidad y RAG:** `42/42` pruebas `pytest` en verde, `0` errores `ruff`, `12/12` consultas RAG aprobadas.

### Documentos incluidos en `docs/practica06/`
- [Reporte Final (PDF)](docs/practica06/Entregable1_BioRoute_Movilidad_Benito_Juarez.pdf) — 5 Capítulos / 24 puntos + Actividad Extra 24 (GCP)
- [Presentación Ejecutiva (PDF)](docs/practica06/Entregable4_PresentacionFinal_BioRoute.pdf) — 14 diapositivas
- [Acta Constitutiva Final (PDF)](docs/practica06/Entregable2_ActaConstitutiva.pdf)
- [Guía Detallada de Exposición (PDF)](docs/practica06/Guia_Detallada_Exposicion_BioRoute.pdf) · [Guía Rápida y Pitch (PDF)](docs/practica06/Guia_Estudio_Exposicion_BioRoute.pdf) · [Guía Técnica de Implementación (PDF)](docs/practica06/Guia_Tecnica_Implementacion_BioRoute.pdf)
