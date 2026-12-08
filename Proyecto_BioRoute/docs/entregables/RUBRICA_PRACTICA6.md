# Matriz de cumplimiento · Práctica 6

**Criterios tomados de:** [Práctica 6. Proyecto Integrador Final](<C:/Users/links/Downloads/Practica_6 Proyecto Integrador Final.docx>). La rúbrica pide cinco entregables y evidencia clara de ejecución; tener código no sustituye el reporte, sus capturas ni la presentación/video.

## Resumen de estado

El repositorio ya tiene un piloto ejecutable de optimización, una ingesta histórica del Metro, agregaciones multidimensionales, dos tableros y consultas con RAG. La evidencia de rutas corresponde a una fixture sintética. La afluencia histórica sí procede de una fuente oficial, pero cubre toda la red del Metro CDMX y no permite atribuir demanda a Benito Juárez. Hay un borrador de reporte Markdown en `docs/REPORTE_FINAL_BORRADOR.md`; **todavía faltan su versión final Word/PDF, el acta, la presentación y el video.**

Estados: **Parcial** = existe código o documentación de apoyo, pero falta el elemento formal o su evidencia; **Pendiente** = no localizado en el repositorio durante esta revisión.

## Entregable 1 · Reporte final

| Punto | Estado | Evidencia actual | Falta para cerrar |
|---|---|---|---|
| Portada: título, integrantes, grupo, profesor y fecha | Pendiente | No hay reporte final Word/PDF en el repositorio | Crear portada con datos confirmados del equipo y curso |
| 1. Resumen ejecutivo, máximo 100 palabras | Parcial | Hay síntesis de 91 palabras en `docs/REPORTE_FINAL_BORRADOR.md` | Revisar con el equipo y llevar al reporte final Word/PDF |
| 2. Objetivo general y objetivos específicos | Parcial | El README define el objetivo general de movilidad; [arquitectura](ARQUITECTURA_CUBO_RAG.md) acota productos analíticos | Consolidar objetivos medibles y verificar su correspondencia con los resultados |
| 3. Planteamiento del problema y preguntas | Parcial | Se describen cobertura, tiempo máximo y obstáculos de movilidad | Formular problema tecnológico y preguntas de investigación en el reporte, con alcance de BJ explícito |
| 4. Propuesta, alcance, limitaciones y supuestos | Parcial | [Arquitectura](ARQUITECTURA_CUBO_RAG.md) documenta el límite 1.5×, cobertura caminable, dominios separados y limitaciones | Trasladar y ampliar estrategia, supuestos de demanda y límites de la evidencia al reporte formal |
| 5. Organización del equipo | Pendiente | No se localizaron responsables asignados | Confirmar integrantes y asignar líder, ETL, base de datos, OLAP, ML y dashboard |
| 6. Fuentes de datos: origen, formato, tamaño, registros y actualización | Parcial | Además de Metro y catálogos, PBF OSM procesado (649,949,796 bytes; SHA-256 trazado) → recorte local de 15,831,752 bytes; red de 23,334 nodos/58,258 aristas; ficha añadida al reporte | Completar ficha OSM/licencia y documentar datos viales con procedencia confirmada, DENUE y demanda/aforos; capturar evidencia |
| 7. Exploración inicial, distribuciones, variables y patrones | Parcial | `outputs/perfiles_metro_2025/profiles_summary.json` resume elegibilidad y silhouette; las consultas históricas permiten tendencias por mes/línea/estación | Generar gráficas y una sección de análisis exploratorio; no presentar el perfil Metro como resultado local de BJ |
| 8. Problemas: nulos, duplicados, inconsistencias, espacio y tiempo | Parcial | ETL Metro reporta cero inválidos/duplicados/conflictos y registra reparación de texto; ETL espacial registra CRS, entidades no puntuales, exclusiones y buffer | Validar calidad de nombres/geometrías y cobertura de cada inventario; confirmar que accesos de transporte sean entradas reales y conecten a la red caminable |
| 9. CRISP-DM y diagrama simplificado | Parcial | [Arquitectura](ARQUITECTURA_CUBO_RAG.md) ahora mapea fases y muestra el ciclo; parte corre con fixtures | Explicar cada fase con evidencia del equipo y documentar despliegue como propuesta, no como producción |
| 10. Arquitectura general con fuentes, ETL, BD, modelo, lattice, ML y dashboard | Parcial | [Arquitectura](ARQUITECTURA_CUBO_RAG.md) muestra flujos y distingue catálogo espacial, histórico y piloto | Conectar la red real con el catálogo, reproducir el flujo integral y capturar evidencia de su ejecución |
| 11. Infraestructura: hardware, SO y software | Parcial | Proyecto usa Python 3.11, DuckDB, SQLite FTS5, SciPy, NetworkX, GeoPandas y otras librerías indicadas en `pyproject.toml` | Registrar CPU, RAM, almacenamiento y SO medidos; explicar selección de stack. La rúbrica enumera Spark/PostgreSQL/MLlib como tecnologías a describir, pero el código actual no las usa |
| 12. Flujo ETL, etapas, diagrama y transformaciones | Parcial | ETL ejecutado; QA, costos experimentales, mapa de revisión, validador de decisiones y reanclaje por coordenada verificada implementados | Completar la revisión humana, incorporar diagrama/capturas y explicar los límites de los costos experimentales |
| 13. Modelo multidimensional, dimensiones, hechos, jerarquías y medidas | Parcial | [Arquitectura](ARQUITECTURA_CUBO_RAG.md) explica dimensiones, hechos y granos; incluye diagrama estrella Mermaid | Completar jerarquías explícitas (fecha→mes→año, zona→alcaldía cuando aplique), llaves y medidas por cubo en el reporte |
| 14. Lattice: dimensiones, cantidad y diagrama | Parcial | `ridership_lattice` usa CUBE de mes, línea y estación; por 3 dimensiones hay 8 combinaciones; [arquitectura](ARQUITECTURA_CUBO_RAG.md) trae el diagrama de roll-up | Añadir al reporte las consultas ejecutadas, los cuboides relevantes y sus resultados validados |
| 15. Tres cubos, utilidad y hallazgos | Parcial | `cube_coverage`, `cube_feasibility`, `cube_methods` tienen propósito/cortes documentados en [arquitectura](ARQUITECTURA_CUBO_RAG.md); histórico está separado | En el reporte, añadir visuales y hallazgos con datos de alcance correcto; el piloto sintético no demuestra demanda local |
| 16. Arquitectura de ML, variables y transformaciones | Parcial | `backend/sources/ridership_profiles.py` aplica K-Means de SciPy a media diaria log-transformada, razón fin de semana/semana y variación estandarizada | Justificar selección del dataset/algoritmo, documentar evaluación y decisión de no usar OHE/StringIndexer/Spark para variables numéricas actuales |
| 17.1 Selección y justificación del dataset para clustering | Parcial | Se usó `station_year` para perfiles completos del Metro en 2025 | Justificar disponibilidad/calidad y utilidad; explicar que los 195 pares línea–estación no son un dataset exclusivo de BJ |
| 17.2 Aplicación de clustering (K-Means/DBSCAN) | Parcial | Se comparó k=2…6; mejor silhouette 0.796 en k=2, con grupos de 3 y 192 observaciones | Interpretar grupos, validar sensibilidad/estabilidad y respaldar su utilidad; investigar el grupo pequeño sin atribuirle una causa no comprobada |
| 18. Hallazgos exploratorios espaciales, temporales y temáticos | Parcial | Hay distribución espacial de escuelas/salud/paradas dentro o cerca de BJ y perfiles históricos Metro | Crear mapa/heatmap local con denominadores y filtros; no inferir demanda desde puntos uniformemente ponderados |
| 19. Tendencias: gráficas, heatmaps y mapas | Parcial | `ridership_dashboard.py` presenta tendencia mensual; `outputs/mapa_catalogos_bj.html` muestra 427 puntos locales; el mapa de rutas aún es sintético | Capturar los tableros/mapas ejecutados, agregar heatmaps apropiados y mapa de rutas sobre red peatonal real |
| 20. Interpretación de hallazgos y limitaciones | Parcial | La documentación advierte que la afluencia es metropolitana, el piloto es sintético y el grupo de alta variación no tiene causa comprobada | Redactar causas posibles como hipótesis y separar evidencia observada de inferencia |
| 21. Interpretación de clustering y utilidad | Parcial | Resumen con tamaño/media de grupos y variables; no hay interpretación causal | Explicar utilidad para clasificar perfiles, límites por desequilibrio y qué datos adicionales validarían el resultado |
| 22. Conclusiones generales | Parcial | Hay conclusiones preliminares en `docs/REPORTE_FINAL_BORRADOR.md` | Revisar tras obtener evidencia espacial/operativa de BJ y cerrar el reporte |
| 23. Aplicación, usuarios y escalabilidad | Parcial | El README presenta planeación urbana y evaluación de cobertura como propósito | Identificar usuarios/decisiones concretas y pasos de escalamiento con red y demanda local validadas |
| 24. Google Cloud, actividad de valor extra | Parcial (opcional) | El borrador propone servicios posibles y explicita que no están desplegados | Añadir diagrama, seguridad, costos estimados y flujo de despliegue; priorizar primero los entregables obligatorios |

