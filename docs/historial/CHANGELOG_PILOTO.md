# Bitácora de trabajo · 30 de noviembre al 1 de diciembre de 2026

**Ventana acordada:** hasta las 05:00 de Ciudad de México del 1 de diciembre. Comienzo registrado a las 23:34 del 30 de noviembre. Se conserva la arquitectura Python, DuckDB para analítica y SQLite FTS5 para el corpus.

## Plan y dependencias

| Orden | Trabajo | Evidencia de cierre |
|---|---|---|
| 1 | Obtener fuentes públicas y auditar el ETL de catálogos y afluencia | Versión, tamaño, checksum, periodo, conteos y conciliación |
| 2 | Incorporar hechos históricos de afluencia con granularidad diaria por línea y estación | Carga idempotente, resumen compacto y pruebas |
| 3 | Completar las vistas de cobertura, factibilidad y métodos y las consultas del piloto | SQL ejecutado, comparación sobre universos compatibles y resultados |
| 4 | Exponer resultados en tablero y RAG | Consulta trazable al mismo dato que muestra el tablero |
| 5 | Preparar evidencia para la rúbrica y evaluar clustering con observaciones suficientes | Documentación, reproducibilidad y limitaciones |

## Registro

- Se incorporó el modo Líneas y viajes al planificador. Guarda líneas en el navegador y exporta una red con accesos, paradas y oferta horaria. `service_query` calcula itinerarios y escribe `cube_service`. El ejemplo generado contiene cinco líneas, 50 lugares y 95 combinaciones línea–hora. Se comprobó una consulta directa y un transbordo en una red de prueba controlada.

- Se sustituyó el listado lateral por capas de Metro, Metrobús, hospitales y escuelas. Cada ficha del mapa admite parada obligatoria cuando existe una llegada candidata. Se habilitó calcular entre terminales sin requisitos. Se comprobó el motor con cinco ejemplos, cinco casos sin requisitos y cinco con estación obligatoria.

- El planificador dibuja buffers métricos (EPSG:32614) en torno a ubicaciones de paradas que atienden los puntos obligatorios. Distingue las candidatas de las incluidas en el trayecto por la arista dirigida usada.

- `src.simulation.coverage_evidence` ejecutó 13 consultas y resumió los 8 niveles del lattice. El mapa por celdas de 500 m muestra brechas del plan nominal lateral (55/427 cubiertos, 106 celdas, máximo de 13 sin cobertura por celda). Se añadieron al cubo las consultas de brechas por tipo, servicios críticos y auditoría del tope.

- Se completó la personalización del planificador: terminales en el mapa, estaciones obligatorias, guardado y recuperación JSON, y recálculo con escenarios nominal y demora simulada. La importación valida la versión y restaura la selección.

- Se añadió `src.simulation.route_requests` y su visor HTML. Dijkstra sobre estados de cobertura encuentra el menor tiempo para los puntos obligatorios usando las paradas modeladas. Se generaron cinco ejemplos distintos y se comprobó su factibilidad ejecutando el motor JavaScript.

- El lote `hospital_batch` ejecutó dos reemplazos, reunió 16 resultados y generó comparación en HTML y JSON para el tablero y el asistente. Se consultó el escenario nominal mediante el RAG local. Sustituir sur–norte cubrió el hospital y 53 puntos con 1376.35 s totales nominales.

- Se evaluó una parada hipotética del hospital con los dos corredores originales (0/82 planes cubren el hospital) y un tercer corredor con su propio Dijkstra de referencia (`d6814ba7299dfc0c`, 155 planes, 65/427 nominales con NSGA-II y hospital cubierto).

- Se ejecutaron dos variantes exploratorias con `--walk-budget-m 300` y `--delay-multiplier 1.5`. La comparación abarca 24 grupos y cero incumplimientos del límite entre rutas factibles. El tablero indica origen de la demanda y alcance peatonal. Se corrigió la metodología del RAG para usar el presupuesto de la corrida en vez de 400 m fijos y se consultó el plan de 300 m con sus cifras del cubo.

- Se añadió generación de alternativas vía aristas de llegada, filtrada por el tope de 1.5×. Corrida `65f11c64b769b99d`: 82 planes. NSGA-II, SPEA2 y exacta cubrieron 48 de 427 puntos frente a 23 de Dijkstra en los dos escenarios. `compare_runs` generó 16 grupos de comparación entre corridas y verificó cero rutas factibles por encima del tope.

