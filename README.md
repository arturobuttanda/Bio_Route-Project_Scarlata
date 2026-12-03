# Benito Juárez Geospatial Mobility Digital Twin & Bioinspired Optimization

Prototipo de planeación urbana y movilidad para la alcaldía **Benito Juárez (Ciudad de México)**. El repositorio combina un piloto sintético de rutas, un ETL histórico metropolitano de afluencia del Metro y un catálogo geoespacial local con fuentes públicas.

> **Estado de la evidencia:** el catálogo contiene 371 POI y 56 estaciones/paradas candidatas. Ya se procesó el PBF OSM nacional fechado `mexico-261130.osm.pbf` y se generó una red caminable local de 23,334 nodos y 58,258 aristas, con 84 componentes débiles; la mayor reúne 95.54% de los nodos. De 427 candidatos POI/transporte, 337 quedaron a 50 m o menos de un nodo y 420 pertenecen a la componente mayor. Todos los accesos siguen sin validar en campo, 90 candidatos superan 50 m y no hay pesos locales de demanda observada. El optimizador aún se demuestra con una fixture sintética; la red real habilita la siguiente integración, pero no equivale a validar rutas operativas.

---

## 🎯 Visión General del Sistema
La meta del proyecto es modelar la movilidad como grafos dirigidos ponderados y comparar rutas eficientes con una línea base Dijkstra. Los datos locales permiten revisar escuelas, una unidad de salud, paradas candidatas y una red peatonal OSM. Falta verificar accesos y conectar esa red con la red vial del optimizador.

Sobre esta base, el sistema ejecuta:
1. **Línea Base Determinista:** Ruteo mediante caminos mínimos ($A^*$ con heurística admisible euclidiana y Dijkstra bidireccional).
2. **Metaheurísticas:** NSGA-II y SPEA2 están disponibles en el piloto reproducible; las corridas incluidas usan una fixture sintética de dos corredores, 12 POI y tres escenarios.
3. **Tableros locales:** hay un tablero del piloto y otro de afluencia histórica. El tablero de catálogos permite inspeccionar los puntos locales y el límite; ninguno sustituye una verificación de accesibilidad sobre una red real.

---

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

## ⚡ Ejecución del Pipeline en un Solo Toque

Puedes ejecutar cada etapa modularmente:

```bash
# 1. Ingesta y construcción de la red vial LSCC (OpenStreetMap + UTM 14N)
python -m src.graph.builder

# 2. Anclaje de POIs, matriz de demanda OD y cálculo del Baseline A*
python -m src.demand.pipeline

# 3. Optimización Bioinspirada NSGA-II (Frente de Pareto)
python -m src.optimization.pipeline

# 4. Generación del Dashboard GIS Interactivo
python -m src.export.quick_map
```

---

## Piloto de planeación urbana

El piloto aplica el límite de 1.5× por corredor con Dijkstra nominal como referencia. Evalúa cierres y demoras, compara Dijkstra, NSGA-II y SPEA2 sobre los mismos candidatos de parada y contabiliza una sola vez el peso de cada punto cubierto a 400 m caminables. El tiempo por ahora usa segundos viales y excluye demoras de ascenso y descenso.

Con Python 3.11 y las dependencias instaladas desde este repositorio:

```powershell
python -m src.simulation.pipeline --synthetic --output .pilot-demo
python -m src.simulation.pipeline --output .pilot-demo --question "¿Cómo funciona la cobertura?"
```

El resultado incluye `mapa.html`, `pilot.duckdb`, hechos Parquet, `manifest.json`, `pilot_summary.json` y el corpus SQLite. Los resultados de esta demostración pertenecen a una red artificial. El mapa usa los extremos de las aristas como trazado esquemático.

Para incluir evidencia de los resúmenes ETL/perfiles en el índice RAG (sin cargar CSV ni exponer datos crudos), añade los JSON compactos al crear la corrida:

```powershell
python -m src.simulation.pipeline --synthetic --output .pilot-demo `
  --evidence-summary data/processed/afluencia_357c406ceadd_summary.json `
  --evidence-summary outputs/perfiles_metro_2025/profiles_summary.json `
  --evidence-summary data/processed/bj_catalog_summary.json
