# Planeación de movilidad urbana y cobertura de demanda en Benito Juárez

**Reporte de arquitectura de minería de datos · Borrador sujeto a validación del equipo**

| Dato de portada | Completar |
|---|---|
| Integrantes | `[nombres completos]` |
| Grupo y materia | `[grupo / materia]` |
| Docente | `[nombre]` |
| Fecha de entrega | `[fecha]` |

> Este borrador usa evidencia que sí está disponible y etiqueta los vacíos. El piloto reciente de optimización es sintético; la serie de afluencia Metro es metropolitana. No reporta accesibilidad real de Benito Juárez como resultado comprobado.

## Capítulo 1. Definición del proyecto

### 1. Resumen ejecutivo

Se construyó un prototipo de análisis de movilidad que compara rutas por tiempo, cobertura ponderada de puntos de interés y traslape, bajo un límite de 1.5 veces el tiempo de Dijkstra nominal. El sistema incorpora optimización multiobjetivo, cubos DuckDB, consultas parametrizadas, recuperación documental y tableros locales. Se integró y auditó una serie diaria oficial de afluencia del Metro CDMX de 2021 a 2026, y se generaron perfiles anuales por estación. La ejecución de rutas disponible es sintética; faltan fuentes espaciales y demanda validadas para demostrar resultados específicos de Benito Juárez.

### 2. Objetivos

**General.** Diseñar un sistema reproducible que permita comparar planes de transporte urbano en Benito Juárez mediante factibilidad de tiempo, cobertura potencial de demanda y redundancia de rutas.

**Específicos.**

1. Normalizar y auditar fuentes espaciales, operativas e históricas con procedencia y checksum.
2. Representar rutas como grafo dirigido y medir distancias caminables en un CRS métrico.
3. Comparar Dijkstra con NSGA-II, SPEA2 y búsqueda exacta acotada, respetando el máximo 1.5× por corredor.
4. Consultar cobertura, factibilidad, métodos y perfiles históricos con cubos y SQL parametrizado.
5. Comunicar resultados y limitaciones mediante RAG y tableros reproducibles.

### 3. Planteamiento del problema

El camino de menor tiempo no necesariamente atiende mejor la demanda de hospitales, escuelas, estaciones y otros puntos de interés. El problema de decisión es seleccionar rutas que aumenten la cobertura ponderada y controlen el traslape sin exceder el tiempo permitido ni usar enlaces bloqueados.

Preguntas que el sistema está diseñado para responder:

- ¿Qué planes cubren más peso de demanda y qué zonas/tipos de POI quedan fuera?
- ¿Qué corredores cumplen el límite `tiempo ≤ 1.5 × Dijkstra nominal` en cada escenario?
- ¿Cuánto tiempo y cobertura adicionales requiere una solución bioinspirada frente a Dijkstra?
- ¿Cómo cambian cobertura y factibilidad con congestión o cierres?
- ¿Qué patrones mensuales/anuales aparecen en la afluencia registrada del Metro CDMX?

La última pregunta describe el Metro de toda la ciudad. No permite atribuir viajes a la alcaldía sin una correspondencia geográfica y una fuente localizada.

### 4. Diseño de la solución, alcance y supuestos

La red se modela como grafo dirigido ponderado. Dijkstra establece la referencia; las rutas candidatas se comparan por tiempo, cobertura de peso y traslape. El límite es inclusivo y se calcula por corredor respecto a la referencia nominal. Un POI se cuenta una sola vez por plan cuando puede caminarse desde alguna parada válida en 400 m o menos por la red peatonal.

El prototipo conserva separados el catálogo local de Benito Juárez, el piloto de rutas y el histórico de afluencia. La cobertura de rutas es demanda potencial configurada y, en la corrida de esta noche, sintética. Se asume que los pesos configurados son proxies de demanda; deben validarse con aforos, datos oficiales o criterios participativos. El tiempo de ruta suma impedancias viales; no incluye actualmente espera, ascenso/descenso ni transbordos.

