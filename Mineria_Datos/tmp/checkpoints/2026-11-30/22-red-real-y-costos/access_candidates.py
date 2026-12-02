"""Genera candidatos de anclaje catálogo→red, siempre pendientes de revisión física."""

from __future__ import annotations

import argparse
import json
from hashlib import file_digest
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

import duckdb
import networkx as nx
from pydantic import BaseModel, ConfigDict, Field
from pyproj import Transformer
from scipy.spatial import cKDTree


class AccessCandidate(BaseModel):
    """Anclaje espacial sugerido; no representa acceso verificado en campo."""

    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    record_id: str
    role: Literal["poi", "stop"]
    name: str
    kind: str
    source: str
    source_sha256: str
    weight: float = Field(ge=0)
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    candidate_walk_node: int
    weak_component_id: int = Field(ge=0)
    weak_component_nodes: int = Field(ge=1)
    in_largest_component: bool
    snap_distance_m: float = Field(ge=0)
    within_tolerance: bool
    access_verified: Literal[False] = False
    review_status: Literal["pending_field_review", "outside_snap_tolerance"]


class AccessCandidateSummary(BaseModel):
    """Conteos y procedencia compactos para auditar la generación de candidatos."""

    candidate_count: int = Field(ge=0)
    weak_component_count: int = Field(ge=1)
    largest_component_nodes: int = Field(ge=1)
    poi_count: int = Field(ge=0)
    stop_count: int = Field(ge=0)
    within_tolerance_count: int = Field(ge=0)
    outside_tolerance_count: int = Field(ge=0)
    candidates_in_largest_component: int = Field(ge=0)
    max_snap_m: float = Field(gt=0, le=400)
    metric_crs: str = "EPSG:32614"
    catalog_sha256: str
    walk_graph_sha256: str
    access_verified_count: Literal[0] = 0


class AccessCandidateReport(BaseModel):
    summary: AccessCandidateSummary
    candidates: list[AccessCandidate]


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _catalog_rows(
    database: Path,
) -> list[tuple[str, str, str, str, str, str, float, float, float, str]]:
    if not database.is_file():
        raise FileNotFoundError(f"No se encontró la base del catálogo: {database}")
    rows: list[tuple[str, str, str, str, str, str, float, float, float, str]] = []
    with duckdb.connect(str(database), read_only=True) as connection:
        for table, role in (("dim_poi", "poi"), ("dim_stop_candidate", "stop")):
            try:
                result = connection.execute(
                    f"""SELECT record_id, name, kind, source, source_sha256,
                               weight, longitude, latitude
                        FROM {table} ORDER BY record_id"""
                ).fetchall()
            except duckdb.CatalogException as err:
                raise ValueError(f"La base no contiene la tabla requerida {table}.") from err
            rows.extend(
                (
                    str(record_id),
                    role,
                    str(name or ""),
                    str(kind or ""),
                    str(source or ""),
                    str(source_sha256 or ""),
                    float(weight or 0),
                    float(longitude),
                    float(latitude),
                    table,
                )
                for record_id, name, kind, source, source_sha256, weight, longitude, latitude in result
            )
    return rows


