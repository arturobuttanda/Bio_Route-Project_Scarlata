# Contexto del piloto de movilidad

- Fase: ETL, cubo analítico y RAG del piloto Benito Juárez. Plan: `Plan_2_semanas_Benito_Juarez.html`; arquitectura/decisiones: `docs/ARQUITECTURA_CUBO_RAG.md`.
- En `src/simulation/`: Dijkstra de referencia, límite inclusivo 1.5×, cobertura única a 400 m caminables, NSGA-II, SPEA2, búsqueda exacta acotada y costos/escenarios configurables.
- Pipeline genera DuckDB, Parquet, manifiesto, resumen, corpus FTS5 y mapa esquemático. Corrida vigente `197e7e563be0e248` es sintética: 2 corredores, 12 POI, 3 escenarios.
- ETL histórico Metro: `data/processed/historico.duckdb`, 415,350 registros, 2021-01–2026-10. Cobertura metropolitana; no atribuir a BJ. Perfiles K-Means 2025 en `outputs/perfiles_metro_2025`.
- Catálogo espacial `data/processed/bj_catalog.duckdb`: 371 POI y 56 candidatas Metro/Metrobús; pesos iguales, accesos sin verificar. Mapa `outputs/mapa_catalogos_bj.html`.
- Red peatonal OSM: 23,334 nodos, 58,258 aristas; mayor componente 95.54%. Mapa incluye selección temporal por casillas y flujo de verificación física; solo el segundo alimenta finalizador/prepare/pipeline. Sin revisión humana aún; corrida real bloqueada hasta manifiesto elegible.
- RAG consulta piloto, histórico y catálogo mediante SQL parametrizado; resúmenes entran como evidencia con hashes en manifiesto. Tableros loopback en `src/simulation/dashboard.py` y `src/ingestion/ridership_dashboard.py`.
- El mapa de revisión compara la red local con OpenFreeMap y consulta fotos cercanas en Panoramax sin clave.
- Piloto exploratorio `627f94f8ab423fa1`: 427 candidatos, 16 planes; Dijkstra y NSGA-II seleccionado cubrieron 23 puntos. Cubo/mapa/corpus en `outputs/piloto_exploratorio_bj`.
- Piloto con alternativas por cobertura `65f11c64b769b99d`: 82 planes, 48/427 con NSGA-II/SPEA2/exacta frente a 23 con Dijkstra. Comparación en `outputs/piloto_exploratorio_cobertura`; flujo en `docs/FLUJO_TRABAJO_PILOTO.md`.
- Sensibilidad: 300 m cubre 32/427 nominal con NSGA-II; 400 m y demora vial localizada del 50% cubre 48/427. Tablero y RAG muestran presupuesto y demanda.
- Valoración en `docs/VALORACION_PILOTO_BJ.md`: 526 rutas auditadas, máximo 1.3477×; hospital fuera en los planes seleccionados.
- Variante hospital `d6814ba7299dfc0c` añade tercer corredor; cubre el hospital, 65 puntos nominales con NSGA-II y cero excesos del límite.
- Lote de reemplazo: conservar oeste–este y sustituir sur–norte cubre hospital y 53/427 con dos corredores. Comparación web y RAG en `outputs/comparacion_hospital_bj`.
- Antes de recomendaciones, confirmar parámetros institucionales pendientes documentados en arquitectura: demanda, alcance de 1.5×, umbral caminable, congestión, accesos y prioridades.
- Rúbrica y reporte borrador en `docs/`; guion y presentación editable de 12 láminas en `docs/PRESENTACION_GUION.md` y `outputs/presentacion_borrador/`. Faltan informe Word/PDF final, acta, capturas reales y video.
- Bitácora `CAMBIOS_NOCTURNOS.md`; checkpoints bajo `tmp/checkpoints/2026-11-30/`. Respetar Blind Data: no inspeccionar archivos crudos/espaciales; usar esquemas y resúmenes compactos.
