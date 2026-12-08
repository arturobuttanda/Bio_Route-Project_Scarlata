"""Construye una red peatonal independiente para el piloto de movilidad."""

import argparse
import json
from hashlib import file_digest
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx
import numpy as np
import osmnx as ox
from pydantic import BaseModel, Field
from pyproj import Transformer
from shapely import transform
from shapely.geometry import LineString

from backend.sources.boundary import get_benito_juarez_polygon
from backend.sources.pedestrian_costs import PedestrianCostConfig, apply_pedestrian_costs
from config.settings import settings

PEDESTRIAN_EDGE_TAGS = (
    "highway",
    "name",
    "surface",
    "smoothness",
    "lit",
    "incline",
    "foot",
    "access",
    "sidewalk",
    "crossing",
    "kerb",
    "tactile_paving",
    "width",
    "sac_scale",
    "stairs",
    "conveying",
    "maxspeed",
)


class PedestrianSummary(BaseModel):
    nodes: int
    edges: int
    weak_components: int
    is_weakly_connected: bool
    largest_component_nodes: int
    largest_component_share: float
    isolated_nodes: int
    cost_model_version: str
    step_free_edge_count: int
    step_free_edge_share: float
    directed_length_km: float
    boundary_source: str
    buffer_m: float | None
    metric_crs: str = "EPSG:32614"
    source: str = "OpenStreetMap"
    extract_sha256: str | None = None
    network_profile: str = "OSM walk"
    edge_tag_coverage: dict[str, float] = Field(default_factory=dict)


def _graphml_value(value: object) -> str | float | int | bool:
    """Convierte tags OSM a tipos admitidos por GraphML sin perder listas simples."""
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, set):
        value = sorted(value, key=str)
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return str(value)


