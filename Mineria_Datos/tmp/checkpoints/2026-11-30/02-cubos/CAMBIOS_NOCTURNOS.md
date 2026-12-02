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

- Se revisó el contexto y el cargador de catálogos. El normalizador de DENUE/GTFS ahora incorpora conteos de entrada, salida y exclusiones, fuente, tamaño, ventana geográfica y SHA-256. Estado inicial: implementado, pendiente de pruebas específicas.
- Se obtuvo el recurso oficial de afluencia diaria simple del Metro, publicado el 19 de noviembre de 2026. Archivo local: `data/raw/afluencia_metro_20261119.csv`, 21,328,446 bytes, SHA-256 `357c406ceadd79351bdbf97b29a8faa1b8f6fe6f6e818560a9b1430941d88904`. Descarga verificada por tamaño y huella; faltan las validaciones de contenido del ETL. La fuente cubre la red del Metro de CDMX. [Ficha oficial](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-del-metro-cdmx/resource/0e8ffe58-28bb-4dde-afcd-e5f5b4de4ccb)
- Se inició un intento de adquisición de red peatonal. Su resultado se registrará al finalizar.

## Recuperación

### Hito 02 · ETL, cubos y perfiles

- El ETL histórico cargó 415,350 filas aceptadas en `data/processed/historico.duckdb`. La instantánea descargada abarca del 1 de enero de 2021 al 31 de octubre de 2026. Se contabilizaron cero rechazos por las reglas implementadas y cero duplicados de clave día–línea–estación. El ETL mantiene historial por checksum. Las pruebas incluyeron recarga idempotente, fechas alternativas y registros conflictivos.
- Sobre 2025 se obtuvieron 195 pares línea–estación con doce meses y al menos 300 días observados. K-Means se aplicó a afluencia diaria media transformada con logaritmo, razón fin de semana/entre semana y coeficiente de variación. Se estandarizaron las variables; se compararon k=2 a 6, con ocho inicializaciones por k. El máximo de silhouette fue 0.796 con dos grupos de 3 y 192 observaciones. El grupo pequeño presenta alta variabilidad relativa. Una revisión de interrupciones del servicio sería necesaria para explicar su causa. El resultado es metropolitano.
- Se agregaron vistas de dimensiones, selección por semilla y tres cubos en `src/simulation/cubes.sql`. La demostración sintética y la serie histórica son universos distintos. Las diez consultas parametrizadas y el tablero local se encuentran en `queries.py` y `dashboard.py`. La prueba funcional de las diez consultas pasó.
- El nuevo intento de red peatonal volvió a agotar el tiempo de espera de Overpass. No se publicaron resultados nuevos de accesibilidad real.

### Comandos para reproducir

Desde Python 3.11 con las dependencias del proyecto:

```powershell
python -m src.ingestion.ridership data/raw/afluencia_metro_20261119.csv data/processed/historico.duckdb --source-url https://datos.cdmx.gob.mx/dataset/afluencia-diaria-del-metro-cdmx/resource/0e8ffe58-28bb-4dde-afcd-e5f5b4de4ccb
python -m src.ingestion.ridership_profiles data/processed/historico.duckdb outputs/perfiles_metro_2025 --snapshot 357c406ceadd79351bdbf97b29a8faa1b8f6fe6f6e818560a9b1430941d88904 --year 2025
python -m src.simulation.pipeline --synthetic --output outputs/piloto_nocturno
python -m src.simulation.dashboard outputs/piloto_nocturno/pilot.duckdb
```

### Ubicación de los respaldos

Los checkpoints se guardan en `tmp/checkpoints/2026-11-30/`. Cada hito contiene un archivo de estado y una copia del código correspondiente. Usar el último checkpoint verificado y consultar sus instrucciones antes de reanudar. Comparar archivos antes de restaurarlos para preservar cambios posteriores. Los datos originales versionados se conservan en su ubicación y se identifican por huella.