- La corrida exploratoria `627f94f8ab423fa1` generó 16 planes, cubo DuckDB, mapa y corpus en `outputs/piloto_exploratorio_bj`. En ambos escenarios, el NSGA-II seleccionado coincidió con Dijkstra: cubrió 23 de 427 puntos (5.39%) y mantuvo dos corredores factibles. Tiempos medios: 604.39 s nominal y 607.697 s con demora simulada. La procedencia de la red vial heredada y los accesos físicos siguen pendientes de confirmar.

- Se exportaron los 427 puntos seleccionados por decisión del usuario. El comando `src.simulation.exploratory` comprueba versiones, asigna peso uniforme, propone terminales por extremos geográficos y usa llegadas viales por proximidad. Compara escenario nominal y demora simulada y genera los artefactos del cubo en una carpeta nueva.

- Se amplió `src/graph/pedestrian.py` para solicitar y conservar en GraphML etiquetas OSM relevantes para caminabilidad (`highway`, `surface`, `smoothness`, `lit`, accesos, cruce, escaleras y otras). El resumen compacto incluye porcentaje de cobertura por etiqueta; las ausencias quedan como desconocidas.
- El resumen ETL incorpora QA topológico: conectividad débil, tamaño/proporción de la componente mayor y nodos aislados. Se conserva la red completa para que los componentes pequeños no desaparezcan silenciosamente.
- Se añadió `src/graph/pedestrian_costs.py`: deriva tiempos y costos de caminata general/nocturna y una bandera de tramos sin escaleras conocidas. El perfil `step_free_time` excluye esos segmentos; `stop_coverage` admite seleccionar perfiles y convierte el presupuesto equivalente de 400 m a segundos. Los parámetros son explícitos y configurables; el modo histórico `distance` permanece predeterminado. Documentado que son supuestos de piloto sin calibrar, no validación de accesibilidad.
- Se completó el PBF OSM local: fuente `mexico-261130.osm.pbf`, 649,949,796 bytes, SHA-256 `9ba395d17dc6816fa667b6b2f7b3851c43d2f8f0bfd5aa99f078fdaeb7e38d82`; recorte de 15,831,752 bytes, SHA-256 `54a7000ba03e78b27d26772eb44e2e58cce51c4d17b69f807df222928fdcbd7c`. El flujo se ejecutó con Python 3.11 local en alrededor de un minuto y produjo `data/processed/peatonal.graphml`: 23,334 nodos, 58,258 aristas, 2,150.98 km dirigidos, 84 componentes débiles, 95.54% de nodos en la mayor y cero nodos aislados.
- Se ejecutó `src.ingestion.access_candidates` sobre el catálogo y el GraphML: 427 candidatos (371 POI, 56 transporte), 337 a ≤50 m, 90 fuera de tolerancia, 420 en la componente mayor y 0 accesos verificados. Resúmenes compactos en `data/processed/peatonal.summary.json`, `data/processed/peatonal.etl.summary.json` y `data/processed/access_candidates.summary.json`. Se actualizaron README, arquitectura, reporte, rúbrica y guion; ningún acceso se presenta como confirmado.
- Se añadió `src/ingestion/access_review.py`, que genera un mapa de revisión local con filtros por rol/distancia, estados pendiente/verificado/rechazado, revisor y evidencia requerida, almacenamiento local y exportación/importación JSON validada contra los hashes de catálogo y red. Se generó `outputs/access_review_bj.html` para revisar los 427 candidatos sin cambiar automáticamente su condición no verificada.
- La revisión ahora captura además coordenadas del acceso real (marcándolo sobre el mapa). `src/ingestion/finalize_access_review.py` valida hashes, universo completo de IDs, roles, evidencia y coordenadas; vuelve a anclar los accesos revisados en EPSG:32614 y solo declara elegibles los ubicados a ≤50 m y en la componente mayor. `src/simulation.prepare` exige el manifiesto final y conserva su SHA-256 en la configuración del piloto. La secuencia está implementada pero no se ejecutó porque nadie ha completado decisiones humanas.
- `src/simulation.pipeline` ahora exige `--reviewed-accesses` en corridas reales; valida checksum del informe y de GraphML, elegibilidad, rol, nodo y distancia de cada POI/parada. El manifiesto queda incluido entre los insumos del run. La fixture sintética sigue sin requerir revisión física.
- `src/simulation.prepare` ya no confía en el booleano `access_verified` del borrador por sí solo: consume únicamente coordenadas del manifiesto humano elegible, ancla de nuevo a la red, registra el checksum de revisión y protege la salida existente salvo `--overwrite`; la escritura del JSON es atómica.
- Se regeneró `outputs/access_review_bj.html` con captura de coordenadas de entrada y reanudación por JSON. `compileall` y la ayuda CLI de finalizador, preparador y pipeline terminaron correctamente con Python 3.11 local. No se ejecutó ninguna suite de pruebas ni se inventaron decisiones humanas.
- Por solicitud del usuario, se agregó una selección temporal rápida por casillas en lista y popup del mapa. La ficha muestra tipo esperado (hospital, escuela, Metro/Metrobús); “Guardar selección temporal” descarga solo marcados y trata los no marcados como excluidos. El archivo incluye checksums y `access_verified=false`; no se acepta en el finalizador de accesos.
- Los coeficientes del costo peatonal son supuestos experimentales. La corrida de red real confirma ejecución del ETL, no precisión de los costos ni factibilidad de rutas; el optimizador aún no se corrió con el catálogo y la red real.
- Se revisó el contexto y el cargador de catálogos. El normalizador de DENUE/GTFS ahora incorpora conteos de entrada, salida y exclusiones, fuente, tamaño, ventana geográfica y SHA-256. Estado inicial: implementado, pendiente de pruebas específicas.
- Se obtuvo el recurso oficial de afluencia diaria simple del Metro, publicado el 19 de noviembre de 2026. Archivo local: `data/raw/afluencia_metro_20261119.csv`, 21,328,446 bytes, SHA-256 `357c406ceadd79351bdbf97b29a8faa1b8f6fe6f6e818560a9b1430941d88904`. El ETL finalizó y quedó auditado en el resumen compacto. La fuente cubre la red del Metro de CDMX. [Ficha oficial](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-del-metro-cdmx/resource/0e8ffe58-28bb-4dde-afcd-e5f5b4de4ccb)
- Se inició un intento de adquisición de red peatonal. Su resultado se registrará al finalizar.
- Se añadió `scripts/extract_benito_juarez_pbf.py` para delimitar el PBF nacional con el límite oficial `bj_boundary.gpkg`, aplicar buffer de 500 m en EPSG:32614 y ejecutar `osmium extract` con `complete_ways`. Produce PBF regional y resumen JSON compacto; rechaza extensiones temporales `.opdownload` y no imprime entidades ni geometrías. README y `CONTEXT.md` actualizados.
- No se ejecutó el recorte: la descarga encontrada en `data/raw/` se llama `mexico-261130.osm.pbf.opdownload` y todavía figura como temporal (484,875,788 bytes al revisar). Además, `osmium-tool` y las dependencias geoespaciales no están disponibles en el Python del sistema revisado. El script queda listo; completar descarga, instalar/activar el entorno del proyecto y correr el comando del README.
- Se implementó el siguiente paso PBF→GraphML en `src/graph/pedestrian.py --osm-pbf`: el extra opcional `.[pbf]` fija Pyrosm 0.29.1; el lector out-of-core usa un trabajador y el perfil `walking`, genera grafo NetworkX bidireccional, no simplificado y con todos sus componentes, mide curvas en EPSG:32614 y emite conteo de componentes/checksum sin geometrías al chat. GraphML declara ODbL. Pyrosm aplica su jerarquía de acceso peatonal; esto no verifica en campo banquetas, cruces ni accesos. La ejecución real continúa bloqueada por la descarga `.opdownload`, y Pyrosm no está instalado en el Python disponible.
- Se añadió `scripts/build_pedestrian_network.py` para orquestar recorte + grafo, exigir `--overwrite` ante salidas existentes y reanudar con `--use-existing-regional` después de una falla en el filtro. El resumen de recorte registra SHA-256 del PBF nacional y regional; el manifiesto combinado integra extracción y grafo. En ese momento la fuente todavía estaba descargándose; la ejecución real se documenta arriba.
- El exportador del GraphML y su resumen usa temporales locales y reemplazo al finalizar para reducir el riesgo de dejar salidas parciales si falla la escritura. La rúbrica y el borrador final ahora distinguen que el ETL está implementado pero aún no se ha ejecutado con una red real.
- Se agregó `src/ingestion/access_candidates.py`: lee las dimensiones de catálogo y el GraphML, proyecta puntos/nodos a EPSG:32614, propone el nodo más cercano con distancia y componente débil, conserva fuente/checksum por registro y deja `access_verified=false` para todos. Emite reporte detallado y resumen compacto en JSON; no se ejecutó al faltar la red real.
- Intento de ejecución del recorte + GraphML solicitado: no se generó ningún artefacto porque la única entrada sigue siendo `mexico-261130.osm.pbf.opdownload` (484,875,788 bytes) y no está el PBF regional. Python 3.11 del piloto carece de dependencias; `.venv` Python 3.12 tiene `pydantic_core` incompatible y tampoco cuenta con Pyrosm ni `osmium-tool`. No se procesó ni expuso contenido espacial.
- Para instalar directamente en Python 3.11 local, el intento inicial reveló un conflicto: Pyrosm 0.29.1 requiere PyArrow ≥19.0.1, mientras el proyecto fijaba PyArrow <18. Se alinearon `pyproject.toml` y `requirements.txt` a PyArrow 19.0.1, y el recorte pasó de `osmium-tool` a `Pyrosm OSM.to_pbf` con polígono exacto; así el flujo usa solo el intérprete local y no requiere instalar un ejecutable externo.
- Se instalaron en `.pilot-python` paquetes del proyecto y el extra PBF, incluidos Pyrosm 0.29.1, PyArrow 19.0.1, GeoPandas, OSMnx, NetworkX y SciPy. Se verificaron imports/versiones y firmas de `OSM.to_pbf`/`OSM.get_graph` antes de procesar el PBF completo.
- Se endureció `extract_benito_juarez_pbf.py`: valida extensión, rutas y buffer finito antes de procesar; no permite que una salida coincida con el límite, y protege tanto el PBF existente como su resumen salvo `--overwrite`. El resumen ahora se escribe de manera atómica.

