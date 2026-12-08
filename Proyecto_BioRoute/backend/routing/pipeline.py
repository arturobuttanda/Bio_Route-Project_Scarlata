"""Ejecuta el piloto, genera el mapa y atiende consultas del cubo."""

import argparse
import json
import platform
from hashlib import sha256
from html import escape
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import folium
import networkx as nx

from backend.analytics.analytics import RunManifest, answer, write_corpus, write_cube
from backend.models.schemas import Corridor, EdgeRestriction, Scenario
from backend.routing.pilot import POI, PilotConfig, Plan, Stop, run_plans
from backend.sources.finalize_access_review import FinalizedAccessReport


def _digest(path: Path) -> str:
    with path.open("rb") as source:
        digest = sha256()
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_reviewed_accesses(
    config: PilotConfig,
    report: FinalizedAccessReport,
    *,
    graph_sha256: str,
    report_sha256: str,
) -> None:
    if config.access_review_sha256 != report_sha256:
        raise ValueError("El piloto no declara el checksum del manifiesto de accesos revisados.")
    if report.summary.walk_graph_sha256 != graph_sha256:
        raise ValueError("El manifiesto de accesos pertenece a otra red peatonal.")
    anchors = {anchor.record_id: anchor for anchor in report.anchors}
    for role, items, id_field in (
        ("poi", config.pois, "poi_id"),
        ("stop", config.stops, "stop_id"),
    ):
        for item in items:
            identifier = getattr(item, id_field)
            anchor = anchors.get(identifier)
            if anchor is None or anchor.role != role or not anchor.eligible_for_pilot:
                raise ValueError(f"{identifier}: el acceso carece de revisión elegible.")
            if anchor.walk_node != item.walk_node or abs(
                anchor.access_offset_m - item.access_offset_m
            ) > 0.01:
                raise ValueError(f"{identifier}: el anclaje no coincide con el manifiesto revisado.")


def synthetic_inputs() -> tuple[nx.MultiDiGraph, nx.DiGraph, PilotConfig]:
    """Ejemplo artificial con un punto compartido y una contingencia inviable."""
    road = nx.MultiDiGraph()
    walk = nx.DiGraph()
    positions = {
        1: (-99.17, 19.38),
        2: (-99.16, 19.38),
        3: (-99.165, 19.384),
        4: (-99.17, 19.385),
        5: (-99.16, 19.386),
    }
    for node, (lon, lat) in positions.items():
        road.add_node(node, x=lon, y=lat)
        walk.add_node(node, x=lon, y=lat)
    for u, v, seconds in [(1, 2, 100), (1, 3, 65), (3, 2, 75), (4, 5, 100), (4, 3, 65), (3, 5, 75)]:
        road.add_edge(u, v, key=0, travel_time_s=seconds, length_m=seconds * 8)
    kinds = ("hospital", "escuela", "metro", "metrobus")
    pois = []
    for i in range(12):
        node = 100 + i
        stop = (2, 3, 5)[i % 3]
        walk.add_node(node, x=positions[stop][0] + 0.0001, y=positions[stop][1] + 0.0001)
        walk.add_edge(node, stop, length_m=80 + i * 5)
        pois.append(
            POI(
                poi_id=f"P{i + 1}",
                name=f"Punto sintético {i + 1}",
                kind=kinds[i % 4],
                zone=f"zona-{i % 2 + 1}",
                source="fixture",
                weight=1 + i % 3,
                walk_node=node,
            )
        )
    return (
        road,
        walk,
        PilotConfig(
            corridors=(
                Corridor(corridor_id="A", origin_node=1, destination_node=2),
                Corridor(corridor_id="B", origin_node=4, destination_node=5),
            ),
            pois=tuple(pois),
            stops=(
                Stop(stop_id="A-terminal", arrival=(1, 2, 0), walk_node=2),
                Stop(stop_id="A-central", arrival=(1, 3, 0), walk_node=3),
                Stop(stop_id="A-alterna", arrival=(3, 2, 0), walk_node=2),
                Stop(stop_id="B-terminal", arrival=(4, 5, 0), walk_node=5),
                Stop(stop_id="B-central", arrival=(4, 3, 0), walk_node=3),
                Stop(stop_id="B-alterna", arrival=(3, 5, 0), walk_node=5),
            ),
            scenarios=(
                Scenario(scenario_id="nominal"),
                Scenario(
                    scenario_id="congestion",
                    restrictions=(
                        EdgeRestriction(
                            edge=(4, 5, 0), reason="Demora simulada", time_multiplier=1.2
                        ),
                    ),
                ),
                Scenario(
                    scenario_id="cierre",
                    restrictions=(
                        EdgeRestriction(edge=(1, 2, 0), reason="Cierre simulado", closed=True),
                        EdgeRestriction(edge=(4, 5, 0), reason="Cierre simulado", closed=True),
                        EdgeRestriction(edge=(3, 5, 0), reason="Cierre simulado", closed=True),
                    ),
                ),
            ),
            time_band="piloto",
            demand_basis="synthetic",
        ),
    )


