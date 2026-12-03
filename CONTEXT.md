# Contexto del piloto de movilidad

- Benito Juárez, CDMX. Entorno portable Linux (Fedora) y Windows con Python 3.11 (`uv` + `Makefile` multiplataforma + `.gitattributes` LF). ETL peatonal OSM local: 23,334 nodos, 58,258 aristas. Catálogo base: 427 puntos (371 POI y 56 paradas). Accesos provisionales, pesos uniformes y demoras simuladas.
- Corrida oficial limpia (`outputs/corrida_final_bj/`, `run_id=8060b0ba42bb1775`): variante hospital lateral, 112 planes, NSGA-II 55/427 (12.88%, 689.23 s) vs Dijkstra 17/427 (3.98%, 549.25 s), 0 excesos >1.5×, 13 consultas OLAP, 106 celdas (`outputs/corrida_final_bj/evidencia/`).
- Planificador regenerado `outputs/planificador_rutas_bj.html` (Leaflet offline integrado, importar/exportar red JSON, 5 ejemplos, 483 puntos con parada candidata, +81 centros médicos OSM, demanda horaria persistida ida/vuelta en `localStorage` y JSON). Cubo horario `outputs/corrida_final_bj/servicio.duckdb` integrado en `dashboard.py --service-db`.
- Evaluación RAG: 12/12 PASS contra SQL (`outputs/corrida_final_bj/evaluacion_rag_12.json`). Suite: 46/46 pruebas en verde, `ruff check` 0 errores.
- Pendiente: validación visual en navegador (Chrome DevTools no conectado en Fedora) y Fase 5 (cierre Reporte Word/PDF, Acta, PPTX y video). Blind Data: usar solo esquemas y resúmenes JSON.
