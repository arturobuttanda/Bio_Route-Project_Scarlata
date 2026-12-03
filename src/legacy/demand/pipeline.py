"""Pipeline de ejecución para la Fase 2: Demanda y Línea Base de Ruteo."""

from pathlib import Path

import networkx as nx

from config.settings import settings
from src.legacy.demand.generators import load_pois_with_metric_coords, snap_pois_to_network
from src.legacy.demand.od_matrix import generate_od_pairs
from src.legacy.graph.cleaner import project_node_coordinates
from src.legacy.graph.routing_baseline import compute_baseline_routes, save_baseline_artifacts
from src.legacy.graph.weights import assign_edge_weights


def run_demand_and_baseline_pipeline(
    graph_path: Path | None = None,
    max_od_pairs: int = 150,
) -> tuple[Path, Path]:
    """Ejecuta el flujo completo de demanda y baseline determinista.

    Args:
        graph_path: Ruta al archivo GraphML de la red vial LSCC.
        max_od_pairs: Límite de pares OD a procesar para el benchmark.

    Returns:
        Tupla con las rutas del archivo Parquet de rutas y el JSON de métricas.
    """
    if graph_path is None:
        graph_path = settings.processed_data_dir / "road_network_lscc.graphml"

    print(f"[1/4] Cargando grafo vial LSCC desde {graph_path}...")
    # Cargar grafo y asegurar identificadores de nodos enteros
    G = nx.read_graphml(graph_path)
    G = nx.relabel_nodes(G, {n: int(n) if str(n).isdigit() else n for n in G.nodes()})

    # Convertir atributos de aristas a tipos numéricos correctos tras la lectura de GraphML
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

    # Asegurar coordenadas métricas e impedancias
    G = project_node_coordinates(G)
    G = assign_edge_weights(G)

    print("[2/4] Cargando POIs (Metro, Metrobús, colonias) y anclando a la LSCC...")
    pois = load_pois_with_metric_coords()
    pois = snap_pois_to_network(pois, G)
    print(f"      {len(pois)} POIs anclados exitosamente.")

    print("[3/4] Generando pares OD calibrados con modelo gravitatorio...")
    od_pairs = generate_od_pairs(pois, min_volume_threshold=10.0, max_pairs=max_od_pairs)
    print(f"      {len(od_pairs)} pares OD generados.")

    print("[4/4] Ejecutando ruteo determinista A* (caminos mínimos)...")
    routes, summary = compute_baseline_routes(G, od_pairs, algorithm="astar")

    parquet_path, json_path = save_baseline_artifacts(routes, summary)

    print(f"==> Rutas baseline guardadas en: {parquet_path}")
    print(f"==> Resumen de métricas baseline en: {json_path}")
    print(
        f"    Pares alcanzables: {len(routes)} / {len(od_pairs)} (Unreachable: {summary.unreachable_pairs})"
    )
    print(
        f"    Tiempo medio: {summary.mean_travel_time_s:.1f}s | Distancia media: {summary.mean_distance_m:.1f}m"
    )
    print(f"    Horas-pasajero simuladas: {summary.total_passenger_hours:.2f} pax-hrs")

    return parquet_path, json_path


if __name__ == "__main__":
    run_demand_and_baseline_pipeline()
