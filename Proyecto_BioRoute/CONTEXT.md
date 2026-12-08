# Contexto del piloto de movilidad

- Benito Juárez, CDMX. Código Python 3.11 en `backend/` y vistas HTML/JS en `frontend/`. Datos y salidas reproducibles en `data/` y `outputs/`.
- Backend: `sources/` para ETL, `models/` para esquemas y SQL, `routing/` para Dijkstra y NSGA-II/SPEA2, `analytics/` para cubos y RAG, `api/` para dashboard y Ollama, `tools/` para generación.
- Corrida oficial limpia (`outputs/corrida_final_bj/`, `run_id=8060b0ba42bb1775`): variante hospital lateral, 112 planes, NSGA-II 55/427 (12.88%, 689.23 s) vs Dijkstra 17/427 (3.98%, 549.25 s), 0 excesos >1.5×, 13 consultas OLAP, 106 celdas.
- Planificador `outputs/planificador_rutas_bj.html` (`make planner`): Leaflet offline, importar/exportar red JSON, demanda horaria persistida ida/vuelta. Tablero (`make dashboard`): 13 consultas OLAP + oferta/demanda por hora.
- El recálculo del planificador cubre cada punto requerido con el buffer métrico de la trayectoria y conserva el tope 1.5×. La cobertura geométrica interactiva es independiente de los accesos peatonales y los resultados archivados del piloto.
- El planificador simula tráfico por zona y clase vial en bloques de cinco minutos. Revalida trayectos o subtrayectos guardados y mantiene la búsqueda exacta con el candidato como cota.
- El viaje simulado conserva los tramos recorridos y recalcula las paradas pendientes desde el siguiente cruce alcanzable.
- Operación simula focos de demanda, colas y despachos de cinco minutos con una flota limitada y reutilización por ciclo de ida/vuelta.
- Asistente del tablero: Ollama local (`qwen2.5:3b`) selecciona consultas del catálogo y explica resultados. DuckDB conserva la ejecución parametrizada. La vista muestra filtros, tabla y gráficas según la consulta.
- Rutas en el asistente: itinerarios Dijkstra sobre la red de líneas exportada, con salida dada o última salida para una llegada límite, y recomendación entre planes factibles.
- Calidad verificada: pruebas 100% en verde (`pytest`), `ruff check` 0 errores, 12/12 RAG PASS (`evaluacion_rag_12.json`). Blind Data: usar solo esquemas y resúmenes JSON.
- Interfaz local: /sandbox reúne rutas, simulación y chat Ollama; /comparacion y /metro muestran resultados guardados y series históricas.