**Alcance implementado:** ETL histórico y de catálogos geoespaciales, modelo multidimensional, tres cubos de rutas, cuatro análisis históricos, RAG con evidencia y dos tableros locales. **Fuera de la validación actual:** ejecución completa sobre red peatonal real, accesos y terminales revisados, y pesos de demanda observados en Benito Juárez.

### 5. Organización del equipo

| Responsabilidad requerida | Persona asignada |
|---|---|
| Líder y coordinación | `[pendiente]` |
| ETL y procedencia de fuentes | `[pendiente]` |
| Base de datos y modelo OLAP | `[pendiente]` |
| Machine Learning | `[pendiente]` |
| Dashboard y evidencia | `[pendiente]` |

## Capítulo 2. Entendimiento y análisis de datos

### 6. Fuentes disponibles

| Fuente | Estado y formato | Cobertura / metadatos comprobados | Límite |
|---|---|---|---|
| Afluencia diaria simple del Metro CDMX | CSV oficial; 21,328,446 bytes; 415,350 filas aceptadas; licencia reportada CC BY 4.0 | 2021-01-01 a 2026-10-31; 450 pares línea–estación antes de normalización de texto y 449 después; checksum `357c406c…d88904`; frecuencia diaria | Toda la red Metro CDMX; sin coordenadas de acceso por estación. [Ficha y recurso](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-del-metro-cdmx/resource/0e8ffe58-28bb-4dde-afcd-e5f5b4de4ccb) |
| Límite de alcaldías INEGI Marco Geoestadístico 2020 | Shapefile ZIP; 197,576 bytes; CC BY 4.0 | 1 polígono de Benito Juárez seleccionado; origen EPSG:4326, análisis EPSG:32614. [Recurso](https://datos.cdmx.gob.mx/dataset/alcaldias/resource/8648431b-4f34-4f1a-a4b1-19142f944300) | Marco 2020; el límite procesado está en `data/processed/bj_boundary.gpkg` |
| Hospitales y centros de salud CDMX | CSV; 6,306 bytes; 27 filas; CC-BY-4.0-ESP | 1 punto dentro de BJ. [Ficha](https://datos.cdmx.gob.mx/dataset/hospitales-y-centros-de-salud) | Lista unidades del Gobierno CDMX, no todo el sistema de clínicas privadas |
| Escuelas públicas CDMX | Shapefile ZIP; 148,046 bytes; 2,242 entidades; CC-BY-4.0-ESP | 76 puntos dentro de BJ. [Ficha](https://datos.cdmx.gob.mx/dataset/escuelas-publicas) | Revisar que el inventario cubra todos los niveles escolares |
| Escuelas privadas CDMX | Shapefile ZIP; 260,792 bytes; 3,659 entidades; CC-BY-4.0-ESP | 294 puntos dentro de BJ. [Ficha](https://datos.cdmx.gob.mx/dataset/escuelas-privadas) | Revisar clasificación y vigencia del inventario |
| Estaciones/líneas Metro | Shapefile ZIP; 42,069 bytes; 207 entidades; CC-BY-4.0-ESP | 26 geometrías punto dentro del límite más 500 m; 12 geometrías no puntuales excluidas. [Ficha](https://datos.cdmx.gob.mx/dataset/lineas-y-estaciones-del-metro) | Capa de 2021; las estaciones no identifican entradas accesibles |
| Estaciones/líneas Metrobús | Shapefile ZIP; 51,932 bytes; 388 entidades; CC-BY-4.0-ESP | 30 geometrías punto dentro del límite más 500 m; 64 geometrías no puntuales excluidas. [Ficha](https://datos.cdmx.gob.mx/dataset/geolocalizacion-metrobus) | Revisar cambios y validar acceso peatonal a cada estación |
| Red peatonal OpenStreetMap / Geofabrik | PBF nacional de 649,949,796 bytes; recorte local PBF de 15,831,752 bytes; ODbL | SHA-256 fuente `9ba395d1…e7e38d82`; 23,334 nodos, 58,258 aristas, longitud dirigida 2,150.98 km y 84 componentes débiles; recortada al límite BJ más 500 m | [Extracto fechado](https://download.geofabrik.de/north-america/mexico/mexico-261130.osm.pbf); 95.54% de nodos en componente mayor. Tags/costos tienen faltantes y supuestos; accesos no verificados |
| Resumen de red vial LSCC existente | Metadatos JSON; archivo GraphML presente | 5,618 nodos, 11,062 aristas, 979.46 km, componente fuertemente conexa, EPSG:32614; resumen indica Benito Juárez | La procedencia, fecha de extracción y correspondencia con el código actual no se verificaron durante esta ejecución |
| Resumen de baseline OD existente | Metadatos JSON; Parquet de rutas presente | 150 pares OD; 169,436 viajes simulados; tiempo medio 130.54 s y distancia media 1,528.23 m según el resumen | No se reprodujo en esta corrida nocturna; validar configuración, pesos y fuente antes de citar como resultado final |
| Resumen de optimización heredado | Metadatos JSON | 20 soluciones Pareto; tiempo reportado baja 18.66%; cobertura reportada cambia de 55.0% a 50.7% (−4.3 puntos porcentuales) | Es una señal de que mejorar tiempo puede empeorar cobertura; no se reprodujo ni debe mezclarse con el piloto sintético nuevo |
| Fixture sintético de rutas | Generado localmente; DuckDB/Parquet/JSON | 2 corredores, 12 POI, 3 escenarios; corrida `197e7e563be0e248`, 35 planes; el manifiesto fija checksums de tres resúmenes RAG | Sirve para validar código y consultas; no representa geometría ni demanda real de la alcaldía |

Los resúmenes auditables están en `data/processed/afluencia_357c406ceadd_summary.json`, `data/processed/network_summary.json`, `data/outputs/baseline_metrics.json`, `data/outputs/optimization_summary.json` y `outputs/piloto_nocturno/pilot_summary.json`.

### 7. Exploración inicial

La instantánea Metro contiene observaciones diarias para cientos de pares línea–estación a lo largo de casi seis años. Para clustering se seleccionaron 195 pares línea–estación con doce meses y al menos 300 días en 2025. Las variables fueron media diaria, razón de afluencia de fin de semana frente a día hábil y coeficiente de variación.

El ETL reportó cero filas inválidas, duplicados de llave o conflictos para la instantánea procesada. Corrigió nombres en los que texto UTF-8 se había decodificado como Latin-1, siempre que la conversión inversa fuera válida. La normalización redujo el conteo de etiquetas línea–estación de 450 a 449; este efecto debe quedar como parte de la auditoría, no interpretarse como reducción de estaciones físicas.

El catálogo espacial reúne 371 POI: 76 escuelas públicas, 294 privadas y 1 unidad de salud listada por el gobierno. Se obtuvieron 56 puntos candidatos de transporte dentro del límite oficial más 500 m: 26 Metro y 30 Metrobús. Los POI usan peso uniforme 1 y todos los accesos permanecen sin verificar.

### 8. Problemas detectados

- El ranking de estaciones reveló nombres con mojibake; el ETL incorporó reparación reversible y regeneró la base.
- Los resúmenes no cuantifican valores faltantes geográficos porque la fuente de afluencia no contiene geometrías.
- No hay una relación validada entre la afluencia Metro y los nodos/aristas de la red peatonal de Benito Juárez.
- La fuente de salud produjo una sola unidad atribuida a BJ; ampliar clínicas y validar cobertura es necesario.
- El buffer selecciona candidatos de transporte, pero las capas no certifican entradas, pasillos ni continuidad peatonal.
- Las consultas a Overpass fallaron, pero el PBF nacional se procesó localmente: se recortó con límite oficial + 500 m y se generó `data/processed/peatonal.graphml`, junto con resúmenes compactos y costos experimentales por perfil. La red tiene 84 componentes débiles y siete candidatos están fuera de la componente mayor; además, 90 candidatos quedan a más de 50 m. La generación de anclajes es preliminar y ninguno ha sido verificado en campo.
- Se generó `outputs/access_review_bj.html`, un mapa local para registrar verificación, rechazo o pendientes con revisor, evidencia y coordenadas del acceso; `backend/sources/finalize_access_review.py` validará los checksums y reanclará al GraphML las coordenadas confirmadas. El mapa es una herramienta de captura, no evidencia de que los accesos ya fueron inspeccionados.
- No se debe confundir cobertura vial con cobertura caminable: la unión POI–parada requiere red peatonal y accesos verificados.

### Resultado adicional del piloto exploratorio

Entre las variantes de dos corredores, NSGA-II logró su mayor cobertura al conservar oeste–este y sustituir sur–norte por un corredor hacia el hospital. Cubrió 53 de 427 puntos, incluido el hospital, frente a 48 con los dos corredores originales. La suma nominal de tiempos fue de 1,376.35 s, frente a 1,481.51 s. El cubo no registró excesos del límite de 1.5× en las rutas factibles de las cuatro variantes comparadas. Los accesos, pesos y demoras corresponden a los supuestos exploratorios del piloto. Ver [valoración](VALORACION_PILOTO_BJ.md).

### 9. CRISP-DM

1. **Comprensión del negocio:** comparar acceso a servicios y tiempos, limitando desvíos a 1.5× la referencia.
2. **Comprensión de datos:** auditar un histórico Metro metropolitano y revisar resúmenes de red/OD existentes.
3. **Preparación:** transformar afluencia diaria, construir vistas de mes/año/CUBE; normalizar catálogos y preparar redes/configuración del piloto.
4. **Modelado:** comparar optimizadores de rutas y agrupar perfiles anuales Metro con K-Means.
5. **Evaluación:** medir cobertura, factibilidad, tiempo, traslape, estabilidad entre semillas y silhouette.
6. **Despliegue propuesto:** DuckDB, RAG SQLite FTS5, consultas parametrizadas y dashboards loopback. Es un despliegue local de prototipo, no producción.

El diagrama de fases y su ciclo de retroalimentación están en `docs/ARQUITECTURA_CUBO_RAG.md`.

## Capítulo 3. Arquitectura de minería de datos

### 10. Arquitectura general

El flujo conecta fuentes → ETL → catálogo espacial/BD histórica/BD piloto → cubos/lattice → SQL y recuperación FTS5 → asistente CLI/tableros. El diagrama en `docs/ARQUITECTURA_CUBO_RAG.md` separa productos y señala que el catálogo real todavía no se conecta al optimizador.

### 11. Infraestructura tecnológica

La ejecución observada usó Python 3.11.17 en entorno Windows. Versiones de la corrida piloto según su manifiesto: NetworkX 3.6.1, Pydantic 2.14.1, DuckDB 2.0.0, DEAP 1.4.4 y Folium 0.20.0. El ETL histórico usa SciPy/NumPy; SQLite FTS5 indexa metodología y resúmenes. El dashboard usa HTTP estándar de Python en loopback.

**No capturado todavía:** modelo de CPU, núcleos, RAM total/libre y capacidad de almacenamiento de la computadora que ejecutará la entrega. CIM no estuvo disponible en el entorno del agente. Recopilar estos valores en la máquina del equipo; no atribuirlos a los valores de este entorno. El código no usa actualmente Spark, PostgreSQL, DBeaver ni Metabase; se adoptó DuckDB para analítica local columnar y SQLite FTS5 para texto. Si la rúbrica exige las herramientas listadas como obligatorias, confirmar con el profesor antes de cambiar el stack.

### 12. Flujo ETL

**Catálogos espaciales:** descarga de recursos oficiales; verificación SHA-256; extracción segura de ZIP; selección del límite BJ; transformación a EPSG:32614; recorte de POI dentro del polígono y estaciones en un buffer de 500 m; validación de CRS/geometría/coordenadas; salida DuckDB, GeoPackage y resumen JSON.

**Afluencia Metro:** extracción del CSV oficial; cálculo SHA-256 y detección de encoding; parseo de fechas; normalización reversible de nombres; validación de valores/llave; conteo de inválidos, conflictos y duplicados; carga idempotente por checksum; actualización de vistas mensual/anual/lattice y escritura del reporte JSON.

**Rutas:** lectura de configuración Pydantic y redes GraphML; verificación de direccionalidad; cálculo de costos y referencias; simulación de escenarios; escritura transaccional de hechos DuckDB, Parquet y manifiesto.

El código de ejecución está en `backend/sources/cdmx_catalog.py`, `backend/sources/ridership.py`, `backend/sources/catalog.py` y `backend/analytics/analytics.py`. Los diagramas se encuentran en la arquitectura técnica; los comandos reproducibles aparecen en `docs/historial/CHANGELOG_PILOTO.md`.

### 13. Modelo multidimensional

El piloto usa una constelación de hechos: `fact_plan` (un plan candidato), `fact_route` (un corredor dentro del plan), `fact_coverage` (un POI por plan) y `bridge_stop_poi` (relación de servicio). Comparte dimensiones de corrida, escenario, método, franja, corredor y POI. Sus medidas incluyen pesos elegibles/cubiertos, cobertura, tiempos, longitud, traslape, margen y conteo de rutas factibles.

El histórico usa `fact_ridership` al grano snapshot–fecha–línea–estación; roll-ups a mes/año añaden riders, días, media, razón fin de semana y variación. Los detalles y diagramas están en `docs/ARQUITECTURA_CUBO_RAG.md`.

### 14. Lattice de cubos

El cubo histórico tiene tres dimensiones (`month`, `line`, `station`) y ocho agrupaciones de roll-up posibles. El campo `grouping_level` identifica los niveles, incluyendo el total. El piloto incluye tres cubos analíticos y un roll-up de cobertura por zona/tipo. La arquitectura muestra las combinaciones; `backend/sources/ridership.py` genera el CUBE histórico.

### 15. Cubos implementados

1. `cube_coverage`: cuánto peso elegible queda cubierto y cortes por tipo/zona.
2. `cube_feasibility`: comparación del tiempo observado/simulado con referencia y límite por corredor.
3. `cube_methods`: comparación de métodos y estabilidad entre semillas.

El histórico Metro publica además `ridership_lattice` con afluencia. Consultas disponibles: cobertura por método, comparación con Dijkstra, POI no atendidos, factibilidad, margen, cambios de cobertura, traslape, paradas/POI, plan rápido con umbral y estabilidad; en histórico, tendencia mensual, totales de línea, ranking y perfiles anuales.

### 16. Machine Learning

K-Means se usa para explorar perfiles anuales de estación/línea, con variables numéricas transformadas y escaladas. No se aplica OHE ni StringIndexer porque no hay variables categóricas como predictores del modelo actual. La biblioteca es SciPy, no Spark MLlib; la comparación entre stacks queda fuera de la implementación realizada.

### 17. Clustering

Se eligió el agregado anual Metro por disponibilidad y continuidad de observaciones: 195 pares línea–estación con doce meses y al menos 300 días observados en 2025. Las características se estandarizaron; la afluencia media se transformó con `log1p`. Se comparó K-Means para k=2…6, ocho reinicios por k y semilla reproducible.

El mayor silhouette fue 0.7957 para k=2. Los grupos resultantes contienen 3 y 192 pares. El grupo pequeño presenta media de 2,109 viajes por día y variación relativa de 2.76; el grupo grande, cerca de 17,880 viajes diarios y variación de 0.278. Son perfiles descriptivos, no causas ni categorías oficiales. El grupo pequeño puede requerir revisión de eventos, ceros e interrupciones del servicio.

## Capítulo 4. Resultados y hallazgos

### 18–20. Resultados y su interpretación

- **Afluencia histórica:** 415,350 de 415,350 registros pasaron las validaciones definidas; periodo de enero de 2021 a octubre de 2026. Es actividad del Metro de la ciudad completa.
- **Clustering:** dos perfiles por escala/variabilidad, con fuerte desequilibrio 3 vs. 192. El silhouette es una métrica interna; no demuestra utilidad predictiva ni explica causas.
- **Optimización heredada:** el archivo de resumen registra una mejora de tiempo y a la vez una disminución de cobertura. Antes de incorporarlo al resultado final, reproducir la corrida y verificar que ambos métodos usen iguales POI, demanda, configuración y restricción.
- **Piloto nocturno:** la fixture sintética produce 35 planes y permite validar los cubos/consultas. No mide accesibilidad ni demanda real de Benito Juárez.

### 19. Visualizaciones

`outputs/mapa_catalogos_bj.html` presenta 427 puntos de POI/transporte y el límite/buffer para revisión espacial. `backend/api/ridership_dashboard.py` presenta tendencia mensual y tablas históricas; `backend/api/dashboard.py` explora cubos de rutas; `outputs/piloto_nocturno/mapa.html` representa la fixture sintética de forma esquemática. El equipo debe abrir y revisar los productos en su máquina y adjuntar capturas legibles al reporte y al video. No hay un heatmap de demanda local real validado.

### 21. Interpretación del clustering

El grupo mayor representa estaciones con afluencia media más alta y menor variación relativa dentro del año observado. El grupo menor agrupa tres perfiles de menor media y mayor variación; con tres observaciones agregadas no debe asignársele una causa ni recomendarse una intervención específica. El clustering ayuda a priorizar inspección, no sustituye datos de servicio, accesibilidad o contexto local.

## Capítulo 5. Conclusiones

### 22. Conclusiones generales

La arquitectura de datos, cubos, consultas y recuperación es ejecutable en un piloto reproducible. El ETL histórico permite auditar fuentes y descubrir perfiles temporales del Metro. El reto pendiente es conectar información operativa y peatonal de calidad con la demanda de Benito Juárez y demostrar la comparación de rutas sobre esas mismas fuentes.

La decisión algorítmica no debe premiar solo tiempo: el resumen heredado muestra una posible pérdida de cobertura junto con rapidez. La evaluación final debe presentar la frontera de compromiso entre cobertura, tiempo y traslape y aplicar el límite por corredor en todos los escenarios.

### 23. Aplicación y escalabilidad

Con redes y POI validados, el sistema podría comparar accesibilidad potencial a hospitales, escuelas y transporte; priorizar huecos de servicio; y analizar la resiliencia ante congestión/cierres. Los usuarios potenciales serían planeación urbana, movilidad y equipos de análisis geoespacial. Para escalar: incorporar ingestiones versionadas, telemetría/tiempos observados, gestión de actualizaciones, validación participativa de accesos y despliegue con controles de acceso y monitoreo.

### 24. Google Cloud (actividad opcional)

No se implementó. Una propuesta futura podría almacenar originales en Cloud Storage, ejecutar ETL en Cloud Run Jobs o Dataflow según volumen, persistir hechos analíticos en BigQuery y publicar un servicio/API con autenticación y panel protegido. Debe acompañarse con costos, IAM, manejo de secretos, retención, región y límites de uso antes de presentarse como solución desplegada.

## Evidencia y reproducibilidad

La bitácora `docs/historial/CHANGELOG_PILOTO.md` contiene comandos. El checkpoint de este borrador registra estados y hashes en `tmp/checkpoints/2026-11-30/07-final/CHECKPOINT.json`. Para cerrar el reporte hay que adjuntar capturas reales de ejecución, consultas SQL, salidas JSON, clustering y dashboards, conservar `run_id`, checksum, semilla y versión de dependencias y completar los campos del equipo. Los datos de demostración y cualquier resultado heredado deben etiquetarse como tales.