def _has_tag(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True


def metric_walk_network(graph: nx.MultiDiGraph) -> nx.MultiDiGraph:
    """Mide aristas en UTM 14N y conserva x/y geográficas para anclaje y mapa."""
    if not graph or not graph.number_of_edges():
        raise ValueError("La red peatonal carece de aristas.")
    projection = Transformer.from_crs("EPSG:4326", "EPSG:32614", always_xy=True)
    result = graph.copy()
    for _, node in result.nodes(data=True):
        lon, lat = float(node["x"]), float(node["y"])
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("Las coordenadas peatonales deben estar en EPSG:4326.")
        node["x_m"], node["y_m"] = projection.transform(lon, lat)
    for u, v, key, edge in result.edges(keys=True, data=True):
        geometry = edge.get("geometry")
        if geometry is None:
            geometry = LineString([(result.nodes[n]["x"], result.nodes[n]["y"]) for n in (u, v)])
        distance = transform(
            geometry, lambda coordinates: np.column_stack(projection.transform(*coordinates.T))
        ).length
        if not isfinite(distance) or distance <= 0:
            raise ValueError(f"Longitud peatonal inválida en arista {(u, v, key)}.")
        edge["length_m"] = distance
    result.graph["metric_crs"] = "EPSG:32614"
    return result


def build_pedestrian_network(
    output: Path,
    *,
    buffer_m: float = 500.0,
    allow_bbox: bool = False,
    cost_config: PedestrianCostConfig = PedestrianCostConfig(),
) -> PedestrianSummary:
    boundary = get_benito_juarez_polygon(buffer_meters=int(buffer_m))
    # La frontera de respaldo se identifica en la función de ingestión.
    source = boundary.attrs.get("boundary_source", "osm")
    if source == "bbox" and not allow_bbox:
        raise RuntimeError(
            "No se obtuvo el polígono OSM. Usa --allow-bbox para aceptar el recorte aproximado."
        )
    boundary_geo = boundary.to_crs("EPSG:4326")
    if "type" in boundary_geo.columns and (boundary_geo["type"] == "buffered_boundary").any():
        polygon = boundary_geo.loc[boundary_geo["type"] == "buffered_boundary", "geometry"].iloc[0]
    else:
        polygon = boundary_geo.geometry.iloc[-1]
    return _export_pedestrian_network(
        ox.graph_from_polygon(polygon, network_type="walk", retain_all=True),
        output,
        boundary_source=source,
        buffer_m=buffer_m,
        cost_config=cost_config,
    )


def import_pedestrian_extract(
    source: Path,
    output: Path,
    *,
    cost_config: PedestrianCostConfig = PedestrianCostConfig(),
) -> PedestrianSummary:
    """Importa un extracto OSM XML recortado y filtrado para circulación peatonal."""
    if source.resolve() in {output.resolve(), output.with_suffix(".summary.json").resolve()}:
        raise ValueError("El archivo de origen y los archivos de salida deben ser distintos.")
    with source.open("rb") as stream:
        checksum = file_digest(stream, "sha256").hexdigest()
    graph = ox.graph_from_xml(source, bidirectional=True, retain_all=True)
    return _export_pedestrian_network(
        graph,
        output,
        boundary_source="local_extract",
        buffer_m=None,
        extract_sha256=checksum,
        network_profile="OSM XML prefiltrado para caminabilidad",
        cost_config=cost_config,
    )


def import_pedestrian_pbf(
    source: Path,
    output: Path,
    *,
    buffer_m: float = 500.0,
    overwrite: bool = False,
    cost_config: PedestrianCostConfig = PedestrianCostConfig(),
) -> PedestrianSummary:
    """Filtra un PBF regional con el perfil caminable de Pyrosm y exporta el grafo.

    El lector out-of-core reduce la memoria del parseo; el grafo NetworkX final
    sí reside en RAM. Se preservan los componentes para revelar desconexiones.
    """
    source = source.resolve()
    output = output.resolve()
    if source == output or source == output.with_suffix(".summary.json"):
        raise ValueError("El PBF de origen y los archivos de salida deben ser distintos.")
    if not overwrite and (
        output.exists() or output.with_suffix(".summary.json").exists()
    ):
        raise FileExistsError(f"La red ya existe; usa --overwrite para reemplazarla: {output}")
    if source.suffix.lower() != ".pbf" or not source.is_file() or source.stat().st_size == 0:
        raise ValueError("Se requiere un PBF regional completo y no vacío.")
    try:
        from pyrosm import OSM
    except ImportError as err:
        raise RuntimeError(
            'El filtro PBF requiere Pyrosm. Instálalo con: pip install -e ".[pbf]"'
        ) from err

    with source.open("rb") as stream:
        checksum = file_digest(stream, "sha256").hexdigest()
    osm = OSM(
        filepath=str(source),
        keep_metadata=False,
        engine="out_of_core",
        workers=1,
    )
    graph = osm.get_graph(
        network_type="walking",
        graph_type="networkx",
        force_bidirectional=True,
        retain_all=True,
        simplify=False,
        osmnx_compatible=True,
        extra_attributes=list(PEDESTRIAN_EDGE_TAGS),
    )
    return _export_pedestrian_network(
        graph,
        output,
        boundary_source="regional_pbf",
        buffer_m=buffer_m,
        extract_sha256=checksum,
        network_profile="Pyrosm walking; acceso peatonal público; componentes preservados",
        cost_config=cost_config,
    )


def _export_pedestrian_network(
    graph: nx.MultiDiGraph,
    output: Path,
    *,
    boundary_source: str,
    buffer_m: float | None,
    extract_sha256: str | None = None,
    network_profile: str = "OSM walk",
    cost_config: PedestrianCostConfig = PedestrianCostConfig(),
) -> PedestrianSummary:
    graph = apply_pedestrian_costs(metric_walk_network(graph), config=cost_config)
    largest_component_nodes = max(
        (len(component) for component in nx.weakly_connected_components(graph)),
        default=0,
    )
    weak_components = nx.number_weakly_connected_components(graph)
    isolated_nodes = sum(1 for _, degree in graph.degree() if degree == 0)
    step_free_edge_count = sum(
        1 for _, _, attrs in graph.edges(data=True) if attrs["step_free"]
    )
    summary = PedestrianSummary(
        nodes=graph.number_of_nodes(),
        edges=graph.number_of_edges(),
        weak_components=weak_components,
        is_weakly_connected=weak_components == 1,
        largest_component_nodes=largest_component_nodes,
        largest_component_share=round(
            largest_component_nodes / graph.number_of_nodes(), 4
        ),
        isolated_nodes=isolated_nodes,
        cost_model_version=cost_config.version,
        step_free_edge_count=step_free_edge_count,
        step_free_edge_share=round(step_free_edge_count / graph.number_of_edges(), 4),
        directed_length_km=round(
            sum(e["length_m"] for _, _, e in graph.edges(data=True)) / 1000, 3
        ),
        boundary_source=boundary_source,
        buffer_m=buffer_m,
        extract_sha256=extract_sha256,
        network_profile=network_profile,
        edge_tag_coverage={
            tag: round(
                sum(
                    1
                    for _, _, attrs in graph.edges(data=True)
                    if _has_tag(attrs.get(tag))
                )
                / graph.number_of_edges(),
                4,
            )
            for tag in PEDESTRIAN_EDGE_TAGS
        },
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    # NetworkX lee números tipados directamente. OSMnx serializa atributos como texto.
    portable = nx.MultiDiGraph()
    portable.graph.update(
        crs="EPSG:4326",
        metric_crs="EPSG:32614",
        source_attribution="© OpenStreetMap contributors, ODbL",
        pedestrian_cost_model=cost_config.version,
        assumed_walking_speed_mps=cost_config.walking_speed_mps,
        night_unlit_multiplier=cost_config.unlit_night_multiplier,
    )
    for node, attrs in graph.nodes(data=True):
        portable.add_node(
            node, **{field: float(attrs[field]) for field in ("x", "y", "x_m", "y_m")}
        )
    for u, v, key, attrs in graph.edges(keys=True, data=True):
        portable.add_edge(
            u,
            v,
            key=key,
            **{
                field: _graphml_value(attrs[field])
                for field in (
                    "length_m",
                    *PEDESTRIAN_EDGE_TAGS,
                    "walk_time_s",
                    "walk_cost_general_s",
                    "walk_cost_night_s",
                    "walk_cost_step_free_s",
                    "walk_surface_factor",
                    "walk_night_factor",
                    "step_free",
                    "walk_cost_model",
                )
                if field in attrs and _has_tag(attrs[field])
            },
        )
    summary_path = output.with_suffix(".summary.json")
    with TemporaryDirectory(prefix=".pedestrian_graph_", dir=output.parent) as temp_name:
        temp_dir = Path(temp_name)
        temp_graph = temp_dir / output.name
        temp_summary = temp_dir / summary_path.name
        nx.write_graphml(portable, temp_graph)
        temp_summary.write_text(summary.model_dump_json(indent=2), encoding="utf-8")
        temp_graph.replace(output)
        temp_summary.replace(summary_path)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=settings.processed_data_dir / "peatonal.graphml"
    )
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--allow-bbox", action="store_true")
    sources.add_argument(
        "--osm-xml", type=Path, help="Extracto OSM XML recortado y filtrado para peatones."
    )
    sources.add_argument(
        "--osm-pbf", type=Path, help="PBF regional para filtrar vías peatonales con Pyrosm."
    )
    parser.add_argument("--buffer-m", type=float, default=500.0)
    parser.add_argument(
        "--walking-speed-mps",
        type=float,
        default=PedestrianCostConfig().walking_speed_mps,
        help="Velocidad base supuesta para estimar tiempo peatonal; valor de escenario.",
    )
    parser.add_argument(
        "--night-unlit-multiplier",
        type=float,
        default=PedestrianCostConfig().unlit_night_multiplier,
        help="Penalización experimental de tramos explícitamente sin iluminación.",
    )
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if args.buffer_m < 0:
        parser.error("--buffer-m debe ser mayor o igual que cero.")
    if args.output.suffix.lower() != ".graphml":
        parser.error("La salida debe usar la extensión .graphml.")
    try:
        cost_config = PedestrianCostConfig(
            walking_speed_mps=args.walking_speed_mps,
            unlit_night_multiplier=args.night_unlit_multiplier,
        )
    except ValueError as err:
        parser.error(str(err))
    if args.osm_xml:
        summary = import_pedestrian_extract(args.osm_xml, args.output, cost_config=cost_config)
    elif args.osm_pbf:
        summary = import_pedestrian_pbf(
            args.osm_pbf,
            args.output,
            buffer_m=args.buffer_m,
            overwrite=args.overwrite,
            cost_config=cost_config,
        )
    else:
        summary = build_pedestrian_network(
            args.output,
            buffer_m=args.buffer_m,
            allow_bbox=args.allow_bbox,
            cost_config=cost_config,
        )
    print(json.dumps(summary.model_dump(), ensure_ascii=False))


if __name__ == "__main__":
    main()
