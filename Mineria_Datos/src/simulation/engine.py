"""Dijkstra nominal y por escenario sobre la misma red dirigida."""

from math import isfinite

import networkx as nx

from src.simulation.schemas import Corridor, CorridorResult, EdgeRef, Scenario


def _edge_time(data: dict) -> float:
    value = float(data["travel_time_s"])
    if not isfinite(value) or value <= 0:
        raise ValueError("Cada arista requiere travel_time_s positivo y finito.")
    return value


def _shortest_route(
    graph: nx.MultiDiGraph, origin: int, destination: int
) -> tuple[float, tuple[EdgeRef, ...]] | None:
    try:
        time_s, nodes = nx.single_source_dijkstra(
            graph,
            origin,
            destination,
            weight=lambda u, v, edges: min(_edge_time(data) for data in edges.values()),
        )
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None

    route = []
    for u, v in zip(nodes, nodes[1:], strict=False):
        key = min(graph[u][v], key=lambda k: (_edge_time(graph[u][v][k]), str(type(k)), str(k)))
        route.append((u, v, key))
    return time_s, tuple(route)


def scenario_graph(graph: nx.MultiDiGraph, scenario: Scenario) -> nx.MultiDiGraph:
    """Copia la red y aplica exclusivamente los cambios del escenario."""
    modified = graph.copy()
    seen: set[EdgeRef] = set()
    for restriction in scenario.restrictions:
        edge = restriction.edge
        if edge in seen or not graph.has_edge(*edge):
            raise ValueError(f"Arista duplicada o desconocida en el escenario: {edge}")
        seen.add(edge)
        if restriction.closed:
            modified.remove_edge(*edge)
        else:
            data = modified.edges[edge]
            data["travel_time_s"] = _edge_time(data) * restriction.time_multiplier
    return modified


def evaluate_scenario(
    graph: nx.MultiDiGraph, corridors: tuple[Corridor, ...], scenario: Scenario
) -> list[CorridorResult]:
    """Evalúa corredores legales con un tope fijo de 1.5 veces su Dijkstra nominal."""
    modified = scenario_graph(graph, scenario)
    results = []
    for corridor in corridors:
        ids = {"corridor_id": corridor.corridor_id, "scenario_id": scenario.scenario_id}
        nominal = _shortest_route(graph, corridor.origin_node, corridor.destination_node)
        if nominal is None:
            results.append(CorridorResult(**ids, status="no_reference"))
            continue
        reference_time, _ = nominal
        limit = 1.5 * reference_time
        candidate = _shortest_route(modified, corridor.origin_node, corridor.destination_node)
        if candidate is None:
            results.append(
                CorridorResult(
                    **ids, status="disconnected", reference_time_s=reference_time, max_time_s=limit
                )
            )
            continue
        time_s, edges = candidate
        results.append(
            CorridorResult(
                **ids,
                status="feasible" if time_s <= limit else "over_limit",
                reference_time_s=reference_time,
                max_time_s=limit,
                scenario_time_s=time_s,
                edges=edges,
            )
        )
    return results
