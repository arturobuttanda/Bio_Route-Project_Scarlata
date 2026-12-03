# Valoración del piloto Benito Juárez

El plan nominal de NSGA-II a 400 m es el candidato para una demostración que prioriza cobertura. Atiende 48 de 427 puntos, 25 más que Dijkstra, a cambio de 2 min 16 s adicionales en promedio por corredor. Dijkstra es la referencia para una demostración que prioriza tiempo.

| Escenario | Dijkstra | NSGA-II | Tiempo adicional medio |
|---|---:|---:|---:|
| Nominal, 400 m | 23 | 48 | 136.37 s |
| Demora del 20%, 400 m | 23 | 48 | 130.29 s |
| Demora del 50%, 400 m | 23 | 48 | 129.05 s |
| Nominal, 300 m | 19 | 32 | 108.40 s |
| Demora del 20%, 300 m | 19 | 34 | 131.55 s |

## Factibilidad y composición

La auditoría consultó 526 registros de corredor en los tres cubos. Todos figuran como factibles y ninguno excede 1.5 veces su referencia nominal. La mayor razón observada fue 1.3477. En el plan nominal de NSGA-II a 400 m, el margen frente al tope fue de 245.67 s en el corredor oeste–este y 86.00 s en el sur–norte.

El plan nominal cubre 33 escuelas, 7 candidatos de Metro y 8 de Metrobús. Con la demora del 20% cubre 27 escuelas, 9 candidatos de Metro y 12 de Metrobús. Ambos suman 48. El único hospital del catálogo quedó fuera de la cobertura de todos los planes NSGA-II seleccionados en los escenarios auditados.

## Alcance de la valoración

Las cifras cuentan puntos del catálogo como unidades de peso uniforme. Los accesos y llegadas son provisionales, los corredores se eligieron automáticamente y la demora se aplicó a aristas concretas. En la corrida de 400 m, NSGA-II, SPEA2 y búsqueda exacta alcanzaron el mismo resultado de cobertura y tiempo dentro del conjunto de alternativas generado. La evidencia justifica priorizar la generación de alternativas y revisar la cobertura del hospital antes de elegir un corredor para una evaluación de campo.

Fuentes locales: los cubos de `piloto_exploratorio_cobertura`, `piloto_sensibilidad_300m` y `piloto_sensibilidad_demora50`. Factibilidad y márgenes salen de `fact_route`, y la composición por tipo de `fact_coverage`.

## Variante de acceso al hospital

Con `--hospital-stop` se agregó una parada hipotética al nodo vial más cercano al hospital, manteniendo los corredores originales. La corrida `0fd5e7d42dd03baf` generó 82 planes y ninguno cubrió el hospital. Se conservó la cobertura de 48 puntos del plan destacado.

La variante `--hospital-corridor` agrega un tercer corredor hacia el nodo vial candidato del hospital. Para la prueba, se elige como origen la terminal de transporte más alejada en línea recta. El tercer corredor tiene su propia referencia nominal. Esta variante cambia la cantidad de corredores, por lo que se debe comparar también el tiempo total de las rutas.

La corrida `d6814ba7299dfc0c` generó 155 planes. El hospital quedó cubierto en los planes destacados de Dijkstra y NSGA-II en ambos escenarios.

| Escenario | Puntos Dijkstra / NSGA-II | Tiempo total Dijkstra / NSGA-II |
|---|---:|---:|
| Nominal | 25 / 65 | 1661.13 / 2128.01 s |
| Demora simulada | 25 / 74 | 1669.15 / 2136.11 s |

Los cuatro planes destacados tienen tres corredores factibles. El mayor tiempo relativo a Dijkstra para los planes destacados de NSGA-II es 1.4593×. El cubo registra cero rutas factibles por encima de 1.5×. La parada y la llegada siguen siendo hipótesis de modelado.

## Comparación a dos corredores

La variante lateral `566091fe53dbc2ab` conserva oeste–este y sustituye sur–norte. Se admitieron llegadas al menos a 80 m en línea recta del punto del hospital, con conexión vial–peatonal de hasta 30 m y recorrido peatonal aproximado de hasta 400 m. NSGA-II cubrió 55 puntos e incluyó el hospital en ambos escenarios. Su tiempo nominal total fue 1378.47 s frente a 1376.35 s y 53 puntos de la variante de llegada directa. Se auditaron 224 registros con cero excesos. El filtro mide distancia al punto de catálogo y no identifica el frente del edificio ni modela por sí solo congestión en su calle.

| Variante de NSGA-II | Hospital | Puntos nominal / demora | Tiempo total nominal / demora |
|---|---|---:|---:|
| Dos originales | Fuera | 48 / 48 | 1481.51 / 1475.98 s |
| Se reemplaza oeste–este | Cubierto | 51 / 51 | 1411.79 / 1411.79 s |
| Se reemplaza sur–norte | Cubierto | 53 / 53 | 1376.35 / 1381.17 s |

Para una demostración con dos rutas, conviene conservar oeste–este y reemplazar sur–norte por el corredor del hospital. En nominal gana cinco puntos y reduce en 105.16 s la suma de tiempos respecto a los dos corredores originales. Cada variante tiene su propia referencia para calcular 1.5×. El total de tiempos permite comparar estos diseños, aunque falta información de frecuencia, flota y ocupación para equiparar su costo operativo.
