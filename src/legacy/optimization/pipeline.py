"""Pipeline de ejecución de la Fase 3: Optimización Bioinspirada (NSGA-II)."""

import json
from pathlib import Path

import networkx as nx

from config.settings import settings
from src.legacy.demand.generators import load_pois_with_metric_coords, snap_pois_to_network
from src.legacy.demand.od_matrix import generate_od_pairs
from src.legacy.graph.cleaner import project_node_coordinates
from src.legacy.graph.weights import assign_edge_weights
from src.legacy.optimization.benchmarks import build_optimization_summary
from src.legacy.optimization.nsga2 import NSGA2Solver


def run_optimization_pipeline(
    pop_size: int = 20,
    generations: int = 15,
    max_od_pairs: int = 15,
    seed: int = 42,
) -> tuple[Path, Path]:
    """Ejecuta el ciclo de optimización multiobjetivo bioinspirada sobre Benito Juárez.

    Args:
        pop_size: Tamaño de la población de planes de ruta.
        generations: Número de iteraciones evolutivas.
        max_od_pairs: Pares OD estratégicos a conectar simultáneamente.
        seed: Semilla determinista para reproducibilidad.

    Returns:
        Tupla con las rutas del resumen JSON y el archivo Parquet del frente de Pareto.
    """
    graph_path = settings.processed_data_dir / "road_network_lscc.graphml"
    print(f"[1/4] Cargando grafo vial LSCC desde {graph_path}...")
    G = nx.read_graphml(graph_path)
    G = nx.relabel_nodes(G, {n: int(n) if str(n).isdigit() else n for n in G.nodes()})

    for _, _, d in G.edges(data=True):
        if "travel_time_s" in d:
            d["travel_time_s"] = float(d["travel_time_s"])
        if "length_m" in d:
            d["length_m"] = float(d["length_m"])
        if "speed_kph" in d:
            d["speed_kph"] = float(d["speed_kph"])

    for _, d in G.nodes(data=True):
        if "x_m" in d:
            d["x_m"] = float(d["x_m"])
        if "y_m" in d:
            d["y_m"] = float(d["y_m"])

    G = project_node_coordinates(G)
    G = assign_edge_weights(G)

    print("[2/4] Preparando POIs y matriz de pares estratégicos...")
    pois = load_pois_with_metric_coords()
    pois = snap_pois_to_network(pois, G)

    od_pairs = generate_od_pairs(pois, min_volume_threshold=20.0, max_pairs=max_od_pairs)
    print(f"      {len(od_pairs)} corredores estratégicos seleccionados para optimizar.")

    print(
        f"[3/4] Inicializando motor evolutivo NSGA-II (P={pop_size}, G={generations}, Seed={seed})..."
    )
    solver = NSGA2Solver(
        G=G,
        od_pairs=od_pairs,
        pois=pois,
        population_size=pop_size,
        generations=generations,
        crossover_prob=0.8,
        mutation_prob=0.3,
        seed=seed,
    )

    pareto_front, history = solver.evolve()
    print(
        f"      Evolución culminada: {len(pareto_front)} soluciones no dominadas en el Frente de Pareto."
    )

    print("[4/4] Construyendo benchmark comparativo contra el Baseline de Fase 2...")
    baseline_stats = {}
    base_file = settings.outputs_dir / "baseline_metrics.json"
    if base_file.exists():
        with open(base_file, encoding="utf-8") as f:
            baseline_stats = json.load(f)

    json_path = settings.outputs_dir / "optimization_summary.json"
    parquet_path = settings.outputs_dir / "pareto_routes.parquet"

    build_optimization_summary(
        pareto_front=pareto_front,
        history=history,
        baseline_stats=baseline_stats,
        output_json_path=json_path,
        output_parquet_path=parquet_path,
    )

    print(f"==> Resumen de optimización guardado en: {json_path}")
    print(f"==> Rutas del Frente de Pareto guardadas en: {parquet_path}")

    return json_path, parquet_path


if __name__ == "__main__":
    run_optimization_pipeline()
