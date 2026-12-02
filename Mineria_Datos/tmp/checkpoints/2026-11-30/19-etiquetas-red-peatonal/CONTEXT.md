# Contexto del piloto de movilidad

- Fase: ETL, cubo analítico y RAG del piloto Benito Juárez. Plan: `Plan_2_semanas_Benito_Juarez.html`; arquitectura/decisiones: `docs/ARQUITECTURA_CUBO_RAG.md`.
- En `src/simulation/`: Dijkstra de referencia, límite inclusivo 1.5×, cobertura única a 400 m caminables, NSGA-II, SPEA2, búsqueda exacta acotada y costos/escenarios configurables.
- Pipeline genera DuckDB, Parquet, manifiesto, resumen, corpus FTS5 y mapa esquemático. Corrida vigente `197e7e563be0e248` es sintética: 2 corredores, 12 POI, 3 escenarios.
- ETL histórico Metro: `data/processed/historico.duckdb`, 415,350 registros, 2021-01–2026-10. Cobertura metropolitana; no atribuir a BJ. Perfiles K-Means 2025 en `outputs/perfiles_metro_2025`.
- Catálogo espacial `data/processed/bj_catalog.duckdb`: 371 POI y 56 candidatas Metro/Metrobús; pesos iguales, accesos sin verificar. Mapa `outputs/mapa_catalogos_bj.html`.
- Red peatonal real aún pendiente (Overpass falló). `scripts/build_pedestrian_network.py` encadena recorte/filtro Pyrosm, reanuda y protege salidas. Pyrosm 0.29.1 y PyArrow 19.0.1 instalados en Python 3.11 local (sin venv). `src/graph/pedestrian.py` retiene etiquetas OSM de vía/superficie/acceso/iluminación/escaleras y resume su cobertura. `access_candidates.py` genera anclajes sin validar accesos. PBF sigue `.opdownload`; sin corrida real.
- RAG consulta piloto, histórico y catálogo mediante SQL parametrizado; resúmenes entran como evidencia con hashes en manifiesto. Tableros loopback en `src/simulation/dashboard.py` y `src/ingestion/ridership_dashboard.py`.
- Antes de recomendaciones, confirmar parámetros institucionales pendientes documentados en arquitectura: demanda, alcance de 1.5×, umbral caminable, congestión, accesos y prioridades.
- Rúbrica y reporte borrador en `docs/`; guion y presentación editable de 12 láminas en `docs/PRESENTACION_GUION.md` y `outputs/presentacion_borrador/`. Faltan informe Word/PDF final, acta, capturas reales y video.
- Bitácora `CAMBIOS_NOCTURNOS.md`; checkpoints bajo `tmp/checkpoints/2026-11-30/`. Respetar Blind Data: no inspeccionar archivos crudos/espaciales; usar esquemas y resúmenes compactos.
