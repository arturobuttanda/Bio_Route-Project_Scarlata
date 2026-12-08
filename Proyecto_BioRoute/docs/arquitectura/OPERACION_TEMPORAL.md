# Operación por hora y líneas propuestas

## Consulta de líneas fijas

En **Líneas y viajes**, los cinco trayectos precargados sirven como líneas de prueba. Desde **Gestionar líneas del piloto** se puede guardar el último trayecto calculado con nombre y color, ajustar su intervalo por hora y exportar la red. El visor conserva los cambios en el almacenamiento local del navegador cuando está disponible. Cada línea representa un sentido.

La consulta combina ida a pie, espera estimada de medio intervalo, viaje, transbordos en el mismo nodo vial y caminata final. Los accesos se calculan en la red peatonal. Para algunas paradas propuestas de centros médicos se aproxima el tramo local en línea recta entre el punto y el nodo vial. La frecuencia de la hora seleccionada se usa para toda la consulta. Si el viaje queda fuera del alcance de las líneas, se informa como brecha.

El JSON exportado alimenta el cubo de oferta al ejecutar `python -m backend.analytics.service_query RED.json --cube SERVICIO.duckdb`. La vista `cube_service` muestra hora, intervalo, capacidad y unidades activas. El asistente resuelve lugares y pide el itinerario al motor con `python -m backend.routing.pipeline --output outputs --service-network RED.json --question "Desde ORIGEN hacia DESTINO a las 06:00"`.

## Caja de arena

El planificador actual permite editar trazado y calcular el mismo recorrido con escenarios. El panel de operación recorre 19 franjas de una hora desde 05:00 hasta 24:00. Usa carga en el tramo y sentido más exigentes, capacidad por unidad, ocupación objetivo y ciclo completo. Salidas por hora = techo de demanda entre capacidad útil. Unidades activas = techo del ciclo en minutos entre el intervalo de salida. El cálculo excluye unidades de reserva. El tiempo de regreso puede ingresarse y, si falta, se usa la ida como supuesto.

## Datos y calibración

- [Encuesta Origen–Destino 2017, INEGI](https://www.inegi.org.mx/programas/eod/2017/default.html?ps=microdatos). Los viajes por horario, modo y distrito permiten construir perfiles de referencia históricos. Hace falta asignar viajes a las líneas propuestas y estimar la carga que queda a bordo por tramo y sentido.
- [Afluencia diaria del Metro](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-del-metro-cdmx). Sirve para comparar estaciones y días. El catálogo remite a un desglose por hora durante COVID-19. Antes de usarlo hay que confirmar periodo, granularidad y si reporta entradas o salidas.
- [GTFS estático de CDMX](https://www.datos.cdmx.gob.mx/es/dataset/gtfs). Las paradas, líneas y horarios representan la oferta del archivo publicado. Comprobar vigencia antes de incorporarlos a un itinerario.
- [Flota de Metrobús](https://metrobus.cdmx.gob.mx/dependencia/acerca-de/flota). Capacidades de referencia de 100, 160 y 240 personas para los tipos elegidos. El microbús de 35 personas es un supuesto editable y cada corredor requiere revisar compatibilidad vial y de parada.