## Recuperación

### Hito 02 · ETL, cubos y perfiles

- El ETL histórico cargó 415,350 filas aceptadas en `data/processed/historico.duckdb`. La instantánea descargada abarca del 1 de enero de 2021 al 31 de octubre de 2026. Se contabilizaron cero rechazos por las reglas implementadas y cero duplicados de clave día–línea–estación. Se añadió reparación reversible para nombres UTF-8 publicados con decodificación Latin-1; los perfiles se recalcularon. El ETL mantiene historial por checksum. Las pruebas previas incluyeron recarga idempotente, fechas alternativas y registros conflictivos.
- Sobre 2025 se obtuvieron 195 pares línea–estación con doce meses y al menos 300 días observados. K-Means se aplicó a afluencia diaria media transformada con logaritmo, razón fin de semana/entre semana y coeficiente de variación. Se estandarizaron las variables; se compararon k=2 a 6, con ocho inicializaciones por k. El máximo de silhouette fue 0.796 con dos grupos de 3 y 192 observaciones. El grupo pequeño presenta alta variabilidad relativa. Una revisión de interrupciones del servicio sería necesaria para explicar su causa. El resultado es metropolitano.
- Se agregaron vistas de dimensiones, selección por semilla y tres cubos en `src/simulation/cubes.sql`. La demostración sintética y la serie histórica son universos distintos. Las diez consultas parametrizadas y el tablero local se encuentran en `queries.py` y `dashboard.py`. La prueba funcional de las diez consultas pasó.
- El nuevo intento de red peatonal volvió a agotar el tiempo de espera de Overpass. No se publicaron resultados nuevos de accesibilidad real.
- El índice de recuperación acepta resúmenes analíticos JSON elegidos con `--evidence-summary`; se ampliaron las intenciones para cobertura, comparación de métodos, factibilidad y traslape. Las respuestas cuantitativas del piloto y de afluencia usan SQL parametrizado en bases separadas. El cubo histórico expone tendencia mensual, total por línea, ranking de estaciones y perfil anual.
- Se añadió `docs/ARQUITECTURA_CUBO_RAG.md` con dominios y granos, hechos/dimensiones, consultas, flujo y límites de interpretación. README actualizado para ETL, RAG, consultas y tablero.
- El ranking histórico reveló texto UTF-8 mal decodificado. El ETL ahora repara esa forma solo si la conversión Latin-1→UTF-8 es reversible; se reconstruyó la base, se regeneraron perfiles/RAG y el resumen conserva la regla aplicada. Verificación compacta: salida del ranking con 20 registros y sin secuencias mojibake.
- Se recompiló `src/`, Ruff no reportó errores y el recorrido directo de funciones del tablero/cubo devolvió 10 consultas, 8 filas para cobertura nominal y 12 meses históricos. El proceso HTTP inicia y enlaza en loopback; el entorno de agente bloquea el acceso de sockets al endpoint local, así que no se completó un GET de punta a punta.
- Se añadió un segundo tablero en `src/ingestion/ridership_dashboard.py` para el cubo Metro: tendencia mensual con gráfica y tablas de totales por línea, ranking de estaciones y perfil anual. Las cuatro funciones de consulta respondieron con datos; servidor atado a loopback.
- Se leyó la rúbrica de Práctica 6 y se documentó punto por punto qué evidencia ya existe y qué falta en `docs/RUBRICA_PRACTICA6.md`, incluidos los cinco entregables obligatorios y el extra opcional de Google Cloud.
- Se amplió la arquitectura con diagramas de extremo a extremo, CRISP-DM, constelación de hechos y lattice de 8 agrupaciones. Se preparó `docs/REPORTE_FINAL_BORRADOR.md` con resultados observados, limitaciones y espacios pendientes, sin afirmar que el piloto sintético sea una validación real de BJ.