```

El RAG recupera esos documentos como contexto y las respuestas sobre cobertura, factibilidad, cambios y métodos consultan vistas SQL parametrizadas. Los resúmenes de afluencia corresponden a toda la red del Metro CDMX; no representan demanda local de Benito Juárez ni se suman a la cobertura sintética del piloto.

Para consultar cifras, copia un `run_id` y un `plan_id` de `pilot_summary.json`:

```powershell
python -m src.simulation.pipeline --output .pilot-demo --question "¿Cuántos corredores son factibles y qué porcentaje se cubre?" --run-id ID_CORRIDA --plan-id ID_PLAN
```

Las cifras se obtienen de SQL parametrizado. Las explicaciones citan fragmentos recuperados del corpus. Si el equipo tiene Ollama local y un modelo ya instalado, puede pasar `--model NOMBRE` para generar explicaciones a partir de esos fragmentos. Si falla el servicio local, la consulta muestra la evidencia textual.

Las preguntas históricas pasan a consultas SQL fijas del cubo de Metro cuando se proporciona su base. Por ejemplo:

```powershell
python -m src.simulation.pipeline --output .pilot-demo --ridership-db data/processed/historico.duckdb `
  --question "Muestra la tendencia mensual de afluencia del Metro en 2025"
python -m src.simulation.pipeline --output .pilot-demo --catalog-db data/processed/bj_catalog.duckdb `
  --question "¿Cuántas escuelas públicas hay en BJ?"
