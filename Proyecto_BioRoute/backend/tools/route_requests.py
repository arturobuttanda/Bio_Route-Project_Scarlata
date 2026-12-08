"""Prepara el planificador local con cobertura aproximada y cinco ejemplos."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import geopandas as gpd
import networkx as nx
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import box
from shapely.ops import unary_union

from backend.analytics.analytics import RunManifest
from backend.routing.engine import scenario_graph
from backend.routing.pilot import stop_coverage
from backend.routing.pipeline import _digest
from backend.sources.cdmx_catalog import SOURCES, _extract, _key, _text
from frontend import decorate


def transport_lines(bounds: tuple[float, float, float, float]) -> dict[str, list]:
    """Extrae solo trazados lineales oficiales dentro de la vista del piloto."""
    result: dict[str, list] = {"metro": [], "metrobus": []}
    extent = box(*bounds)
    unproject = Transformer.from_crs(32614, 4326, always_xy=True)
    with TemporaryDirectory() as directory:
        for source in SOURCES:
            if source.kind not in result or not source.path.is_file():
                continue
            kind = source.kind
            for filename in _extract(source.path, Path(directory) / kind):
                frame = gpd.read_file(filename)
                if frame.crs is None:
                    continue
                frame = frame[frame.geom_type.isin(("LineString", "MultiLineString"))].to_crs(32614)
                columns = {_key(str(column)): column for column in frame.columns}
                label_column = next(
                    (columns[key] for key in ("linea", "numlinea", "cvelinea", "line", "nombre") if key in columns),
                    None,
                )
                for _, row in frame.iterrows():
                    geometry = row.geometry.intersection(extent).simplify(3)
                    label = _text(row[label_column], "") if label_column is not None else ""
                    parts = [geometry] if geometry.geom_type == "LineString" else getattr(geometry, "geoms", ())
                    for part in parts:
                        if part.geom_type != "LineString" or part.is_empty:
                            continue
                        positions = [
                            unproject.transform(x, y)[::-1] for x, y, *_ in part.coords
                        ]
                        result[kind].append([label, positions])
    return result


def medical_points(pbf: Path, boundary: Path) -> tuple[list[list], dict[str, str]]:
    """Obtiene establecimientos médicos de OSM dentro de la alcaldía."""
    from pyrosm import OSM

    labels = {
        "hospital": "Hospital", "clinic": "Clínica", "doctors": "Consultorio",
        "dentist": "Consultorio dental", "health_centre": "Centro de salud",
        "health_center": "Centro de salud", "physiotherapist": "Fisioterapia",
        "rehabilitation": "Centro de rehabilitación",
    }
    area = unary_union(gpd.read_file(boundary).to_crs(32614).geometry)
    features = OSM(str(pbf)).get_data_by_custom_criteria(
        custom_filter={"amenity": list(labels), "healthcare": list(labels)},
        tags_as_columns=["name", "amenity", "healthcare"],
        keep_other_tags=False,
    )
    if features is None or features.empty:
        return [], {}
    project = Transformer.from_crs(32614, 4326, always_xy=True)
    points, types, seen = [], {}, set()
    for _, row in features.to_crs(32614).iterrows():
        kind = _text(row.get("healthcare"), "")
        if kind not in labels:
            kind = _text(row.get("amenity"), "")
        geom = row.geometry
        if kind not in labels or geom is None or geom.is_empty:
            continue
        point = geom.representative_point()
        if not area.covers(point):
            continue
        name = _text(row.get("name"), labels[kind] + " sin nombre")
        if kind == "hospital" and "xoco" in _key(name):
            continue
        dedup = (_key(name), round(point.x / 15), round(point.y / 15))
        if dedup in seen:
            continue
        seen.add(dedup)
        identifier = f"poi:osm-medical:{row['osm_type']}:{row['id']}"
        lon, lat = project.transform(point.x, point.y)
        points.append([identifier, name, "hospital", lat, lon])
        types[identifier] = labels[kind]
    return sorted(points, key=lambda point: (point[1].casefold(), point[0])), types


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=Path("outputs/piloto_hospital_lateral_bj"))
    parser.add_argument("--road", type=Path, default=Path("data/processed/road_network_lscc.graphml"))
    parser.add_argument("--walk", type=Path, default=Path("data/processed/peatonal.graphml"))
    parser.add_argument("--output", type=Path, default=Path("outputs/planificador_rutas_bj.html"))
    parser.add_argument("--medical-pbf", type=Path, default=Path("data/processed/benito_juarez_500m.osm.pbf"))
    parser.add_argument("--boundary", type=Path, default=Path("data/processed/bj_boundary.gpkg"))
    args = parser.parse_args()
    manifest = RunManifest.model_validate_json((args.run / "manifest.json").read_bytes())
    for name in ("road", "walk"):
        if _digest(getattr(args, name)) != manifest.inputs[name]:
            parser.error(f"La red {name} no corresponde a la corrida.")
    road = nx.read_graphml(args.road, node_type=int, edge_key_type=int, force_multigraph=True)
    walk = nx.read_graphml(args.walk, node_type=int)
    config = manifest.config
    nodes = sorted(road)
    index = {node: i for i, node in enumerate(nodes)}
    points = {poi.poi_id: poi for poi in config.pois}
    coverage = stop_coverage(walk, config)
    served: dict[tuple, set[str]] = {}
    passenger_access: dict[tuple, dict[str, list[float | None]]] = {}
    walking: dict[int, tuple[dict, dict]] = {}
    reverse_walk = walk.reverse(copy=False) if walk.is_directed() else walk
    stations: dict[str, list] = {}
    stop_choices: dict[str, str] = {}
    for stop in config.stops:
        available = served.setdefault(stop.arrival, set())
        available.update(coverage[stop.stop_id])
        if stop.walk_node not in walking:
            walking[stop.walk_node] = tuple(
                nx.single_source_dijkstra_path_length(
                    network, stop.walk_node, cutoff=config.walk_access_equivalent_m, weight="length_m"
                )
                for network in (reverse_walk, walk)
            )
        access = passenger_access.setdefault(stop.arrival, {})
        for point in config.pois:
            distances = [distance.get(point.walk_node, float("inf"))
                         + point.access_offset_m + stop.access_offset_m
                         for distance in walking[stop.walk_node]]
            for direction, distance in enumerate(distances):
                if distance <= config.walk_access_equivalent_m:
                    pair = access.setdefault(point.poi_id, [None, None])
                    seconds = round(distance / 1.25, 1)
                    pair[direction] = seconds if pair[direction] is None else min(pair[direction], seconds)
        base = stop.stop_id.rsplit(":", 3)[0]
        if base.startswith("cercana:"):
            hospital = points.get("poi:" + base.removeprefix("cercana:"))
            if hospital and hospital.kind == "hospital" and hospital.poi_id in available:
                identifier = f"lateral:{hospital.poi_id}"
                available.add(identifier)
                stop_choices[hospital.poi_id] = identifier
                node = walk.nodes[hospital.walk_node]
                stations[identifier] = [
                    identifier, hospital.name, "Parada cercana al hospital",
                    float(node["y"]), float(node["x"]),
                ]
            continue
        record = base.removeprefix("catalogo:")
        station = points.get(f"stop:{record}")
        if station is not None and station.kind in {"metro", "metrobus"}:
            identifier = f"estacion:{record}"
            available.add(identifier)
            stop_choices[station.poi_id] = identifier
            node = walk.nodes[station.walk_node]
            stations[identifier] = [
                identifier, station.name, f"Parada obligatoria · {station.kind}",
                float(node["y"]), float(node["x"]),
            ]
    if not stations:
        raise ValueError("La corrida no contiene llegadas viales de Metro o Metrobús.")
    edges = []
    access_edges = {}
    legal = scenario_graph(road, config.permanent_exclusions)
    project = Transformer.from_crs(4326, 32614, always_xy=True)
    road_points = [
        [float(road.nodes[n]["y"]), float(road.nodes[n]["x"])] for n in nodes
    ]
    metric_nodes = [project.transform(lon, lat) for lat, lon in road_points]
    road_index = cKDTree(metric_nodes)
    medical, medical_types = medical_points(args.medical_pbf, args.boundary)
    for identifier, name, _, lat, lon in medical:
        offset, nearest = road_index.query(project.transform(lon, lat))
        arrivals = list(legal.in_edges(nodes[int(nearest)], keys=True))
        if offset > 80 or not arrivals:
            continue
        requirement = f"propuesta:{identifier}"
        stop_choices[identifier] = requirement
        stations[requirement] = [requirement, name, "Parada propuesta", lat, lon]
        for edge in arrivals:
            served.setdefault(edge, set()).add(requirement)
    for point in points.values():
        if point.poi_id in stop_choices:
            continue
        anchor = walk.nodes[point.walk_node]
        lat, lon = float(anchor["y"]), float(anchor["x"])
        offset, nearest = road_index.query(project.transform(lon, lat))
        arrivals = list(legal.in_edges(nodes[int(nearest)], keys=True))
        if offset > 80 or not arrivals:
            continue
        identifier = f"propuesta:{point.poi_id}"
        stop_choices[point.poi_id] = identifier
        stations[identifier] = [identifier, point.name, "Parada propuesta", lat, lon]
        for edge in arrivals:
            served.setdefault(edge, set()).add(identifier)
    scenario_networks = [scenario_graph(legal, scenario) for scenario in config.scenarios]
    for u, v, key, data in legal.edges(keys=True, data=True):
        edge = (u, v, key)
        times = [
            float(network.edges[edge]["travel_time_s"]) if network.has_edge(*edge) else None
            for network in scenario_networks
        ]
        if edge in passenger_access:
            access_edges[len(edges)] = passenger_access[edge]
        highway = str(data.get("highway", "")).lower()
        road_class = next(
            (kind for kind in ("motorway", "trunk", "primary", "secondary", "tertiary")
             if kind in highway),
            "local",
        )
        edges.append([
            index[u], index[v], float(data["travel_time_s"]),
            sorted(served.get(edge, ())), times, road_class,
        ])
    corridors = {c.corridor_id: c for c in config.corridors}
    summary = json.loads((args.run / "pilot_summary.json").read_bytes())
    plan = next(p["plan_id"] for p in summary["selected"] if p["plan_id"].startswith("nominal:nsga2:"))
    with duckdb.connect(str(args.run / "pilot.duckdb"), read_only=True) as db:
        rows = db.execute("""
            SELECT DISTINCT corridor, poi_id FROM bridge_stop_poi
            WHERE run_id=? AND plan_id=? ORDER BY corridor, poi_id
        """, [manifest.run_id, plan]).fetchall()
    groups = {name: [points[p] for c, p in rows if c == name] for name in corridors}
    demos = []
    requests = [
        ("Acceso al hospital", ("hospital",)),
        ("Corredor escolar", ("escuela", "escuela")),
        ("Conexión con el Metro", ("metro",)),
        ("Conexión con Metrobús", ("metrobus",)),
        ("Escuela y transporte", ("escuela", "metro")),
    ]
    for title, kinds in requests:
        options = list(groups.items())
        if title == "Escuela y transporte":
            options.reverse()
        for name, available in options:
            selected = []
            for kind in kinds:
                match = next((p for p in available if p.kind == kind and p.poi_id not in selected), None)
                if match is None:
                    break
                selected.append(match.poi_id)
            if len(selected) == len(kinds):
                c = corridors[name]
                demos.append([title, index[c.origin_node], index[c.destination_node], selected])
                break
        else:
            raise ValueError(f"No se encontró un ejemplo factible para {title}.")
    payload = dict(
        nodes=road_points,
        edges=edges, demos=demos,
        points=[[p.poi_id, p.name, p.kind, float(walk.nodes[p.walk_node]["y"]),
                 float(walk.nodes[p.walk_node]["x"])] for p in points.values()] + medical + list(stations.values()),
        budget=config.walk_access_equivalent_m,
        scenarios=[scenario.scenario_id for scenario in config.scenarios],
        version=manifest.run_id,
        stop_choices=stop_choices,
        medical_types=medical_types,
        passenger_access=access_edges,
    )
    boundary = unary_union(gpd.read_file(args.boundary).to_crs(32614).geometry)
    simplified = boundary.simplify(8, preserve_topology=True)
    area = gpd.GeoSeries([simplified], crs=32614).to_crs(4326)
    payload["boundary"] = area.__geo_interface__["features"][0]["geometry"]
    payload["metric_nodes"] = metric_nodes
    payload["metric_points"] = {
        identifier: project.transform(lon, lat)
        for identifier, _, _, lat, lon in payload["points"]
    }
    xs, ys = zip(*metric_nodes, strict=True)
    payload["transport_lines"] = transport_lines(
        (min(xs) - 500, min(ys) - 500, max(xs) + 500, max(ys) + 500)
    )
    frontend = Path(__file__).resolve().parents[2] / "frontend"
    template = (frontend / "route_requests.html").read_text(encoding="utf-8")
    network_js = (frontend / "fixed_network.js").read_text(encoding="utf-8")
    vendor = frontend / "vendor"
    leaflet_bytes = (vendor / "leaflet.js").read_bytes()
    if sha256(leaflet_bytes).hexdigest() != "db49d009c841f5ca34a888c96511ae936fd9f5533e90d8b2c4d57596f4e5641a":
        raise ValueError("La copia de Leaflet no coincide con la versión fijada.")
    leaflet_css = (vendor / "leaflet.css").read_text(encoding="utf-8")
    leaflet_license = (vendor / "leaflet.LICENSE").read_text(encoding="utf-8")
    script_data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        decorate(template, "sandbox", "Tráfico simulado · 5 min")
        .replace('<div id="template-notice"', '<div hidden id="template-notice"')
        .replace("__LEAFLET_CSS__", leaflet_css)
        .replace("__LEAFLET_JS__", leaflet_bytes.decode("utf-8"))
        .replace("__LEAFLET_LICENSE__", leaflet_license)
        .replace("__NETWORK_JS__", network_js)
        .replace("__CHAT_JS__", (frontend / "map_chat.js").read_text(encoding="utf-8"))
        .replace("__ROUTE_DATA__", script_data),
        encoding="utf-8",
    )
    print(f"Ejemplos precargados: {len(demos)}. Puntos con parada candidata: {len(stop_choices)}.")
    print(f"Centros médicos OSM adicionales: {len(medical)}.")
    print("Trazados cargados: " + ", ".join(
        f"{kind}={len(lines)}" for kind, lines in payload["transport_lines"].items()
    ))


if __name__ == "__main__":
    main()