### Hito 03 · Catálogos geoespaciales locales

- Se descargaron recursos abiertos del portal CDMX bajo CC-BY-4.0-ESP: límite de alcaldías INEGI 2020, hospitales y centros de salud, escuelas públicas/privadas, estaciones Metro y Metrobús. Los archivos originales y checksums permanecen en `data/raw/`.
- `src/ingestion/cdmx_catalog.py` verifica procedencia por SHA-256, extrae ZIP con control de rutas, filtra al polígono oficial BJ y reproyecta a EPSG:32614. El ETL creó `bj_catalog.duckdb`, `bj_boundary.gpkg` y `bj_catalog_summary.json` sin imprimir geometrías.
- Auditoría: 371 POI (76 escuelas públicas, 294 privadas y 1 unidad de salud gubernamental) y 56 puntos de transporte a ≤500 m del límite (26 Metro, 30 Metrobús). 76 entidades geométricas no puntuales quedaron fuera del catálogo de paradas. Las categorías no cubren todos los servicios; todos los pesos son 1 y los accesos continúan sin verificar.
- Las estaciones se identifican como candidatas geográficas, no como entradas peatonales; las capas tienen distinta antigüedad. El catálogo aún no se conecta con el optimizador porque falta red peatonal real y revisión de accesos/terminales.
- Se actualizó el reporte borrador, la matriz de rúbrica, la arquitectura, el README y los checkpoints para conservar el nuevo catálogo y su límite.
- El RAG acepta `bj_catalog_summary.json` como evidencia y puede consultar `bj_catalog.duckdb` con SQL parametrizado para conteos/listados de POI y estaciones, sin devolver coordenadas.
- `src/ingestion/catalog_map.py` generó `outputs/mapa_catalogos_bj.html` con 427 puntos y capas por tipo, límite oficial y buffer 500 m. El mapa advierte que no prueba acceso peatonal ni demanda observada.
- Se corrigió la trazabilidad del manifiesto: los checksums de resúmenes RAG y las consultas auxiliares ahora participan en el `run_id`/hash de código. Corrida vigente: `197e7e563be0e248`.
- Revisión final incremental: `python -m compileall -q src scripts` terminó correctamente con Python 3.12.10; Ruff pasó en los diez módulos modificados/relevantes de ETL, consultas, RAG, pipeline y tableros. No se ejecutó la suite de pruebas en esta fase.
- `CONTEXT.md` conserva 385 palabras, por debajo del límite de 500. El ejecutable Python 3.11 descrito en el README no está presente en la ruta `.pilot-python\Scripts`; para esta revisión se usaron el Python del sistema y Ruff de `.venv`. Conviene confirmar el entorno 3.11 al reproducir en la máquina de desarrollo.
- El resumen espacial registra 371 POI y 56 candidatas de transporte, pero sin accesos revisados ni pesos observados. Aunque ya hay una red peatonal OSM local, el optimizador aún no se debe presentar como validado para accesibilidad real.
- Se corrigió la introducción del README para distinguir metas del proyecto, piloto sintético, catálogo local y resultados heredados. También se retiró la afirmación de que hay 18 pruebas aprobadas y se etiquetaron las métricas anteriores como pendientes de reproducir.
- Checkpoint `07-final` creado bajo `tmp/checkpoints/2026-11-30/` con ZIP del código/documentación, resúmenes, mapas y bases procesadas. Se verificaron el manifiesto y los nombres/tamaños de los artefactos; los datos crudos no se incluyeron.
- Se documentaron los parámetros aún por confirmar antes de un uso urbano operativo: alcance del límite 1.5×, distancia caminable, pesos de demanda, accesos, congestión y prioridades multiobjetivo. `CONTEXT.md` se condensó para permanecer bajo el límite de contexto del repositorio.
- Se redactó `docs/PRESENTACION_GUION.md` como guion de 12 láminas con cifras acotadas, fuentes, notas del presentador y pendientes para evitar completar datos no confirmados. El deck final, capturas y video requieren evidencia de la máquina del equipo.
- Revisión tras documentar parámetros y guion: Ruff pasó sobre todo `src/`; `compileall` pasó en `src/` y `scripts/`; `CONTEXT.md` conserva 220 palabras. No se ejecutaron pruebas automatizadas en esta fase.
- Se generó una presentación editable de 12 diapositivas en `outputs/presentacion_borrador/presentacion_benito_juarez_borrador_v2.pptx`, con notas del presentador, diagrama estrella, lattice, cifras trazables y marcas de datos pendientes. Su portada usa una ilustración conceptual, no un mapa real.
- La presentación pasó validación estructural y de diseño: 12 diapositivas 16:9, notas en las 12, Arial uniforme, cero hallazgos de geometría y cero hallazgos de integridad del paquete. Se revisaron visualmente las 12 láminas. Hash SHA-256: `b00377a89a5d9429ee1a19b25a33354225111344622fd6a4d203ddd217ec60ec`.
- Spaces no permitió editar el documento conectado: el espacio de trabajo no estaba disponible para la cuenta y el documento personal quedó en solo lectura. Se guardó el PPTX validado en el repositorio. La publicación local usó copia del candidato validado porque Windows bloqueó enlaces duros; ambos archivos coinciden en SHA-256.
- La revisión y la presentación se terminaron aproximadamente a las 05:33 de Ciudad de México, 33 minutos después de la ventana acordada de las 05:00.
- El checkpoint vigente se generará al cerrar este hito, incorporando código, documentación, ilustración y presentación.

