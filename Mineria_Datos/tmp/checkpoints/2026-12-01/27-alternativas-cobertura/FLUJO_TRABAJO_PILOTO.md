# Flujo de trabajo del piloto Benito Juárez

1. Conservar la selección provisional y la corrida de referencia. Registrar los insumos y su huella en cada corrida.
2. Generar rutas candidatas que se acerquen a paradas con cobertura y medirlas contra el tope inclusivo de 1.5 veces Dijkstra nominal.
3. Comparar Dijkstra, NSGA-II, SPEA2 y búsqueda exacta sobre las mismas alternativas. Reportar puntos únicos cubiertos, tiempo, traslape y corredores factibles.
4. Repetir la comparación bajo demoras simuladas. Documentar cómo cambia la cobertura al alterar los supuestos de tiempo y acceso.
5. Usar el cubo de la corrida para generar un resumen comparativo y preparar evidencia para las consultas y el tablero.
6. Registrar resultados, supuestos y próximos cambios en la bitácora y respaldar código y resúmenes compactos en un checkpoint.

La corrida exploratoria usa accesos provisionales, pesos uniformes y corredores automáticos. La evaluación en campo y los aforos locales son insumos para una validación posterior.

## Resultados del 1 de diciembre

La corrida `65f11c64b769b99d` conserva los 427 puntos y los dos corredores de la referencia anterior. El generador considera el camino más rápido que pasa por cada arista de llegada con cobertura, descarta ciclos y aplica el límite de tiempo por corredor. Después ordena alternativas por puntos únicos cubiertos y tiempo. La búsqueda exacta evalúa las alternativas generadas.

| Escenario | Dijkstra | Mejor resultado de NSGA-II, SPEA2 y búsqueda exacta | Tiempo medio Dijkstra / mejor plan |
|---|---:|---:|---:|
| Nominal | 23/427 (5.39%) | 48/427 (11.24%) | 604.39 / 740.75 s |
| Demora simulada | 23/427 (5.39%) | 48/427 (11.24%) | 607.70 / 737.99 s |

Se generaron 82 planes. Los tres métodos alcanzaron la misma cobertura máxima dentro del conjunto evaluado. La consulta de comparación encontró cero rutas factibles registradas por encima del tope. Los artefactos quedan en `outputs/piloto_exploratorio_cobertura`.
