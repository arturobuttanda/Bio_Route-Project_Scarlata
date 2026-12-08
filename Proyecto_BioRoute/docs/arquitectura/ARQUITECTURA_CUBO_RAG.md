# Arquitectura analítica y RAG

## Arquitectura de extremo a extremo

```mermaid
flowchart LR
  subgraph Fuentes
    OSM[OSM vial y peatonal]
    DENUE[DENUE, POI]
    GTFS[GTFS, estaciones y paradas]
    METRO[CSV afluencia Metro CDMX]
    CFG[Configuración de rutas, demanda y escenarios]
  end
  subgraph ETL
    NORM[Validación, normalización y checksum]
    GRAPH[Construcción de redes dirigidas y métricas UTM 14N]
    RIDER[ETL de fechas, líneas, estaciones y afluencia]
    SPATIAL[ETL espacial, selección y buffer UTM]
  end
  OSM --> GRAPH
  DENUE --> NORM
  GTFS --> NORM
  OSM --> SPATIAL
  DENUE --> SPATIAL
  GTFS --> SPATIAL
  CFG --> NORM
  METRO --> RIDER
  GRAPH --> PILOT[(DuckDB del piloto)]
  NORM --> PILOT
  RIDER --> HIST[(DuckDB histórico)]
  SPATIAL --> CATALOG[(Catálogo geoespacial BJ)]
  CATALOG -. integración pendiente .-> PILOT
  CATALOG --> SQLC[Consultas SQL parametrizadas de catálogo]
  PILOT --> CUBES[Cubos de rutas]
  HIST --> LATTICE[Lattice histórico]
  CUBES --> SQLR[Consultas SQL parametrizadas]
  LATTICE --> SQLH[Consultas SQL parametrizadas]
  METHODS[Metodología + resúmenes JSON] --> FTS[(SQLite FTS5)]
  SQLR --> RAG[RAG: recuperación + respuesta trazable]
  SQLH --> RAG
  SQLC --> RAG
  FTS --> RAG
  RAG --> QA[Asistente por CLI]
  SQLR --> D1[Tablero de rutas]
  SQLH --> D2[Tablero histórico Metro]
  CATALOG --> CATMAP[Mapa HTML del catálogo BJ]
  CUBES --> MAP[Mapa HTML]
  OPT[NSGA-II, SPEA2 y búsqueda exacta acotada] --> CUBES
  GRAPH --> OPT
  NORM --> OPT
```

La afluencia Metro es una fuente real a escala ciudad; los hospitales/centros de salud, escuelas, límite BJ y estaciones Metro/Metrobús ya tienen una extracción espacial filtrada y auditada. La red peatonal/vial y demanda observada aún no se conectan al piloto. Las flechas de OSM, GTFS y DENUE indican fuentes previstas, no descargadas.

## CRISP-DM

```mermaid
flowchart LR
  B[Comprensión del negocio: accesibilidad y límite 1.5×]
  D[Comprensión de los datos: fuentes, cobertura y calidad]
  P[Preparación: ETL, CRS, red y catálogo de demanda]
  M[Modelado: rutas, optimización y perfiles K-Means]
  E[Evaluación: cobertura, factibilidad, tiempo y estabilidad]
  DEP[Despliegue propuesto: DuckDB, RAG y tableros locales]
  B --> D --> P --> M --> E --> DEP
  E -. nueva evidencia .-> B
```

Las fases de preparación, modelado y evaluación corren con fixture sintético para rutas y con la serie Metro para perfiles. El ETL ya produjo una red caminable OSM local y candidatos de anclaje; `outputs/access_review_bj.html` permite documentar una revisión humana. Los accesos siguen sin revisar y aún falta ejecutar el piloto de rutas sobre entradas reales. El despliegue productivo sigue pendiente.

## Separación de productos de datos

Hay tres zonas de datos con dominios y responsabilidades distintas:

1. **Piloto de planeación de rutas:** `outputs/<corrida>/pilot.duckdb` y archivos Parquet. Hoy la ejecución de referencia usa datos sintéticos. La unidad de comparación es un plan de rutas para una corrida, escenario, franja, método y semilla.
2. **Afluencia histórica de Metro CDMX:** `data/processed/historico.duckdb`. Su hecho diario tiene grano de fecha, línea y estación; cada fila representa afluencia registrada. La fuente abarca la red metropolitana completa y no identifica por sí sola demanda de Benito Juárez.
3. **Catálogo espacial de Benito Juárez:** `data/processed/bj_catalog.duckdb` y `data/processed/bj_boundary.gpkg`. Contiene 371 POI y 56 candidatos de estación dentro del polígono oficial o su buffer de 500 m. Los pesos POI comienzan en 1 y los accesos aún no han sido revisados.

Los dominios no se deben sumar como si midieran la misma demanda. La afluencia Metro no tiene todavía una clave espaciotemporal validada con los POI locales. El catálogo espacial tampoco se integró al optimizador porque faltan red peatonal real y revisión de accesos/terminales.

## Fuentes geoespaciales incorporadas

El ETL `backend/sources/cdmx_catalog.py` registra versión, formato, tamaño y SHA-256. Filtra POI dentro del polígono BJ del Marco Geoestadístico INEGI 2020, transforma distancias a UTM 14N y guarda estaciones de transporte dentro de BJ más un buffer de 500 m.

