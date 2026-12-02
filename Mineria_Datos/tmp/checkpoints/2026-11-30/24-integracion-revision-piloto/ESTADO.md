# Checkpoint 24 · secuencia de revisión e integración

La herramienta de mapa captura coordenadas reales, revisor y evidencia. El finalizador valida checksums/IDs y reancla contra GraphML. `simulation.prepare` requiere accesos elegibles y genera config con hash de revisión. El pipeline real vuelve a comprobar hash, roles, elegibilidad, nodo y offset.

No incluye datos espaciales ni decisiones de campo. Falta que el equipo revise/exporte decisiones antes de producir `accesses_reviewed.json` y correr rutas reales.
