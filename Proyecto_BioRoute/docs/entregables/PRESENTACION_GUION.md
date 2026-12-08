# Guion de presentación · Práctica 6

Borrador de 12 diapositivas para trasladar a PowerPoint/PDF cuando el equipo complete portada y evidencia de ejecución. Cada lámina separa resultados observados de pendientes. Las marcas `[PENDIENTE]` deben resolverse antes de entregar.

## 1. Portada

**Planeación urbana y movilidad en Benito Juárez**  
Práctica 6 · Proyecto integrador  
Integrantes: `[PENDIENTE: nombres y grupo]` · Profesor: `[PENDIENTE]` · Fecha: `[PENDIENTE]`

**Apoyo visual:** ilustración conceptual de una red de movilidad, sin presentarla como mapa geográfico real.

**Notas:** presentar el objetivo académico y aclarar que el producto actual es un piloto analítico.

## 2. Problema de planeación

- El camino de menor tiempo no necesariamente cubre mejor los servicios y zonas de interés.
- Una red de rutas debe equilibrar tiempo, cobertura y traslape.
- Congestión, cierres y barreras peatonales pueden cambiar la factibilidad.

**Apoyo visual:** comparación conceptual entre una sola ruta corta y varias alternativas.

**Notas:** explicar que la cobertura de puntos de interés es una aproximación hasta contar con demanda observada.

## 3. Objetivo y pregunta

**Objetivo:** comparar rutas deterministas y bioinspiradas bajo restricciones de tiempo y cobertura.  
**Pregunta:** ¿qué combinaciones de rutas cubren más puntos priorizados sin exceder 1.5 veces el tiempo de referencia Dijkstra?

**Pendiente:** confirmar si el límite de 1.5× se evalúa por corredor o para el plan total.

## 4. Alcance y método CRISP-DM

- Comprensión: necesidades de cobertura y movilidad.
- Datos: catálogo geoespacial, afluencia histórica y configuración de escenarios.
- Preparación: ETL con validación, CRS y auditoría.
- Modelado: Dijkstra, NSGA-II, SPEA2 y clustering exploratorio.
- Evaluación/despliegue: cubos, consultas SQL, RAG y tableros locales.

**Apoyo visual:** ciclo CRISP-DM de `docs/ARQUITECTURA_CUBO_RAG.md`.

**Notas:** el ETL real de red peatonal ya se ejecutó; los accesos y la corrida del optimizador con red real siguen pendientes.

## 5. Fuentes de datos y cobertura

| Conjunto | Estado observado | Alcance |
|---|---:|---|
| Límite de alcaldías | INEGI 2020 | Delimitación de Benito Juárez |
| Escuelas públicas y privadas | 370 puntos dentro del polígono | Catálogos CDMX |
| Salud gubernamental | 1 punto en catálogo local | No representa todos los servicios de salud |
| Metro y Metrobús | 56 paradas candidatas | Polígono más buffer de 500 m |
| Afluencia Metro | 415,350 registros | Red metropolitana, 2021–octubre 2026 |

**Notas:** no combinar afluencia metropolitana con cobertura de BJ como si fueran el mismo universo.