def _selected(plans: list[Plan], scenario: str) -> list[Plan]:
    group = [p for p in plans if p.scenario_id == scenario]
    baseline = next(p for p in group if p.method == "dijkstra")
    optimized = [p for p in group if p.method == "nsga2"]
    if not optimized:
        return [baseline]
    best = min(optimized, key=lambda p: (-p.coverage, p.mean_time_s, p.overlap_m, p.plan_id))
    return [baseline, best]


def write_map(
    output: Path,
    road: nx.MultiDiGraph,
    walk: nx.Graph,
    config: PilotConfig,
    selected: list[Plan],
    run_id: str,
) -> None:
    def point(graph: nx.Graph, node: int) -> tuple[float, float]:
        return float(graph.nodes[node]["y"]), float(graph.nodes[node]["x"])

    result = folium.Map(location=point(road, config.corridors[0].origin_node), zoom_start=14)
    markers = folium.FeatureGroup(name="Puntos calientes")
    for poi in config.pois:
        folium.CircleMarker(point(walk, poi.walk_node), radius=5, tooltip=escape(poi.name)).add_to(
            markers
        )
    markers.add_to(result)
    for index, plan in enumerate(selected):
        count = sum(path is not None for path in plan.paths)
        label = f"{plan.plan_id} · {plan.coverage:.1%} · {count}/{len(plan.paths)} factibles"
        layer = folium.FeatureGroup(name=escape(label), show=index == 0)
        stops = {s for path in plan.paths if path for s in path.stops}
        for stop in config.stops:
            if stop.stop_id in stops:
                folium.CircleMarker(
                    point(road, stop.arrival[1]),
                    radius=3,
                    color="#13654d",
                    tooltip=escape(stop.stop_id),
                ).add_to(layer)
        for path in plan.paths:
            if path:
                color = "#294bd6" if plan.method == "dijkstra" else "#b32c48"
                for u, v, _ in path.edges:
                    folium.PolyLine([point(road, u), point(road, v)], color=color).add_to(layer)
        layer.add_to(result)
    folium.LayerControl(collapsed=False).add_to(result)
    result.get_root().html.add_child(
        folium.Element(
            f'<div style="position:fixed;bottom:10px;left:10px;padding:8px;background:white;z-index:999">'
            f"Corrida {escape(run_id)} · Demanda {escape(config.demand_basis)} · Trazado esquemático</div>"
        )
    )
    result.save(str(output / "mapa.html"))