## Entregables obligatorios adicionales

| Entregable | Estado | Pendiente |
|---|---|---|
| 2. Acta constitutiva final | Pendiente | Completar versión final con integrantes, roles, alcance, objetivos y acuerdos del equipo |
| 3. Datos históricos y código fuente | Parcial | Código, Metro histórico, catálogos, boundary y red peatonal procesada con procedencia están presentes; faltan accesos verificados, aforos localizados y evidencia capturada para la rúbrica |
| 4. Presentación PPT/PDF de 10–15 diapositivas | Pendiente | Preparar con hallazgos, diagramas, capturas y límites de interpretación |
| 5. Video MP4 Pecha Kucha, máximo 7 minutos | Pendiente | Guion, capturas de ejecución y grabación/exportación final |

## Evidencia de ejecución que falta recopilar

La evidencia actual del piloto local incluye el [mapa por celdas](../outputs/evidencia_cobertura_bj/mapa_brechas.html) y el [resumen de consultas](../outputs/evidencia_cobertura_bj/consultas_summary.json). Se ejecutaron 13 consultas del piloto y se documentaron los ocho niveles del lattice histórico. El mapa del plan nominal cubre 55 de 427 puntos, y sus 106 celdas muestran la cantidad sin cobertura sobre el total elegible de cada celda. Falta incorporar las capturas e interpretación al informe de entrega.

