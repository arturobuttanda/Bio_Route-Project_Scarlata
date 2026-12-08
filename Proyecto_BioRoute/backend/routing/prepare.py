"""Ancla accesos revisados a nodos peatonales en UTM 14N."""

import argparse
from hashlib import file_digest
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile

import networkx as nx
from pydantic import BaseModel, ConfigDict, Field
from pyproj import Transformer
from scipy.spatial import cKDTree

from backend.models.schemas import EdgeRef
from backend.routing.pilot import POI, PilotConfig, PilotOptions, Stop
from backend.sources.catalog import CatalogEntry
from backend.sources.finalize_access_review import FinalizedAccessReport


class ReviewedPOI(CatalogEntry):
    zone: str
    weight: float = Field(gt=0)


class ReviewedStop(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    stop_id: str
    arrival: EdgeRef
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    access_verified: bool


class PilotDraft(PilotOptions):
    pois: tuple[ReviewedPOI, ...] = Field(min_length=1)
    stops: tuple[ReviewedStop, ...] = Field(min_length=1)
    max_snap_m: float = Field(default=50.0, gt=0, le=400)


def prepare_config(
    walk: nx.Graph,
    draft: PilotDraft,
    reviewed_accesses: FinalizedAccessReport,
    *,
    access_review_sha256: str,
) -> PilotConfig:
    """Construye config solo con accesos documentados y reanclados a la red vigente."""
    nodes = sorted(walk.nodes)
    if not nodes:
        raise ValueError("La red peatonal está vacía.")
    transform = Transformer.from_crs("EPSG:4326", "EPSG:32614", always_xy=True)
    geographic = [(float(walk.nodes[n]["x"]), float(walk.nodes[n]["y"])) for n in nodes]
    if any(not (-180 <= lon <= 180 and -90 <= lat <= 90) for lon, lat in geographic):
        raise ValueError("Los nodos peatonales requieren x/y en EPSG:4326.")
    lon, lat = zip(*geographic, strict=True)
    x, y = transform.transform(list(lon), list(lat))
    tree = cKDTree(list(zip(x, y, strict=True)))
    errors: list[str] = []

    def anchor(identifier: str, lon: float, lat: float, verified: bool) -> dict[str, int | float]:
        if not verified:
            errors.append(f"{identifier}: acceso pendiente de revisión")
        position = transform.transform(lon, lat)
        distance, index = tree.query(position)
        if isfinite(distance):
            index = min(tree.query_ball_point(position, float(distance) + 1e-9))
        if not isfinite(distance) or distance > draft.max_snap_m:
            errors.append(
                f"{identifier}: anclaje a {distance:.1f} m (límite {draft.max_snap_m:g} m)"
            )
        return {"walk_node": nodes[index], "access_offset_m": float(distance)}

    finalized_by_id = {item.record_id: item for item in reviewed_accesses.anchors}
    errors.extend(
        [
            f"{item.poi_id}: falta revisión elegible del acceso"
            for item in draft.pois
            if item.poi_id not in finalized_by_id
            or finalized_by_id[item.poi_id].role != "poi"
            or not finalized_by_id[item.poi_id].eligible_for_pilot
        ]
    )
    errors.extend(
        [
            f"{item.stop_id}: falta revisión elegible del acceso"
            for item in draft.stops
            if item.stop_id not in finalized_by_id
            or finalized_by_id[item.stop_id].role != "stop"
            or not finalized_by_id[item.stop_id].eligible_for_pilot
        ]
    )
    if errors:
        raise ValueError("Accesos rechazados:\n" + "\n".join(errors))

    poi_anchors: list[tuple[ReviewedPOI, dict[str, int | float]]] = []
    for item in draft.pois:
        poi_anchors.append(
            (
                item,
                anchor(
                    item.poi_id,
                    finalized_by_id[item.poi_id].access_longitude,
                    finalized_by_id[item.poi_id].access_latitude,
                    item.access_verified,
                ),
            )
        )
    stop_anchors: list[tuple[ReviewedStop, dict[str, int | float]]] = []
    for item in draft.stops:
        stop_anchors.append(
            (
                item,
                anchor(
                    item.stop_id,
                    finalized_by_id[item.stop_id].access_longitude,
                    finalized_by_id[item.stop_id].access_latitude,
                    item.access_verified,
                ),
            )
        )
    if errors:
        raise ValueError("Accesos rechazados:\n" + "\n".join(errors))
    pois = tuple(
        POI(
            **item.model_dump(exclude={"longitude", "latitude", "access_verified"}),
            **anchored,
        )
        for item, anchored in poi_anchors
    )
    stops = tuple(
        Stop(stop_id=item.stop_id, arrival=item.arrival, **anchored)
        for item, anchored in stop_anchors
    )
    options = draft.model_dump(exclude={"pois", "stops", "max_snap_m"})
    options["access_review_sha256"] = access_review_sha256
    return PilotConfig(**options, pois=pois, stops=stops)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--walk", required=True, type=Path)
    parser.add_argument("--draft", required=True, type=Path)
    parser.add_argument("--reviewed-accesses", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if args.output.resolve() in {
        args.walk.resolve(),
        args.draft.resolve(),
        args.reviewed_accesses.resolve(),
    }:
        parser.error("La salida debe ser distinta de los insumos.")
    if args.output.exists() and not args.overwrite:
        parser.error("La configuración ya existe; usa --overwrite para reemplazarla.")
    draft = PilotDraft.model_validate_json(args.draft.read_text(encoding="utf-8"))
    reviewed_accesses = FinalizedAccessReport.model_validate_json(
        args.reviewed_accesses.read_text(encoding="utf-8")
    )
    with args.walk.open("rb") as stream:
        walk_sha256 = file_digest(stream, "sha256").hexdigest()
    if walk_sha256 != reviewed_accesses.summary.walk_graph_sha256:
        parser.error("La red peatonal no coincide con el manifiesto de accesos revisados.")
    with args.reviewed_accesses.open("rb") as stream:
        access_review_sha256 = file_digest(stream, "sha256").hexdigest()
    config = prepare_config(
        nx.read_graphml(args.walk, node_type=int),
        draft,
        reviewed_accesses,
        access_review_sha256=access_review_sha256,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=args.output.parent,
        prefix=f".{args.output.name}.", delete=False
    ) as temporary:
        temporary.write(config.model_dump_json(indent=2))
        temporary_path = Path(temporary.name)
    temporary_path.replace(args.output)


if __name__ == "__main__":
    main()