def generate_access_candidates(
    catalog_database: Path,
    walk_graph_path: Path,
    output: Path,
    *,
    max_snap_m: float = 50.0,
    overwrite: bool = False,
) -> AccessCandidateReport:
    """Ancla puntos a nodos por proximidad en UTM 14N y los deja sin verificar."""
    catalog_database = catalog_database.resolve()
    walk_graph_path = walk_graph_path.resolve()
    output = output.resolve()
    summary_path = output.with_name(f"{output.stem}.summary.json")
    if output in {catalog_database, walk_graph_path} or summary_path in {
        catalog_database,
        walk_graph_path,
    }:
        raise ValueError("Las salidas deben ser distintas del catálogo y del grafo fuente.")
    if not 0 < max_snap_m <= 400:
        raise ValueError("max_snap_m debe estar en el intervalo (0, 400].")
    if not catalog_database.is_file() or not walk_graph_path.is_file():
        raise FileNotFoundError("Se requieren la base del catálogo y el GraphML peatonal.")
    if not overwrite and (output.exists() or summary_path.exists()):
        raise FileExistsError(f"Ya existe el informe de candidatos: {output}")

    graph = nx.read_graphml(walk_graph_path, node_type=int)
    if not graph or not graph.number_of_edges():
        raise ValueError("El GraphML no contiene una red peatonal con aristas.")
    node_ids = sorted(int(node) for node in graph.nodes)
    components = list(
        nx.weakly_connected_components(graph)
        if graph.is_directed()
        else nx.connected_components(graph)
    )
    components.sort(key=lambda component: (-len(component), min(component)))
    component_id_by_node: dict[int, int] = {}
    component_sizes: dict[int, int] = {}
    for component_id, component in enumerate(components):
        component_sizes[component_id] = len(component)
        component_id_by_node.update({int(node_id): component_id for node_id in component})
    largest_component_id = 0
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:32614", always_xy=True)
    projected_nodes: list[tuple[float, float]] = []
    for node_id in node_ids:
        attrs = graph.nodes[node_id]
        if "x_m" in attrs and "y_m" in attrs:
            projected_nodes.append((float(attrs["x_m"]), float(attrs["y_m"])))
        else:
            lon, lat = float(attrs["x"]), float(attrs["y"])
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError(f"Coordenadas WGS84 inválidas en el nodo {node_id}.")
            projected_nodes.append(transformer.transform(lon, lat))

    tree = cKDTree(projected_nodes)
    candidates: list[AccessCandidate] = []
    for (
        record_id,
        role,
        name,
        kind,
        source,
        source_sha256,
        weight,
        lon,
        lat,
        _table,
    ) in _catalog_rows(
        catalog_database
    ):
        x, y = transformer.transform(lon, lat)
        distance, _ = tree.query((x, y))
        tie_indices = tree.query_ball_point((x, y), float(distance) + 1e-9)
        nearest = min(tie_indices, key=lambda candidate_index: node_ids[candidate_index])
        distance_m = float(distance)
        candidate_node = node_ids[nearest]
        component_id = component_id_by_node[candidate_node]
        within_tolerance = distance_m <= max_snap_m
        candidates.append(
            AccessCandidate(
                record_id=record_id,
                role=role,
                name=name,
                kind=kind,
                source=source,
                source_sha256=source_sha256,
                weight=weight,
                longitude=lon,
                latitude=lat,
                candidate_walk_node=candidate_node,
                weak_component_id=component_id,
                weak_component_nodes=component_sizes[component_id],
                in_largest_component=component_id == largest_component_id,
                snap_distance_m=round(distance_m, 3),
                within_tolerance=within_tolerance,
                review_status=(
                    "pending_field_review" if within_tolerance else "outside_snap_tolerance"
                ),
            )
        )

    within = sum(candidate.within_tolerance for candidate in candidates)
    summary = AccessCandidateSummary(
        candidate_count=len(candidates),
        weak_component_count=len(components),
        largest_component_nodes=component_sizes[largest_component_id],
        poi_count=sum(candidate.role == "poi" for candidate in candidates),
        stop_count=sum(candidate.role == "stop" for candidate in candidates),
        within_tolerance_count=within,
        outside_tolerance_count=len(candidates) - within,
        candidates_in_largest_component=sum(
            candidate.in_largest_component for candidate in candidates
        ),
        max_snap_m=max_snap_m,
        catalog_sha256=_sha256(catalog_database),
        walk_graph_sha256=_sha256(walk_graph_path),
    )
    report = AccessCandidateReport(summary=summary, candidates=candidates)
    output.parent.mkdir(parents=True, exist_ok=True)
    _write_json_atomic(output, report.model_dump_json(indent=2))
    _write_json_atomic(summary_path, summary.model_dump_json(indent=2))
    return report


def _write_json_atomic(path: Path, contents: str) -> None:
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as temporary:
        temporary.write(contents)
        temporary_path = Path(temporary.name)
    temporary_path.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path("data/processed/bj_catalog.duckdb"))
    parser.add_argument("--walk", type=Path, default=Path("data/processed/peatonal.graphml"))
    parser.add_argument(
        "--output", type=Path, default=Path("data/processed/access_candidates.json")
    )
    parser.add_argument("--max-snap-m", type=float, default=50.0)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    report = generate_access_candidates(
        args.catalog,
        args.walk,
        args.output,
        max_snap_m=args.max_snap_m,
        overwrite=args.overwrite,
    )
    print(json.dumps(report.summary.model_dump(), ensure_ascii=False))


if __name__ == "__main__":
    main()