def execute(
    output: Path, road: nx.MultiDiGraph, walk: nx.Graph, config: PilotConfig, inputs: dict[str, str],
    evidence_files: list[Path] | None = None,
) -> str:
    started = perf_counter()
    module_dir = Path(__file__).resolve().parent
    backend_dir = module_dir.parent
    sources_dir = backend_dir / "sources"
    analytics_dir = backend_dir / "analytics"
    source_files = sorted(
        [
            *module_dir.glob("*.py"),
            *analytics_dir.glob("*.py"),
            *(backend_dir / "models").glob("*.py"),
            backend_dir / "models" / "cubes.sql",
            sources_dir / "catalog_queries.py",
            sources_dir / "ridership_queries.py",
        ]
    )
    code = sha256("".join(_digest(path) for path in source_files).encode()).hexdigest()
    inputs = dict(inputs)
    for evidence_path in evidence_files or []:
        if not evidence_path.is_file():
            raise FileNotFoundError(f"No se encontró el resumen para RAG: {evidence_path}")
        inputs[f"evidence:{evidence_path.name}"] = _digest(evidence_path)
    dependencies = {
        name: version(name) for name in ("networkx", "pydantic", "duckdb", "deap", "folium")
    }
    identity = json.dumps(
        [inputs, config.model_dump(), code, platform.python_version(), dependencies], sort_keys=True
    )
    run_id = sha256(identity.encode()).hexdigest()[:16]
    plans, baselines = run_plans(road, walk, config)
    selected = [
        plan for scenario in config.scenarios for plan in _selected(plans, scenario.scenario_id)
    ]
    manifest = RunManifest(
        run_id=run_id,
        inputs=inputs,
        code_sha256=code,
        config=config,
        python_version=platform.python_version(),
        dependencies=dependencies,
        elapsed_s=perf_counter() - started,
    )
    output.mkdir(parents=True, exist_ok=True)
    write_cube(output, manifest, plans, baselines)
    write_corpus(output, evidence_files)
    write_map(output, road, walk, config, selected, run_id)
    (output / "manifest.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    summary = {
        "run_id": run_id,
        "demand_basis": config.demand_basis,
        "plan_count": len(plans),
        "selected": [
            {
                "plan_id": p.plan_id,
                "coverage": p.coverage,
                "mean_time_s": p.mean_time_s,
                "overlap_m": p.overlap_m,
                "feasible": sum(path is not None for path in p.paths),
            }
            for p in selected
        ],
    }
    (output / "pilot_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return run_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--road", type=Path)
    parser.add_argument("--walk", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--reviewed-accesses", type=Path)
    parser.add_argument("--question")
    parser.add_argument("--service-network", type=Path, help="Red de líneas exportada para consultas de viaje.")
    parser.add_argument("--run-id")
    parser.add_argument("--plan-id")
    parser.add_argument("--scenario", default="nominal")
    parser.add_argument("--reference-plan")
    parser.add_argument("--poi-id")
    parser.add_argument("--min-coverage", type=float)
    parser.add_argument("--ridership-db", type=Path)
    parser.add_argument("--ridership-snapshot")
    parser.add_argument("--ridership-year", type=int)
    parser.add_argument("--ridership-month", type=int)
    parser.add_argument("--ridership-line")
    parser.add_argument("--catalog-db", type=Path)
    parser.add_argument(
        "--evidence-summary", type=Path, action="append", default=[],
        help="Resumen JSON compacto que se indexará en el RAG; puede repetirse.",
    )
    parser.add_argument("--model", help="Modelo disponible en Ollama local.")
    args = parser.parse_args()
    if args.question:
        if args.service_network:
            from backend.analytics.service_query import ServiceNetwork, answer_question

            network = ServiceNetwork.model_validate_json(args.service_network.read_bytes())
            print(answer_question(network, args.question))
            return
        print(
            answer(
                args.output,
                args.question,
                args.run_id,
                args.plan_id,
                args.model,
                scenario=args.scenario,
                reference_plan=args.reference_plan,
                poi_id=args.poi_id,
                min_coverage=args.min_coverage,
                ridership_database=args.ridership_db,
                ridership_snapshot=args.ridership_snapshot,
                ridership_year=args.ridership_year,
                ridership_month=args.ridership_month,
                ridership_line=args.ridership_line,
                catalog_database=args.catalog_db,
            )
        )
        return
    if args.synthetic and not any(
        (args.road, args.walk, args.config, args.reviewed_accesses)
    ):
        road, walk, config = synthetic_inputs()
        inputs = {"fixture": "synthetic-v1"}
    elif not args.synthetic and all((args.road, args.walk, args.config)):
        if args.reviewed_accesses is None:
            parser.error("El piloto real requiere --reviewed-accesses.")
        road = nx.read_graphml(args.road, node_type=int, force_multigraph=True, edge_key_type=int)
        if not road.is_directed():
            parser.error("La red vial debe ser dirigida.")
        walk = nx.read_graphml(args.walk, node_type=int)
        config = PilotConfig.model_validate_json(args.config.read_text(encoding="utf-8"))
        reviewed_accesses = FinalizedAccessReport.model_validate_json(
            args.reviewed_accesses.read_text(encoding="utf-8")
        )
        _validate_reviewed_accesses(
            config,
            reviewed_accesses,
            graph_sha256=_digest(args.walk),
            report_sha256=_digest(args.reviewed_accesses),
        )
        inputs = {
            name: _digest(getattr(args, name))
            for name in ("road", "walk", "config", "reviewed_accesses")
        }
    else:
        parser.error("Usa --synthetic o proporciona --road, --walk y --config.")
    print(execute(args.output, road, walk, config, inputs, args.evidence_summary))


if __name__ == "__main__":
    main()