### Comandos para reproducir

Desde Python 3.11 con las dependencias del proyecto:

```powershell
python -m src.ingestion.ridership data/raw/afluencia_metro_20261119.csv data/processed/historico.duckdb --source-url https://datos.cdmx.gob.mx/dataset/afluencia-diaria-del-metro-cdmx/resource/0e8ffe58-28bb-4dde-afcd-e5f5b4de4ccb
python -m src.ingestion.ridership_profiles data/processed/historico.duckdb outputs/perfiles_metro_2025 --snapshot 357c406ceadd79351bdbf97b29a8faa1b8f6fe6f6e818560a9b1430941d88904 --year 2025
python -m src.ingestion.cdmx_catalog
python -m src.ingestion.catalog_map
python -m src.simulation.pipeline --synthetic --output outputs/piloto_nocturno --evidence-summary data/processed/afluencia_357c406ceadd_summary.json --evidence-summary outputs/perfiles_metro_2025/profiles_summary.json --evidence-summary data/processed/bj_catalog_summary.json
python -m src.simulation.dashboard outputs/piloto_nocturno/pilot.duckdb
python -m src.ingestion.ridership_dashboard data/processed/historico.duckdb
python -m src.simulation.pipeline --output outputs/piloto_nocturno --ridership-db data/processed/historico.duckdb --question "Muestra la tendencia mensual de afluencia del Metro en 2025"
python -m src.simulation.pipeline --output outputs/piloto_nocturno --catalog-db data/processed/bj_catalog.duckdb --question "¿Cuántas escuelas públicas hay en BJ?"
```

### Ubicación de los respaldos

Los checkpoints se guardan en `tmp/checkpoints/2026-11-30/`. Cada hito contiene un archivo de estado y una copia del código correspondiente. Usar el último checkpoint verificado y consultar sus instrucciones antes de reanudar. Comparar archivos antes de restaurarlos para preservar cambios posteriores. Los datos originales versionados se conservan en su ubicación y se identifican por huella.
