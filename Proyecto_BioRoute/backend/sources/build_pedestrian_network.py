"""Ejecuta en orden el recorte geográfico y el filtro de red peatonal OSM."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from backend.sources.extract_benito_juarez_pbf import ExtractSummary, extract_pbf
from backend.sources.pedestrian import PedestrianSummary, import_pedestrian_pbf
from backend.sources.pedestrian_costs import PedestrianCostConfig


class PedestrianEtlSummary(BaseModel):
    """Manifiesto compacto del flujo completo PBF nacional → red caminable."""

    status: Literal["complete"] = "complete"
    extraction: ExtractSummary
    network: PedestrianSummary


def build_pedestrian_network(
    source: Path,
    boundary: Path,
    regional_pbf: Path,
    graphml: Path,
    *,
    buffer_m: float = 500.0,
    overwrite: bool = False,
    use_existing_regional: bool = False,
    cost_config: PedestrianCostConfig = PedestrianCostConfig(),
) -> PedestrianEtlSummary:
    """Recorta el PBF nacional y genera el grafo peatonal conservando trazabilidad."""
    source = source.resolve()
    regional_pbf = regional_pbf.resolve()
    graphml = graphml.resolve()
    summary_path = graphml.with_name(f"{graphml.stem}.etl.summary.json")
    if len({source, regional_pbf, graphml}) != 3:
        raise ValueError("Los paths del PBF fuente, PBF regional y GraphML deben ser distintos.")
    generated_paths = [graphml, graphml.with_suffix(".summary.json"), summary_path]
    if not use_existing_regional:
        generated_paths.extend([regional_pbf, regional_pbf.with_suffix(".summary.json")])
    existing = [path for path in generated_paths if path.exists()]
    if existing and not overwrite:
        raise FileExistsError(
            "Ya existen salidas del ETL; usa --overwrite para reemplazarlas: "
            + ", ".join(str(path) for path in existing)
        )

    if use_existing_regional:
        extraction_summary_path = regional_pbf.with_suffix(".summary.json")
        if not regional_pbf.is_file() or not extraction_summary_path.is_file():
            raise FileNotFoundError(
                "Para reanudar se requieren el PBF regional y su resumen de extracción."
            )
        extraction = ExtractSummary.model_validate_json(
            extraction_summary_path.read_text(encoding="utf-8")
        )
        if (
            extraction.output_file != regional_pbf.name
            or extraction.boundary_file != boundary.name
            or extraction.buffer_m != buffer_m
        ):
            raise ValueError("El PBF regional existente no coincide con límite o buffer solicitados.")
    else:
        extraction = extract_pbf(
            source,
            boundary,
            regional_pbf,
            buffer_m=buffer_m,
            overwrite=overwrite,
        )
    network = import_pedestrian_pbf(
        regional_pbf,
        graphml,
        buffer_m=buffer_m,
        overwrite=overwrite,
        cost_config=cost_config,
    )
    if network.extract_sha256 != extraction.output_sha256:
        raise RuntimeError("El PBF regional cambió entre recorte y filtrado; repite el ETL.")
    summary = PedestrianEtlSummary(extraction=extraction, network=network)
    temporary_summary = summary_path.with_name(f".{summary_path.name}.tmp")
    temporary_summary.write_text(summary.model_dump_json(indent=2), encoding="utf-8")
    temporary_summary.replace(summary_path)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("data/raw/mexico-261130.osm.pbf"))
    parser.add_argument("--boundary", type=Path, default=Path("data/processed/bj_boundary.gpkg"))
    parser.add_argument(
        "--regional-pbf",
        type=Path,
        default=Path("data/processed/benito_juarez_500m.osm.pbf"),
    )
    parser.add_argument("--output", type=Path, default=Path("data/processed/peatonal.graphml"))
    parser.add_argument("--buffer-m", type=float, default=500.0)
    parser.add_argument(
        "--walking-speed-mps", type=float, default=PedestrianCostConfig().walking_speed_mps
    )
    parser.add_argument(
        "--night-unlit-multiplier",
        type=float,
        default=PedestrianCostConfig().unlit_night_multiplier,
    )
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument(
        "--use-existing-regional",
        action="store_true",
        help="Reanuda el filtrado desde el PBF regional y su resumen existentes.",
    )
    args = parser.parse_args()
    if args.buffer_m < 0:
        parser.error("--buffer-m debe ser mayor o igual que cero.")
    try:
        cost_config = PedestrianCostConfig(
            walking_speed_mps=args.walking_speed_mps,
            unlit_night_multiplier=args.night_unlit_multiplier,
        )
    except ValueError as err:
        parser.error(str(err))
    summary = build_pedestrian_network(
        args.source,
        args.boundary,
        args.regional_pbf,
        args.output,
        buffer_m=args.buffer_m,
        overwrite=args.overwrite,
        use_existing_regional=args.use_existing_regional,
        cost_config=cost_config,
    )
    print(json.dumps(summary.model_dump(), ensure_ascii=False))


if __name__ == "__main__":
    main()
