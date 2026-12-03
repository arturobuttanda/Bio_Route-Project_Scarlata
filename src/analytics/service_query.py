"""Consulta itinerarios y materializa el cubo horario de una red de líneas exportada."""

import argparse
import re
import unicodedata
from pathlib import Path
from typing import Annotated, Any

import duckdb
import networkx as nx
from pydantic import BaseModel, Field


class ServiceStop(BaseModel):
    node: int
    travel: float = Field(ge=0, allow_inf_nan=False)
    access: dict[str, tuple[float | None, float | None]]


class ServiceLine(BaseModel):
    name: str = Field(min_length=1)
    capacity: int = Field(gt=0)
    cycle: float = Field(gt=0, allow_inf_nan=False)
    headways: list[Annotated[float, Field(ge=1, le=120)] | None] = Field(min_length=19, max_length=19)
    stops: list[ServiceStop]
    demand_by_hour: dict[
        str,
        list[Annotated[float, Field(ge=0, allow_inf_nan=False)] | None],
    ] | None = None


class ServiceNetwork(BaseModel):
    version: str
    places: dict[str, str]
    lines: list[ServiceLine]


def itinerary(network: ServiceNetwork, origin: str, destination: str, hour: int) -> str:
    if not 5 <= hour < 24:
        return "La hora de salida debe estar entre 05:00 y 23:59."
    if origin == destination:
        return "Elige un origen y un destino distintos."
    graph = nx.DiGraph()
    shared: dict[int, list[tuple[int, int]]] = {}
    source, sink = "origen", "destino"
    graph.add_nodes_from((source, sink))
    for line_id, line in enumerate(network.lines):
        interval = line.headways[hour - 5]
        if interval is None:
            continue
        for i, stop in enumerate(line.stops):
            board, ridden = (line_id, i, False), (line_id, i, True)
            shared.setdefault(stop.node, []).append((line_id, i))
            inbound = stop.access.get(origin, (None, None))[0]
            outbound = stop.access.get(destination, (None, None))[1]
            if inbound is not None and inbound >= 0 and i+1 < len(line.stops):
                graph.add_edge(source, board, seconds=inbound+30*interval, action="subir")
            if outbound is not None and outbound >= 0:
                graph.add_edge(ridden, sink, seconds=outbound, action="bajar")
            if i+1 < len(line.stops):
                duration = line.stops[i+1].travel-stop.travel
                if duration < 0:
                    raise ValueError("Los tiempos de las paradas no están ordenados.")
                for node in (board, ridden):
                    graph.add_edge(node, (line_id, i+1, True), seconds=duration, action="viajar")
    for group in shared.values():
        for line_id, i in group:
            for target_id, j in group:
                if line_id == target_id or j+1 >= len(network.lines[target_id].stops):
                    continue
                interval = network.lines[target_id].headways[hour-5]
                graph.add_edge((line_id,i,True), (target_id,j,False),
                               seconds=30*interval, action="transbordar")
    try:
        seconds, path = nx.single_source_dijkstra(graph, source, sink, weight="seconds")
    except nx.NetworkXNoPath:
        return "No hay conexión en las líneas del piloto para esos lugares y esa hora."
    boardings = [
        network.lines[v[0]].name for u, v in zip(path, path[1:])
        if graph[u][v]["action"] in {"subir", "transbordar"}
    ]
    return (
        f"{network.places[origin]} → {network.places[destination]} · {hour:02}:00 · "
        f"{seconds / 60:.1f} min estimados · {' → '.join(boardings)} · "
        f"{len(boardings) - 1} transbordos. Oferta de prueba y accesos aproximados."
    )


def normalize(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))


def answer_question(network: ServiceNetwork, question: str) -> str:
    text = normalize(question)
    segment = re.search(r"\b(?:de|desde|en)\s+(.+?)\s+(?:y quiero llegar a|para llegar a|hasta|hacia|a)\s+(.+)", text)
    clock = re.search(r"\b(\d{1,2}):[0-5]\d\b", text)
    if not segment or not clock:
        return 'Escribe «Desde NOMBRE hacia NOMBRE a las 06:00».'
    names = {key: normalize(name) for key, name in network.places.items()}
    ids = []
    for fragment in segment.groups():
        fragment = re.split(r"\ba las\b", fragment)[0].strip(" .¿?¡!,:")
        matches = [key for key, name in names.items() if name == fragment]
        if not matches:
            matches = [key for key, name in names.items() if fragment and fragment in name]
        if len(matches) != 1:
            return f"No pude identificar un lugar único para «{fragment}» en esta red."
        ids.append(matches[0])
    return itinerary(network, *ids, int(clock[1]))


