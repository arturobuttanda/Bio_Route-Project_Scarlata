# Contexto del piloto de movilidad

- Benito Juárez, CDMX. ETL peatonal OSM local: 23,334 nodos, 58,258 aristas. Catálogo base: 427 puntos (371 POI y 56 paradas). Accesos aproximados, pesos uniformes y demoras simuladas.
- Planificador `outputs/planificador_rutas_bj.html`, generado con `python -m src.simulation.route_requests`. Cinco ejemplos, terminales por mapa/coordenadas/puntos, hasta ocho requisitos, Dijkstra con tope 1.5×, guardado JSON, escenarios, buffer de 400 m y operación 05:00–24:00 con flota estimada. Capas de estaciones y trazados CDMX. Se añadieron 81 centros médicos OSM al visor. Menú del punto: origen verde, destino rojo y parada azul claro.
- Piloto lateral hospital `566091fe53dbc2ab`: NSGA-II cubrió 55/427 en dos corredores. Resultados en `outputs/piloto_hospital_lateral_bj`; comparativa en `outputs/comparacion_hospital_bj`. Evidencia en `outputs/evidencia_cobertura_bj`: 13 consultas, 8 niveles lattice, 106 celdas.
- Pestaña Líneas y viajes con red de 5 líneas, 50 lugares, transbordos en paradas compartidas y horarios editables. Ejemplo y cubo horario en `outputs/red_lineas_bj`; consultas naturales con `pipeline --service-network`. Falta calibración horaria local.
- Rúbrica, valoración y borrador en `docs/`. Pendientes entregables formales y comprobación visual del visor. Bitácora `CAMBIOS_NOCTURNOS.md`, checkpoints en `tmp/checkpoints/`. Blind Data: usar esquemas y resúmenes, sin inspección directa de archivos espaciales.
- Visor autónomo con Leaflet integrado, reapertura de redes JSON, respaldo de cálculo y trazado de Metrobús al 28% de opacidad.