**Fuentes:** [límite](https://datos.cdmx.gob.mx/dataset/alcaldias), [escuelas públicas](https://datos.cdmx.gob.mx/dataset/escuelas-publicas), [escuelas privadas](https://datos.cdmx.gob.mx/dataset/escuelas-privadas), [hospitales y centros de salud](https://datos.cdmx.gob.mx/dataset/hospitales-y-centros-de-salud), [Metro](https://datos.cdmx.gob.mx/dataset/lineas-y-estaciones-del-metro), [Metrobús](https://datos.cdmx.gob.mx/dataset/geolocalizacion-metrobus), [afluencia Metro](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-del-metro-cdmx/resource/0e8ffe58-28bb-4dde-afcd-e5f5b4de4ccb).

## 6. ETL y controles de calidad

```text
Fuentes originales → checksum y procedencia → validación → transformación espacial/temporal
                  → DuckDB + resumen auditable → consultas OLAP / RAG / tablero
```

- Distancias y buffers en EPSG:32614.
- Ingesta/exportación geográfica en EPSG:4326.
- ETL de Metro: fechas, duplicados/conflictos, nombres y claves día–línea–estación.
- ETL espacial: límite oficial, puntos dentro de BJ, paradas candidatas a 500 m.

**Apoyo visual:** `backend/sources/ridership.py` y `backend/sources/cdmx_catalog.py`.

## 7. Arquitectura de datos y esquema estrella

- DuckDB separado para afluencia, catálogo espacial y piloto de rutas.
- Hechos de ruta: plan, corredor/escenario, cobertura y métricas de método.
- Dimensiones: tiempo, espacio, método, escenario, punto de interés y parada.
- SQLite FTS5 conserva metodología y resúmenes seleccionados para recuperación.

**Apoyo visual:** constelación en `docs/ARQUITECTURA_CUBO_RAG.md`.

**Notas:** no mezclar hechos con granos distintos; afluencia Metro y rutas piloto conservan bases separadas.

## 8. Cubos y lattice

- Cubo de cobertura: cobertura por plan, método y escenario.
- Cubo de factibilidad: tiempo frente a límite 1.5×.
- Cubo de métodos: comparación por semilla y escenarios.
- Cubo histórico: mes, línea y estación, con 8 agregaciones posibles.

**Apoyo visual:** lattice de 3 dimensiones del cubo histórico.

**Notas:** mostrar una consulta real ejecutada y su `run_id` en la versión final. `[PENDIENTE: captura SQL/tablero]`.

## 9. Optimización de rutas

- Dijkstra establece el tiempo mínimo de referencia.
- NSGA-II y SPEA2 buscan alternativas con cobertura y menor traslape.
- La cobertura cuenta cada POI una vez si una parada queda a 400 m caminables.
- Escenarios y cierres modifican el costo vial.

**Resultado disponible:** corrida sintética `197e7e563be0e248`, dos corredores, 12 POI y tres escenarios.  
**Resultado:** red peatonal OSM local de 23,334 nodos y 58,258 aristas; componente mayor 95.54%; 337 de 427 candidatos quedaron a 50 m o menos de un nodo. **Pendiente:** verificación de accesos y demanda observada.

## 10. Perfiles históricos con K-Means

- 195 pares línea–estación con perfil completo de 2025.
- Variables: media diaria transformada con logaritmo, razón fin de semana/entre semana y coeficiente de variación.
- Se comparó k=2…6; el mayor silhouette fue aproximadamente 0.796 con k=2.
- Los grupos tuvieron 3 y 192 observaciones.

**Notas:** análisis metropolitano exploratorio. El grupo pequeño requiere investigación; no se infiere su causa.

**Apoyo visual:** `outputs/perfiles_metro_2025/profiles_summary.json`.

## 11. Interfaz, RAG y consultas

- Tablero de rutas: diez consultas analíticas parametrizadas.
- Tablero histórico: tendencia mensual, totales por línea, ranking y perfil anual.
- RAG recupera metodología y usa SQL con parámetros para responder cifras.
- Tablero de catálogo: 427 puntos y límite/buffer para revisión visual.

**Pendiente:** capturar ejecución de ambos tableros en la máquina del equipo. El servidor inicia en loopback; esta sesión no pudo consultar el endpoint HTTP local.

## 12. Hallazgos, límites y próximos pasos

**Hallazgos:** los ETL, el catálogo, los cubos y consultas del piloto pueden reproducirse localmente. El histórico de afluencia ofrece contexto metropolitano.  
**Límites:** la ruta optimizada aún no se valida con red peatonal real; los pesos locales son uniformes; las paradas son candidatas sin acceso revisado.  
**Siguiente trabajo:** incorporar red legal/peatonal, revisar accesos, acordar pesos y ventanas de demanda, ejecutar escenarios locales y capturar evidencia.

**Pendiente para entrega:** integrantes/roles, capturas verificables, conclusiones del equipo y liga al video Pecha Kucha de máximo 7 minutos.

## Lista de comprobación para convertirlo en presentación

- [ ] Completar nombres, grupo, profesor y fecha.
- [ ] Capturar ETL y su resumen JSON desde la máquina del equipo.
- [ ] Capturar una consulta SQL/cubo y ambos tableros.
- [ ] Sustituir el apoyo visual conceptual por mapas solo cuando el trazado corresponda a datos verificados.
- [ ] Revisar cada cifra contra el resumen compacto citado.
- [ ] Grabar y revisar el video Pecha Kucha de máximo 7 minutos.