La rúbrica requiere evidencia verificable en reporte y video. Capturar en una máquina de usuario (con navegador local): ejecución del ETL y resumen JSON; consulta SQL y resultado; cubos/lattice; clustering; ambos tableros; rutas factibles y comparación con Dijkstra; manifiesto con checksums. Conservar fecha, comando, configuración y `run_id`. La visualización sintética debe rotularse como tal. No hay que inventar capturas de la interfaz: durante esta sesión el sandbox permitió iniciar los servidores, pero bloqueó la solicitud HTTP local.

## Orden recomendado para cerrar la rúbrica

1. Abrir `outputs/access_review_bj.html`, revisar los candidatos (90 superan tolerancia; todos requieren verificación), exportar y resguardar decisiones; después integrar anclajes aceptados y completar una corrida del optimizador sobre la red local.
2. Confirmar límites, pesos de demanda, CRS, periodos y licencias con el equipo; capturar resultados reproducibles.
3. Escribir reporte final apoyado en datos locales; cubrir CRISP-DM, infraestructura, ETL, modelo, lattice, cubos, clustering, hallazgos y conclusiones.
4. Cerrar acta y responsables; después elaborar presentación y video a partir de la evidencia ya capturada.
5. Realizar Cloud como extra solamente si los cuatro pasos obligatorios están cubiertos.