| Recurso | Resultado compacto de la carga | Licencia / límite |
|---|---|---|
| [Límite de alcaldías](https://datos.cdmx.gob.mx/dataset/alcaldias) | 1 polígono Benito Juárez seleccionado; fuente en EPSG:4326 | INEGI, Marco 2020; CC BY 4.0 |
| [Hospitales y centros de salud](https://datos.cdmx.gob.mx/dataset/hospitales-y-centros-de-salud) | 27 filas de origen, 1 dentro de BJ | Solo unidades listadas por Secretaría de Salud; no es inventario completo de clínicas privadas |
| [Escuelas públicas](https://datos.cdmx.gob.mx/dataset/escuelas-publicas) | 76 puntos BJ de 2,242 entidades de CDMX | Escuelas públicas; CC BY 4.0 |
| [Escuelas privadas](https://datos.cdmx.gob.mx/dataset/escuelas-privadas) | 294 puntos BJ de 3,659 entidades de CDMX | Escuelas privadas; CC BY 4.0 |
| [Líneas y estaciones Metro](https://datos.cdmx.gob.mx/dataset/lineas-y-estaciones-del-metro) | 26 puntos candidatos a ≤500 m del límite | Capa consultada publicada en 2021; revisar vigencia y accesos |
| [Líneas y estaciones Metrobús](https://datos.cdmx.gob.mx/dataset/geolocalizacion-metrobus) | 30 puntos candidatos a ≤500 m del límite | Capa de estaciones/líneas; revisar accesos y cambios desde 2024 |

El catálogo contiene 371 POI y 56 candidatos de transporte. No son 56 entradas físicas confirmadas ni 371 estimaciones de demanda: son puntos de referencia con `access_verified=false`, pesos unitarios iniciales y metadatos de fuente. El JSON de auditoría está en `data/processed/bj_catalog_summary.json`.

El DuckDB del catálogo separa `dim_poi` de `dim_stop_candidate` y guarda `source_audit`. El asistente puede responder conteos/listados con SQL parametrizado y omite coordenadas. Todavía no transforma la proximidad euclidiana del buffer en accesibilidad caminable.

## Esquema estrella del piloto

```mermaid
flowchart LR
    RUN[dim_run] --> PLAN[fact_plan]
    SCEN[dim_scenario] --> PLAN
    BAND[dim_time_band] --> PLAN
    METHOD[dim_method] --> PLAN
    PLAN --> ROUTE[fact_route]
    CORR[dim_corridor] --> ROUTE
    PLAN --> COVER[fact_coverage]
    POI[dim_poi] --> COVER
    PLAN --> BRIDGE[bridge_stop_poi]
    POI --> BRIDGE
    CORR --> BRIDGE
```

El piloto es una constelación de hechos con `fact_plan` como tabla central de comparación; las dimensiones se comparten para cortar rutas y cobertura con el mismo contexto.

| Tabla | Tipo / grano | Claves y medidas principales |
|---|---|---|
| `dim_run` | Dimensión versionada, una fila por corrida | `run_id`; manifiesto, checksums de entradas, configuración, dependencias y versión de código |
| `dim_poi` | Vista JSON, una fila por POI y corrida | `run_id`, `poi_id`; nombre, tipo, zona y fuente |
| `dim_corridor` | Vista JSON, una fila por corredor y corrida | `run_id`, corredor; nodos origen/destino y peso OD |
| `dim_scenario` | Vista JSON, una fila por escenario y corrida | `run_id`, escenario y restricciones |
| `dim_method` / `dim_time_band` | Vistas de catálogos | Algoritmo y franja presentes en los hechos |
| `fact_plan` | Un plan candidato por corrida | Método, semilla, escenario/franja, cobertura ponderada, tiempo, traslape, conteos factibles/esperados |
| `fact_route` | Un corredor evaluado por plan | Estado, tiempo de referencia, tope 1.5×, tiempo del escenario, longitud y número de paradas |
| `fact_coverage` | Un POI por plan | Tipo, zona, fuente, peso y bandera de cobertura |
| `bridge_stop_poi` | Una relación parada–POI evidenciada por plan/corredor | Parada, POI, plan y corredor |

`coverage_rollup` aplica `GROUPING SETS` para agregados por zona, tipo y total. `comparison` calcula diferencia de cobertura contra Dijkstra en la misma corrida, escenario y franja. `selected_plans` elige un plan representativo por método y semilla mediante un orden determinista: factibilidad, cobertura, tiempo, traslape e ID. `cube_coverage`, `cube_feasibility` y `cube_methods` exponen agregaciones para OLAP.

Los tres cubos del piloto responden preguntas distintas:

| Cubo | Cortes y medidas | Uso |
|---|---|---|
| Cobertura | Corrida, escenario, franja, método, semilla, zona y tipo; peso cubierto/elegible y proporción | Identificar grupos o zonas de POI que quedan sin servicio |
| Factibilidad | Corredor, plan, escenario y método; tiempo Dijkstra, tiempo de escenario, tope 1.5× y margen | Ver qué corredor rompe la restricción y cuánto margen conserva |
| Métodos | Corrida, escenario, franja y método; conteo, mediana/rango de cobertura, tiempo y traslape entre semillas | Comparar robustez de NSGA-II/SPEA2 con una unidad por semilla |

## Esquema del histórico de afluencia

| Objeto | Grano |
|---|---|
| `ridership_snapshot` | Una fila por checksum de fuente |
| `fact_ridership` | Una fila por snapshot, fecha, línea y estación |
| `station_month` | Agregado por snapshot, mes, línea y estación |
| `station_year` | Agregado por snapshot, año, línea y estación |
| `ridership_lattice` | CUBE de mes, línea y estación, con nivel de agregación explícito |

Las cargas se validan antes de publicación; se registran tamaño, encoding, checksum, periodo, conteos y conflictos. La instantánea identifica la versión del origen para que recargas y análisis se puedan reproducir.

El lattice de tres dimensiones tiene `2³ = 8` agrupaciones posibles:

```mermaid
flowchart TB
  A[Mes + línea + estación]
  B[Mes + línea]
  C[Mes + estación]
  D[Línea + estación]
  E[Mes]
  F[Línea]
  G[Estación]
  H[Total Metro]
  A --> B
  A --> C
  A --> D
  B --> E
  B --> F
  C --> E
  C --> G
  D --> F
  D --> G
  E --> H
  F --> H
  G --> H
```

Los arcos representan roll-up (agregar una dimensión). `grouping_level` distingue totales y valores nulos de agrupación. Medidas del lattice: riders acumulados, días estación y media por estación/día.

## Flujo ETL → cubo → RAG → tablero

1. Descargar y conservar la fuente original con procedencia y licencia.
2. Validar tipos, fechas, valores, llaves duplicadas/conflictivas y coordenadas cuando corresponda.
3. Transformar a tablas analíticas con unidades explícitas y guardar reporte compacto JSON.
4. Consultar resúmenes o hechos con SQL parametrizado; no permitir SQL arbitrario originado por lenguaje natural.
5. El índice SQLite FTS5 contiene metodología y resúmenes JSON seleccionados mediante `--evidence-summary`. El recuperador añade citas de documento. Las respuestas cuantitativas del piloto y del histórico se resuelven mediante plantillas SQL parametrizadas en sus respectivos DuckDB.
6. `dashboard.py` presenta las diez consultas del cubo de rutas. `ridership_dashboard.py` presenta las consultas históricas y una tendencia mensual; ambos servidores solo enlazan en loopback.

## Consultas OLAP del piloto

1. Cobertura por método y semilla.
2. Diferencia de cobertura/tiempo contra Dijkstra.
3. POI sin servicio en un plan.
4. Factibilidad por corredor frente al límite de tiempo.
5. Margen restante antes de llegar al límite.
6. Cambios de POI cubiertos entre planes comparables.
7. Orden de planes factibles por menor traslape.
8. Paradas que sirven un POI elegido.
9. Plan más rápido que alcanza la cobertura mínima.
10. Mediana y rango de cobertura, tiempo y traslape entre semillas.

## Consultas del histórico Metro

El RAG enruta preguntas sobre afluencia/pasajeros del Metro al cubo histórico si recibe `--ridership-db`. Dispone de tendencia mensual, total por línea, ranking de estaciones y perfil anual por estación. Los filtros opcionales incluyen año, mes y línea; si la base contiene más de una instantánea, se exige escoger el checksum. Las respuestas se etiquetan con el checksum y declaran alcance metropolitano.

## Parámetros operativos pendientes de validar

Los valores de la tabla permiten reproducir el piloto. No deben interpretarse como decisiones institucionales hasta que el equipo las confirme con su asesor o contraparte urbana.

| Decisión | Valor operativo actual | Validación requerida antes de una recomendación local |
|---|---|---|
| Área de estudio | Límite oficial INEGI 2020 de Benito Juárez; paradas candidatas con tolerancia de 500 m alrededor | Confirmar si el margen debe medirse desde el límite o desde una zona de servicio específica |
| Límite temporal | Ruta no mayor a 1.5× el tiempo mínimo Dijkstra para el mismo corredor/escenario | Confirmar si aplica por corredor o al plan completo y qué fuente define el tiempo de referencia |
| Umbral de cobertura | POI cubierto a 400 m de caminata por red | Confirmar distancia, tipo de usuario y accesibilidad universal |
| Demanda | El catálogo local asigna peso 1 a cada punto; no equivale a demanda observada | Sustituir por aforos, matrícula, servicios, población u otro indicador con unidad y periodo |
| Accesos | `access_verified=false`; candidatos de estación por proximidad geométrica | Revisar entradas reales, cruces, barreras, elevación y conexión a la red peatonal |
| Congestión y cierres | Escenarios del piloto sintético; no hay aforos locales validados | Definir periodo, procedencia de velocidades, cierres y zonas de penalización/exclusión |
| Criterios de optimización | Se comparan tiempo, cobertura y traslape como objetivos separados | Acordar prioridades, mínimos de cobertura, cantidad de rutas y solapamiento aceptable |
| Usuarios y operación | Planeación urbana como caso de uso | Precisar quién interpreta resultados y qué decisión concreta respaldarán |

Mientras estos parámetros sigan abiertos, la salida es exploratoria. El sistema debe conservarlos en la configuración y el manifiesto de cada corrida para comparar escenarios de forma reproducible.

## Reproducibilidad y limitaciones

La configuración contiene EPSG de entrada/salida y las reglas de elegibilidad; las distancias caminables y longitudes se calculan en UTM 14N. La referencia de 1.5× usa Dijkstra nominal por corredor. La cobertura cuenta el peso de cada POI una sola vez si alguna parada válida queda a 400 m caminables.

La prueba sintética valida el código y la estructura, no la accesibilidad real. La red OSM local procesada tiene 23,334 nodos, 58,258 aristas y 84 componentes débiles; 95.54% de sus nodos pertenecen a la componente mayor. El catálogo produjo 427 candidatos, 337 dentro de 50 m y 420 en la componente mayor, pero `access_verified=false` en todos: proximidad geométrica no confirma entradas, cruces, banquetas ni barreras. Los costos general/nocturno/step-free son supuestos de escenario y no mediciones calibradas. El dataset de Metro permite tendencias a escala de ciudad, no atribución causal ni geográfica a una alcaldía concreta.
