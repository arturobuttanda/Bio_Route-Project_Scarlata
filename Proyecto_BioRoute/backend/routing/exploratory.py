"""Ejecuta un piloto exploratorio con candidatos de acceso sin verificar."""

import argparse
from math import isfinite
from pathlib import Path
from typing import Literal

import networkx as nx
from pydantic import BaseModel
from pyproj import Transformer
from scipy.spatial import cKDTree

from backend.models.schemas import Corridor, EdgeRestriction, Scenario
from backend.routing.engine import evaluate_scenario
from backend.routing.pilot import POI, PilotConfig, Stop
from backend.routing.pipeline import _digest, execute
from backend.sources.access_candidates import AccessCandidateReport


class Selection(BaseModel):
    class Entry(BaseModel):
        record_id: str
        role: Literal["poi", "stop"]

    class Source(BaseModel):
        catalog_sha256: str
        walk_graph_sha256: str
        candidate_count: int

    selection_type: Literal["temporary_candidate_selection"]
    candidate_source: Source
    selected: list[Entry]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("road", "walk", "candidates", "selection", "output"):
        parser.add_argument(f"--{argument}", type=Path, required=True)
    parser.add_argument("--walk-budget-m", type=float, default=400)
    parser.add_argument("--delay-multiplier", type=float, default=1.2)
    parser.add_argument("--evidence-summary", type=Path, action="append", default=[])
    parser.add_argument(
        "--hospital-stop", action="store_true",
        help="Incluye llegadas hipotéticas cerca de hospitales seleccionados.",
    )
    parser.add_argument("--hospital-corridor", action="store_true")
    parser.add_argument("--replace-corridor", choices=("oeste-este", "sur-norte"))
    parser.add_argument("--hospital-nearby", action="store_true")
    args = parser.parse_args()
    if not 0 < args.walk_budget_m <= 400:
        parser.error("--walk-budget-m debe estar entre 0 (exclusivo) y 400.")
    if not isfinite(args.delay_multiplier) or args.delay_multiplier < 1:
        parser.error("--delay-multiplier debe ser finito y al menos 1.")
    if args.output.exists():
        parser.error("Usa una carpeta nueva para la corrida exploratoria.")
    inputs = {name: _digest(getattr(args, name)) for name in ("road", "walk", "candidates", "selection")}
    report = AccessCandidateReport.model_validate_json(args.candidates.read_bytes())
    selection = Selection.model_validate_json(args.selection.read_bytes())
    source = selection.candidate_source
    if (
        source.walk_graph_sha256 != inputs["walk"]
        or source.walk_graph_sha256 != report.summary.walk_graph_sha256
        or source.catalog_sha256 != report.summary.catalog_sha256
        or source.candidate_count != len(report.candidates)
    ):
        parser.error("La selección corresponde a otra versión de los datos.")
    wanted = {(entry.role, entry.record_id) for entry in selection.selected}
    chosen = [c for c in report.candidates if (c.role, c.record_id) in wanted]
    if len(chosen) != len(selection.selected) or len(wanted) != len(chosen):
        parser.error("La selección contiene registros repetidos o desconocidos.")

    road = nx.read_graphml(args.road, node_type=int, edge_key_type=int, force_multigraph=True)
    walk = nx.read_graphml(args.walk, node_type=int)
    if not road.is_directed() or not nx.is_strongly_connected(road):
        parser.error("La red vial debe ser dirigida y fuertemente conexa.")
    project = Transformer.from_crs(4326, 32614, always_xy=True)
    nodes = sorted(road)
    xy = [project.transform(float(road.nodes[n]["x"]), float(road.nodes[n]["y"])) for n in nodes]
    index = cKDTree(xy)
    pois: list[POI] = []
    stops: list[Stop] = []
    terminals: set[int] = set()
    hospital_nodes: set[int] = set()
    hospital_walk_cost: dict[int, float] = {}
    if args.hospital_nearby:
        walk_nodes = sorted(walk)
        walk_xy = [project.transform(float(walk.nodes[n]["x"]), float(walk.nodes[n]["y"]))
                   for n in walk_nodes]
        walk_index = cKDTree(walk_xy)
    for c in chosen:
        kind = c.kind.lower()
        category = (
            "metrobus" if "metrob" in kind else "metro" if "metro" in kind
            else "escuela" if "school" in kind or "escuela" in kind else "hospital"
        )
        pois.append(POI(
            poi_id=f"{c.role}:{c.record_id}", name=c.name or c.record_id, kind=category,
            zone="Benito Juárez", source=c.source, weight=1.0,
            walk_node=c.candidate_walk_node, access_offset_m=c.snap_distance_m,
        ))
        if args.hospital_nearby and category == "hospital":
            center = project.transform(c.longitude, c.latitude)
            distances = nx.single_source_dijkstra_path_length(
                walk, c.candidate_walk_node, cutoff=args.walk_budget_m, weight="length_m"
            )
            for position in sorted(index.query_ball_point(center, args.walk_budget_m)):
                node = nodes[position]
                point = xy[position]
                if sum((a - b) ** 2 for a, b in zip(point, center)) < 80 ** 2:
                    continue
                offset, nearest = walk_index.query(point)
                walk_node = walk_nodes[int(nearest)]
                walk_cost = distances.get(walk_node, float("inf")) + offset + c.snap_distance_m
                if offset > 30 or walk_cost > args.walk_budget_m:
                    continue
                hospital_nodes.add(node)
                hospital_walk_cost[node] = min(walk_cost, hospital_walk_cost.get(node, float("inf")))
                for u, v, key in sorted(road.in_edges(node, keys=True)):
                    stops.append(Stop(
                        stop_id=f"cercana:{c.record_id}:{u}:{v}:{key}", arrival=(u, v, key),
                        walk_node=walk_node, access_offset_m=float(offset),
                    ))
        if c.role == "stop" or (
            not args.hospital_nearby
            and (args.hospital_stop or args.hospital_corridor or args.replace_corridor)
            and category == "hospital"
        ):
            _, position = index.query(project.transform(c.longitude, c.latitude))
            node = nodes[int(position)]
            arrivals = sorted(road.in_edges(node, keys=True))
            prefix = "hipotetica" if c.role != "stop" else "catalogo"
            for u, v, key in arrivals:
                stops.append(Stop(
                    stop_id=f"{prefix}:{c.record_id}:{u}:{v}:{key}", arrival=(u, v, key),
                    walk_node=c.candidate_walk_node, access_offset_m=c.snap_distance_m,
                ))
            if arrivals and c.role == "stop":
                terminals.add(node)
            elif arrivals:
                hospital_nodes.add(node)
    if len(terminals) < 2:
        parser.error("Se requieren dos terminales viales candidatas distintas.")
    coords = dict(zip(nodes, xy, strict=True))
    pairs: list[tuple[int, int]] = []
    for axis in (0, 1):
        ordered = sorted(terminals, key=lambda node: (coords[node][axis], node))
        pair = ordered[0], ordered[-1]
        pairs.append(pair if pair not in pairs else pair[::-1])
    corridors = tuple(
        Corridor(corridor_id=label, origin_node=u, destination_node=v)
        for label, (u, v) in zip(("oeste-este", "sur-norte"), pairs, strict=True)
    )
    if args.hospital_corridor or args.replace_corridor:
        if not hospital_nodes:
            parser.error("La selección no incluye un hospital con llegada vial candidata.")
        destination = min(hospital_nodes, key=lambda n: (hospital_walk_cost.get(n, 0.0), n))
        origin = max(
            terminals - {destination},
            key=lambda n: (sum((a - b) ** 2 for a, b in zip(coords[n], coords[destination])), -n),
        )
        corridors = tuple(c for c in corridors if c.corridor_id != args.replace_corridor)
        corridors = (*corridors, Corridor(
            corridor_id="acceso-hospital", origin_node=origin, destination_node=destination,
        ))
    nominal = Scenario(scenario_id="nominal")
    reference = evaluate_scenario(road, corridors, nominal)
    affected = sorted({r.edges[len(r.edges)//2] for r in reference if r.edges})
    delay = Scenario(scenario_id="demora_simulada", restrictions=tuple(
        EdgeRestriction(
            edge=edge, reason="Sensibilidad con demora supuesta",
            time_multiplier=args.delay_multiplier,
        )
        for edge in affected
    ))
    config = PilotConfig(
        corridors=corridors, pois=tuple(pois), stops=tuple(stops), scenarios=(nominal, delay),
        time_band="exploratorio_accesos_sin_verificar", demand_basis="exploratory",
        prioritize_access_routes=True,
        walk_access_equivalent_m=args.walk_budget_m,
    )
    print(execute(args.output, road, walk, config, inputs, args.evidence_summary))


if __name__ == "__main__":
    main()