def write_service_cube(network: ServiceNetwork, destination: Path) -> None:
    if destination.exists():
        raise FileExistsError(destination)
    with duckdb.connect(str(destination)) as db:
        db.execute("""CREATE TABLE service_hour AS SELECT * FROM (VALUES
            (NULL::VARCHAR, NULL::VARCHAR, NULL::INTEGER, NULL::DOUBLE, NULL::INTEGER, NULL::DOUBLE,
             NULL::DOUBLE, NULL::DOUBLE)
        ) t(red,linea,hora,intervalo_min,capacidad_unidad,ciclo_min,demanda_ida,demanda_vuelta) WHERE false""")
        rows = []
        for line in network.lines:
            ida = (line.demand_by_hour or {}).get("ida", [None] * 19)
            vuelta = (line.demand_by_hour or {}).get("vuelta", [None] * 19)
            for i, interval in enumerate(line.headways):
                d_ida = ida[i] if i < len(ida) else None
                d_vuelta = vuelta[i] if i < len(vuelta) else None
                rows.append((network.version, line.name, i + 5, interval, line.capacity, line.cycle, d_ida, d_vuelta))
        if rows:
            db.executemany("INSERT INTO service_hour VALUES (?,?,?,?,?,?,?,?)", rows)
        db.execute("""CREATE VIEW cube_service AS SELECT *,
            coalesce(ceil(ciclo_min / intervalo_min), 0)::INTEGER AS unidades_activas,
            coalesce(floor(capacidad_unidad * 60 / intervalo_min), 0)::INTEGER AS capacidad_horaria,
            CASE
                WHEN demanda_ida IS NULL AND demanda_vuelta IS NULL THEN NULL
                ELSE greatest(coalesce(demanda_ida, 0.0), coalesce(demanda_vuelta, 0.0))
            END AS demanda_pico,
            CASE
                WHEN (demanda_ida IS NULL AND demanda_vuelta IS NULL) OR intervalo_min IS NULL THEN NULL
                ELSE round(
                    100.0 * greatest(coalesce(demanda_ida, 0.0), coalesce(demanda_vuelta, 0.0))
                    / nullif(floor(capacidad_unidad * 60 / intervalo_min), 0),
                    1
                )
            END AS ocupacion_pct
            FROM service_hour""")


def service_choices(database: Path) -> dict[str, Any]:
    with duckdb.connect(str(database), read_only=True) as db:
        lines = [row[0] for row in db.execute("SELECT DISTINCT linea FROM cube_service ORDER BY linea").fetchall()]
        hours = [row[0] for row in db.execute("SELECT DISTINCT hora FROM cube_service ORDER BY hora").fetchall()]
    return {"lines": lines, "hours": hours}


def query_service_cube(
    database: Path,
    *,
    line: str | None = None,
    hour: int | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if line:
        clauses.append("linea = ?")
        params.append(line)
    if hour is not None:
        if not 5 <= hour <= 23:
            raise ValueError("La hora debe estar entre 5 y 23.")
        clauses.append("hora = ?")
        params.append(hour)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with duckdb.connect(str(database), read_only=True) as db:
        cursor = db.execute(
            f"""
            SELECT linea, hora, intervalo_min, unidades_activas, capacidad_unidad,
                   capacidad_horaria, ciclo_min, demanda_ida, demanda_vuelta,
                   demanda_pico, ocupacion_pct
            FROM cube_service
            {where}
            ORDER BY linea, hora
            """,
            params,
        )
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("network", type=Path)
    parser.add_argument("--question")
    parser.add_argument("--cube", type=Path)
    args = parser.parse_args()
    network = ServiceNetwork.model_validate_json(args.network.read_bytes())
    if args.cube:
        write_service_cube(network, args.cube)
    if args.question:
        print(answer_question(network, args.question))


if __name__ == "__main__":
    main()
