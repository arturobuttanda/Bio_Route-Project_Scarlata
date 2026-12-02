"""Valida decisiones humanas y vuelve a anclar accesos confirmados a la red."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from hashlib import file_digest
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from tempfile import NamedTemporaryFile
from typing import Literal

import networkx as nx
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pyproj import Transformer
from scipy.spatial import cKDTree

from src.ingestion.access_candidates import AccessCandidateReport


class ReviewDecision(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    record_id: str
    role: Literal["poi", "stop"]
    candidate_walk_node: int
    snap_distance_m: float = Field(ge=0)
    in_largest_component: bool
    status: Literal["pending", "verified", "rejected"]
    reviewer: str = ""
    evidence: str = ""
    selected_for_pilot: bool = False
    access_longitude: float | None = Field(default=None, ge=-180, le=180)
    access_latitude: float | None = Field(default=None, ge=-90, le=90)
    reviewed_at: datetime | None = None

    @model_validator(mode="after")
    def require_verified_evidence(self) -> "ReviewDecision":
        if self.status == "verified":
            if not self.reviewer.strip() or len(self.evidence.strip()) < 8:
                raise ValueError("Un acceso verificado requiere revisor y evidencia documentada.")
            if self.access_longitude is None or self.access_latitude is None:
                raise ValueError("Un acceso verificado requiere coordenadas confirmadas.")
            if self.reviewed_at is None:
                raise ValueError("Un acceso verificado requiere fecha de revisión.")
            if self.reviewed_at.utcoffset() is None:
                raise ValueError("La fecha de revisión debe incluir zona horaria.")
        return self


class ReviewCandidateSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    catalog_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    walk_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_count: int = Field(ge=0)


class AccessReviewFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    generated_at: datetime
    candidate_source: ReviewCandidateSource
    decisions: list[ReviewDecision]


class FinalizedAnchor(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    record_id: str
    role: Literal["poi", "stop"]
    candidate_walk_node: int
    access_longitude: float
    access_latitude: float
    walk_node: int
    access_offset_m: float = Field(ge=0)
    weak_component_id: int = Field(ge=0)
    in_largest_component: bool
    eligible_for_pilot: bool
    reviewer: str
    evidence: str
    reviewed_at: datetime
    snap_within_tolerance: bool


class FinalizedAccessSummary(BaseModel):
    candidate_count: int
    verified_count: int
    rejected_count: int
    pending_count: int
    eligible_for_pilot_count: int
    beyond_tolerance_count: int
    outside_largest_component_count: int
    max_snap_m: float
    metric_crs: str = "EPSG:32614"
    catalog_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decisions_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    walk_graph_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class FinalizedAccessReport(BaseModel):
    summary: FinalizedAccessSummary
    anchors: list[FinalizedAnchor]


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def finalize_access_review(
    candidates_file: Path,
    decisions_file: Path,
    walk_graph_file: Path,
    output_file: Path,
    *,
    max_snap_m: float = 50.0,
    overwrite: bool = False,
) -> FinalizedAccessReport:
    candidates_file, decisions_file, walk_graph_file, output_file = (
        path.resolve()
        for path in (candidates_file, decisions_file, walk_graph_file, output_file)
    )
    if len({candidates_file, decisions_file, walk_graph_file, output_file}) != 4:
        raise ValueError("Cada fuente y salida debe usar un path distinto.")
    if not 0 < max_snap_m <= 400:
        raise ValueError("max_snap_m debe estar en el intervalo (0, 400].")
    for path in (candidates_file, decisions_file, walk_graph_file):
        if not path.is_file():
            raise FileNotFoundError(f"No se encontró el insumo requerido: {path}")
    summary_file = output_file.with_name(f"{output_file.stem}.summary.json")
    if summary_file in {candidates_file, decisions_file, walk_graph_file}:
        raise ValueError("El resumen de salida colisiona con un archivo fuente.")
    if not overwrite and (output_file.exists() or summary_file.exists()):
        raise FileExistsError(f"Ya existe la salida de accesos finalizados: {output_file}")

    candidates = AccessCandidateReport.model_validate_json(
        candidates_file.read_text(encoding="utf-8")
    )
    decisions = AccessReviewFile.model_validate_json(
        decisions_file.read_text(encoding="utf-8")
    )
    if _sha256(walk_graph_file) != candidates.summary.walk_graph_sha256:
        raise ValueError("El GraphML cambió desde que se generaron los candidatos de acceso.")
    if (
        decisions.candidate_source.catalog_sha256 != candidates.summary.catalog_sha256
        or decisions.candidate_source.walk_graph_sha256 != candidates.summary.walk_graph_sha256
        or decisions.candidate_source.candidate_count != len(candidates.candidates)
    ):
        raise ValueError("Las decisiones no corresponden al catálogo/red de este reporte.")
    candidate_by_id = {candidate.record_id: candidate for candidate in candidates.candidates}
    decision_by_id = {decision.record_id: decision for decision in decisions.decisions}
    if (
        len(decision_by_id) != len(decisions.decisions)
        or decision_by_id.keys() != candidate_by_id.keys()
    ):
        raise ValueError("Se requiere exactamente una decisión para cada candidato, sin duplicados.")
    for identifier, decision in decision_by_id.items():
        candidate = candidate_by_id[identifier]
        if (
            decision.role != candidate.role
            or decision.candidate_walk_node != candidate.candidate_walk_node
            or abs(decision.snap_distance_m - candidate.snap_distance_m) > 0.001
            or decision.in_largest_component != candidate.in_largest_component
        ):
            raise ValueError(f"La decisión de {identifier} no coincide con su anclaje de origen.")

    graph = nx.read_graphml(walk_graph_file, node_type=int)
    if not graph or not graph.number_of_edges():
        raise ValueError("La red peatonal está vacía o carece de aristas.")
    nodes = sorted(graph.nodes)
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:32614", always_xy=True)
    projected = []
    for node in nodes:
        attrs = graph.nodes[node]
        if "x_m" in attrs and "y_m" in attrs:
            xy = float(attrs["x_m"]), float(attrs["y_m"])
        else:
            lon, lat = float(attrs["x"]), float(attrs["y"])
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError("La red tiene coordenadas geográficas fuera de rango.")
            xy = transformer.transform(lon, lat)
        if not all(isfinite(value) for value in xy):
            raise ValueError("La red contiene coordenadas métricas inválidas.")
        projected.append(xy)
    tree = cKDTree(projected)
    components = list(
        nx.weakly_connected_components(graph)
        if graph.is_directed()
        else nx.connected_components(graph)
    )
    components.sort(key=lambda component: (-len(component), min(component)))
    component_by_node = {
        node: component_id
        for component_id, component in enumerate(components)
        for node in component
    }
    anchors = []
    for decision in decisions.decisions:
        if decision.status != "verified":
            continue
        x, y = transformer.transform(decision.access_longitude, decision.access_latitude)
        distance, index = tree.query((x, y))
        ties = tree.query_ball_point((x, y), float(distance) + 1e-9)
        node = nodes[min(ties, key=lambda i: nodes[i])]
        component_id = component_by_node[node]
        within_tolerance = isfinite(float(distance)) and float(distance) <= max_snap_m
        in_largest = component_id == 0
        anchors.append(
            FinalizedAnchor(
                record_id=decision.record_id,
                role=decision.role,
                candidate_walk_node=decision.candidate_walk_node,
                access_longitude=decision.access_longitude,
                access_latitude=decision.access_latitude,
                walk_node=node,
                access_offset_m=round(float(distance), 3),
                weak_component_id=component_id,
                in_largest_component=in_largest,
                eligible_for_pilot=within_tolerance and in_largest,
                reviewer=decision.reviewer,
                evidence=decision.evidence,
                reviewed_at=decision.reviewed_at,
                snap_within_tolerance=within_tolerance,
            )
        )
    verified = len(anchors)
    report = FinalizedAccessReport(
        summary=FinalizedAccessSummary(
            candidate_count=len(candidates.candidates),
            verified_count=verified,
            rejected_count=sum(d.status == "rejected" for d in decisions.decisions),
            pending_count=sum(d.status == "pending" for d in decisions.decisions),
            eligible_for_pilot_count=sum(anchor.eligible_for_pilot for anchor in anchors),
            beyond_tolerance_count=sum(not anchor.snap_within_tolerance for anchor in anchors),
            outside_largest_component_count=sum(
                not anchor.in_largest_component for anchor in anchors
            ),
            max_snap_m=max_snap_m,
            catalog_sha256=candidates.summary.catalog_sha256,
            candidates_sha256=_sha256(candidates_file),
            decisions_sha256=_sha256(decisions_file),
            walk_graph_sha256=_sha256(walk_graph_file),
        ),
        anchors=anchors,
    )
    _write_atomic(output_file, report.model_dump_json(indent=2))
    _write_atomic(summary_file, report.summary.model_dump_json(indent=2))
    return report


def _write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as stream:
        stream.write(content)
        temporary = Path(stream.name)
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--candidates", type=Path, default=Path("data/processed/access_candidates.json")
    )
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument(
        "--walk", type=Path, default=Path("data/processed/peatonal.graphml")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("data/processed/accesses_reviewed.json")
    )
    parser.add_argument("--max-snap-m", type=float, default=50.0)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    report = finalize_access_review(
        args.candidates,
        args.decisions,
        args.walk,
        args.output,
        max_snap_m=args.max_snap_m,
        overwrite=args.overwrite,
    )
    print(json.dumps(report.summary.model_dump(), ensure_ascii=False))


if __name__ == "__main__":
    main()