```

También están disponibles `totales_linea`, `ranking_estaciones` y `perfil_anual` desde `src.ingestion.ridership_queries`. El perfil requiere año; las demás aceptan `--ridership-year`, `--ridership-month`, `--ridership-line` y `--ridership-snapshot`. Si hay varias instantáneas, el RAG pide que se elija una explícitamente. Para el catálogo local se habilitan conteos y búsquedas sin exponer coordenadas; estaciones se reportan como candidatas y con acceso pendiente de verificar.

### Consultas OLAP y tablero

Las diez consultas disponibles son `cobertura`, `comparacion`, `sin_servicio`, `factibilidad`, `margen`, `cambio_cobertura`, `traslape`, `paradas`, `mas_rapido` y `estabilidad`. Se pueden ejecutar desde Python o abrir en un tablero local (solo escucha en `127.0.0.1`):

```powershell
python -m src.simulation.queries .pilot-demo/pilot.duckdb cobertura --run-id ID_CORRIDA --scenario nominal
python -m src.simulation.dashboard .pilot-demo/pilot.duckdb
python -m src.ingestion.ridership_dashboard data/processed/historico.duckdb
```

El tablero de afluencia incluye tendencia mensual y tablas por línea/estación; ambos tableros solo escuchan en loopback. El modelo y los granos de cada hecho se describen en [`docs/ARQUITECTURA_CUBO_RAG.md`](docs/ARQUITECTURA_CUBO_RAG.md), que también lista los parámetros operativos que requieren confirmación antes de interpretar resultados locales. El histórico de Metro usa su propia base y su propio esquema; no debe combinarse con el cubo de rutas.

Para ubicar brechas académicas, consulta [`docs/RUBRICA_PRACTICA6.md`](docs/RUBRICA_PRACTICA6.md), el [borrador del reporte final](docs/REPORTE_FINAL_BORRADOR.md), el [guion de 12 diapositivas](docs/PRESENTACION_GUION.md) y el [borrador editable PPTX](outputs/presentacion_borrador/presentacion_benito_juarez_borrador_v2.pptx). Distinguen evidencia disponible, resultados heredados y datos aún pendientes de validación local.

### Preparar una corrida con datos de Benito Juárez

Antes de anclar POI/transporte, genera el catálogo geoespacial con las fuentes abiertas descargadas en `data/raw/`:

```powershell
python -m src.ingestion.cdmx_catalog
python -m src.ingestion.catalog_map
```

Escribe `data/processed/bj_catalog.duckdb`, el polígono de trabajo en `bj_boundary.gpkg`, el reporte `bj_catalog_summary.json` y `outputs/mapa_catalogos_bj.html`. Filtra escuelas y centros de salud al polígono oficial y estaciones Metro/Metrobús al polígono más 500 m en UTM 14N. Los pesos de POI empiezan en 1; los accesos quedan sin verificar hasta revisión. Consulta el resumen y el mapa antes de usar esos puntos como demanda del piloto.

1. Prepara una red vial dirigida legal para el vehículo y una red peatonal independiente en GraphML. Ambas requieren IDs enteros y coordenadas `x/y` en WGS84 para el mapa. La red vial requiere `travel_time_s` y `length_m`. La red peatonal requiere `length_m` calculado en UTM 14N. Conserva los sentidos y las claves de arista.

   ```powershell
   python -m src.graph.pedestrian --output data/processed/peatonal.graphml
   ```

   El constructor consulta OpenStreetMap y mide las aristas, incluidas las curvas, en UTM 14N. Guarda un resumen con conteos y procedencia del límite. El perfil peatonal de OSMnx usa circulación bidireccional por defecto. Revisa las restricciones de acceso en los corredores piloto. Si la geocodificación falla, solo se usa un rectángulo aproximado cuando se solicita con `--allow-bbox`.

   Para delimitar primero el PBF nacional con el límite oficial local, Pyrosm aplica el buffer de 500 m en EPSG:32614 y recorta el PBF con el polígono exacto en EPSG:4326. `complete_ways` conserva los nodos de las vías que cruzan el límite. No uses un archivo `.opdownload`: indica que la descarga sigue incompleta.

   ```powershell
   uv pip install --break-system-packages --python .pilot-python/cpython-3.11.17-windows-x86_64-none/python.exe -e ".[pbf]"
   $python311 = ".\.pilot-python\cpython-3.11.17-windows-x86_64-none\python.exe"
   & $python311 -m scripts.extract_benito_juarez_pbf --source data/raw/mexico-261130.osm.pbf --boundary data/processed/bj_boundary.gpkg --output data/processed/benito_juarez_500m.osm.pbf --buffer-m 500
   ```

   La salida regional es un extracto espacial de OSM; aún debe filtrarse por acceso peatonal para crear el GraphML de la red caminable.

   Importa ese PBF regional. Pyrosm aplica el perfil `walking`, fuerza circulación bidireccional, conserva todas las componentes para medir desconexiones y deja cada segmento sin simplificar. El lector out-of-core reduce la memoria usada al decodificar; el grafo NetworkX final sí reside en RAM. La ruta métrica se vuelve a medir en UTM 14N. El GraphML conserva etiquetas OSM como `highway`, `surface`, `smoothness`, `lit`, `foot`, `access`, `sidewalk`, cruces y escaleras, además de longitud. También agrega costos peatonales experimentales: tiempo base, costo general con penalización configurable de superficie, costo nocturno con penalización para tramos explícitamente no iluminados y costo step-free que omite escaleras conocidas. El resumen reporta cobertura de etiquetas y conectividad. Los coeficientes (por defecto 1.25 m/s y multiplicador nocturno 1.2) son supuestos de escenario, no velocidades ni riesgos medidos en Benito Juárez. `step_free` no certifica accesibilidad universal; faltan vados, pendientes, anchos y continuidad de banqueta.

   ```powershell
   & $python311 -m src.graph.pedestrian --osm-pbf data/processed/benito_juarez_500m.osm.pbf --buffer-m 500 --output data/processed/peatonal.graphml
   ```

   Para correr ambos pasos en orden y recibir un manifiesto combinado, usa el orquestador. `--walking-speed-mps` y `--night-unlit-multiplier` ajustan los supuestos del costo peatonal. Las salidas existentes se protegen; solo `--overwrite` permite regenerarlas. Si el filtrado falla después del recorte, el PBF regional se conserva. Reanuda el filtro sin repetir la delimitación con `--use-existing-regional`.

   ```powershell
   & $python311 -m scripts.build_pedestrian_network --source data/raw/mexico-261130.osm.pbf --boundary data/processed/bj_boundary.gpkg --regional-pbf data/processed/benito_juarez_500m.osm.pbf --output data/processed/peatonal.graphml --buffer-m 500
   ```

   ```powershell
   & $python311 -m scripts.build_pedestrian_network --source data/raw/mexico-261130.osm.pbf --boundary data/processed/bj_boundary.gpkg --regional-pbf data/processed/benito_juarez_500m.osm.pbf --output data/processed/peatonal.graphml --buffer-m 500 --use-existing-regional
   ```

   El orquestador escribe `peatonal.etl.summary.json` con los resúmenes de las dos etapas. Para una segunda corrida intencional sobre los mismos paths, agrega `--overwrite`.

   El resumen `peatonal.summary.json` registra conteos, componentes, longitud dirigida, perfil de filtro y checksum. La selección usa las etiquetas OSM de acceso peatonal; no certifica que existan banquetas continuas, cruces seguros o accesos correctos en campo. El GraphML conserva los atributos topológicos y métricos requeridos para el optimizador, y declara la atribución ODbL.

   Una vez generado el GraphML, prepara una lista de anclajes candidatos para los POI y las estaciones. La distancia se mide en UTM 14N contra el nodo más cercano; el informe también identifica el componente débil del grafo. Todos los accesos permanecen `access_verified=false` hasta que una persona confirme el punto físico y su conexión peatonal.

   ```powershell
   python -m src.ingestion.access_candidates --catalog data/processed/bj_catalog.duckdb --walk data/processed/peatonal.graphml --output data/processed/access_candidates.json --max-snap-m 50
   ```

   Se escriben el detalle `access_candidates.json` y el resumen `access_candidates.summary.json`. La distancia geométrica sirve para priorizar la revisión; no comprueba cruces, barreras, banquetas ni entradas de estaciones.

   Para revisar los 427 candidatos en un mapa, generar el paquete local de revisión:

   ```powershell
   python -m src.ingestion.access_review --candidates data/processed/access_candidates.json --output outputs/access_review_bj.html
   ```

   Abre `outputs/access_review_bj.html` en un navegador con internet para cargar la cartografía base. Cada fila muestra la categoría esperada del catálogo y tiene una casilla. Al pulsar un punto del mapa se selecciona su ficha; el popup permite incluirlo rápidamente. Las casillas marcadas se descargan con **Guardar selección temporal** en `access_candidates_seleccionados.json`; las no marcadas se excluyen de ese archivo. Esta lista temporal no verifica accesos ni se puede usar como manifiesto de ruteo.

   La misma página conserva el flujo detallado de acceso físico: coordenadas de la entrada, revisor, evidencia y estado verificado/rechazado/pendiente, con importación/exportación JSON amarrada a checksums. Ese informe, no la selección temporal, es el que acepta el finalizador para preparar rutas.

   Después de la revisión humana, valida el archivo y recalcula el nodo más cercano usando las coordenadas confirmadas. Este paso rechaza decisiones incompletas, checksums desactualizados, duplicados y anclajes que no coincidan con el registro original.

   ```powershell
   python -m src.ingestion.finalize_access_review --candidates data/processed/access_candidates.json --decisions outputs/access_review_decisions.json --walk data/processed/peatonal.graphml --output data/processed/accesses_reviewed.json --max-snap-m 50
   ```

   El resumen `accesses_reviewed.summary.json` distingue accesos revisados de accesos elegibles: para entrar al piloto deben quedar a ≤50 m y en la componente mayor. Los pendientes y rechazados no se incorporan.

   También puedes importar un extracto OSM XML de la zona, previamente filtrado para conservar vías peatonales permitidas y sus nodos referenciados. El importador conserva el checksum y registra que el recorte proviene del archivo.

   ```powershell
   python -m src.graph.pedestrian --osm-xml data/raw/benito_juarez_peatonal.osm --output data/processed/peatonal.graphml
   ```
2. Para crear un catálogo candidato, usa el normalizador con un CSV DENUE o con el `stops.txt` GTFS previamente filtrado al modo correspondiente. Sustituye los cuatro límites por la ventana confirmada y registra la versión de la fuente.

   ```powershell
   python -m src.simulation.catalog denue denue.csv candidatos.json --source "DENUE, versión y URL" --bounds -99.20 19.35 -99.12 19.42
   python -m src.simulation.catalog metro stops.txt estaciones.json --source "GTFS Metro, versión y URL" --bounds -99.20 19.35 -99.12 19.42
   ```

3. Usa el objeto `config` de `.pilot-demo/manifest.json` como plantilla para `piloto.json`. Sustituye los IDs sintéticos, verifica cada acceso y ancla los POI y paradas a nodos peatonales. Vincula cada parada con su arista vial de llegada. Define terminales, zona, peso, fuente, franja, exclusiones permanentes y escenarios. Documenta si una demora proviene de una simulación o una observación. Los pesos del piloto representan demanda estimada y el manifiesto conserva el checksum de cada entrada.

   ```powershell
   python -m src.simulation.pipeline --road vial.graphml --walk peatonal.graphml --config piloto.json --reviewed-accesses data/processed/accesses_reviewed.json --output data/outputs/piloto
   ```

Para sensibilidad, duplica la configuración, fija los pesos de POI a 1 o modifica los multiplicadores de congestión y ejecuta en otra carpeta. Compara resultados con el mismo universo de POI, terminales, paradas y semillas.

Para automatizar el anclaje peatonal, prepara `borrador.json` con los mismos campos generales de `piloto.json`. En cada POI y parada, sustituye `walk_node` y `access_offset_m` por `longitude`, `latitude` y `access_verified`. Conserva `weight` y `zone` en los POI, y `arrival` en las paradas. Ajusta `max_snap_m` según la calidad de la red (50 m por defecto).

```powershell
python -m src.simulation.prepare --walk peatonal.graphml --draft borrador.json --reviewed-accesses data/processed/accesses_reviewed.json --output piloto.json
```

El comando requiere el manifiesto final de revisión y rechaza accesos que no estén verificados/elegibles o que pertenezcan a otra versión del GraphML. Reancla las coordenadas del acceso confirmadas y guarda el checksum del manifiesto en el piloto. El costo peatonal suma los dos ajustes de acceso en línea recta al recorrido por la red. Verifica que el nodo más cercano y el acceso estén del mismo lado de cualquier barrera física. En `config` se puede elegir `access_profile`: `distance` conserva el criterio histórico de 400 m por longitud; `general_time` y `night_time` usan los costos experimentales; `step_free_time` excluye escaleras conocidas.

## 🗺️ Visualización del Dashboard Interactivo
Abre en cualquier navegador web:
```text
data/outputs/mapa_inspeccion_bj.html
```
Para una explicación visual y sencilla de todo el proceso, sus recursos, resultados y limitaciones:
```text
data/outputs/proceso_explicado.html
```
**Características del visor:**
- **🌙 Dark Cyber GIS Mode:** Basemap nocturno de Esri con etiquetas de calles en alto contraste.
- **🛰️ Satélite HD:** Fotografía aérea de alta resolución de Benito Juárez.
- **☀️ Calles Diurnas:** Cartografía clásica de atlas.
- **⚡ Rutas Neón:** Visualización con resplandor neón (*dual stroke glow*) de los corredores óptimos.
- **🧬 Rutas Bioinspiradas:** Capa verde esmeralda con el Frente de Pareto de NSGA-II.
- **🏛️ Polígono Oficial:** Trazo delimitador perimetral de Benito Juárez.
- **HUD Glassmorphic:** Tarjetas KPI flotantes con métricas en vivo.

---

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

## 📊 Métricas heredadas (pendientes de reproducir)

Los valores siguientes provienen de resúmenes de corridas anteriores del piloto vial. No se han reproducido con la configuración y fuentes actualmente auditadas y no son métricas del catálogo local ni prueba de accesibilidad en Benito Juárez. Consúltalos solo como referencia histórica.

| Métrica | Línea Base Determinista (Fase 2) | Optimización NSGA-II (Fase 3) | Diferencia |
| :--- | :--- | :--- | :--- |
| **Tiempo Medio de Viaje** | 130.54 segundos (~2.17 min) | **106.18 segundos** (~1.76 min) | **-18.66% más rápido** |
| **Pares Evaluados** | 150 pares OD | 15 corredores troncales | Coordinación multi-ruta |
| **Conectividad LSCC** | 100% (0 pares inalcanzables) | 100% continuidad dirigida | Sin bucles ni saltos |
| **Hipervolumen Pareto** | N/A | **0.8842** | Alta convergencia |
| **Planes en Frente Pareto**| 1 solución rígida | **20 soluciones no dominadas** | Trade-off flexible |

---

## 📁 Estructura del Repositorio
```text
├── config/
│   ├── settings.py             # Configuración Pydantic BaseSettings
│   └── spatial_params.yaml     # Bounding box, CRS UTM 14N, buffers y velocidades
├── data/
│   ├── raw/                    # Datos crudos inmutables
│   ├── processed/              # LSCC GraphML y GeoParquet procesados
│   └── outputs/                # Resúmenes JSON, Parquet de rutas y mapa HTML
├── docker/
│   ├── docker-compose.yml      # Servicio PostgreSQL 16 + PostGIS Alpine
│   └── init-db.sql             # Activación de postgis y pgrouting
├── src/
│   ├── ingestion/              # Delimitación oficial de Benito Juárez (boundary)
│   ├── graph/                  # Limpieza LSCC, pesos métricos y ruteo determinista
│   ├── demand/                 # Catálogo de POIs, KDTree y matriz OD gravitatoria
│   ├── optimization/           # Cromosomas, operadores genéticos y NSGA-II
│   ├── simulation/             # (Fase 4) Simulación de contingencias y resiliencia
│   └── export/                 # Visualizador HTML de alta gama y exportadores GIS
├── tests/                      # Pruebas automatizadas del proyecto (estado por verificar)
├── requirements.txt            # Dependencias portables congeladas para terceros
├── pyproject.toml              # Definición estándar de proyecto y herramientas
├── AGENTS.md                   # Protocolo estricto de Context Engineering para LLMs
├── CONTEXT.md                  # Documento vivo ultracompacto (< 500 tokens)
└── Makefile                    # Comandos operativos de un toque
```
