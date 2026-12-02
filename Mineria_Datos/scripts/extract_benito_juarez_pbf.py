"""Recorta un PBF de OSM al límite oficial de BJ con buffer métrico de 500 m."""

from __future__ import annotations

import argparse
import json
import math
import tempfile
from hashlib import file_digest
from pathlib import Path

import geopandas as gpd
from pydantic import BaseModel, Field
from shapely.geometry.base import BaseGeometry


class ExtractSummary(BaseModel):
    """Metadatos compactos del recorte, sin geometrías ni registros OSM."""

    source_file: str
    source_size_bytes: int = Field(ge=1)
    source_sha256: str
    output_file: str
    output_size_bytes: int = Field(ge=1)
    output_sha256: str
    boundary_file: str
    boundary_features: int = Field(ge=1)
    buffer_m: float = Field(ge=0)
    metric_crs: str = "EPSG:32614"
    polygon_crs: str = "EPSG:4326"
    strategy: str = "complete_ways"
    tool: str = "Pyrosm OSM.to_pbf"


def _buffered_boundary_geometry(
    boundary_path: Path, buffer_m: float
) -> tuple[BaseGeometry, int]:
    """Carga el límite oficial, aplica el buffer en UTM 14N y devuelve WGS84."""
    if not boundary_path.is_file():
        raise FileNotFoundError(f"No se encontró el límite oficial: {boundary_path}")

    boundary = gpd.read_file(boundary_path)
    if boundary.empty or boundary.crs is None:
        raise ValueError("El límite debe contener al menos una geometría y declarar su CRS.")
    if boundary.geometry.is_empty.any() or not boundary.geometry.is_valid.all():
        raise ValueError("El límite oficial contiene geometrías vacías o inválidas.")

    official = boundary.to_crs("EPSG:32614").geometry.union_all()
    buffered = official.buffer(buffer_m)
    if buffered.is_empty or not buffered.is_valid:
        raise ValueError("El polígono resultante del buffer no es válido.")

    geographic = gpd.GeoSeries([buffered], crs="EPSG:32614").to_crs("EPSG:4326").iloc[0]
    return geographic, len(boundary)


def extract_pbf(
    source: Path,
    boundary_path: Path,
    output: Path,
    *,
    buffer_m: float = 500.0,
    overwrite: bool = False,
) -> ExtractSummary:
    """Genera un PBF regional de vías completas recortado al polígono oficial."""
    source = source.resolve()
    boundary_path = boundary_path.resolve()
    output = output.resolve()
    summary_path = output.with_suffix(".summary.json")

    if output.suffix.lower() != ".pbf":
        raise ValueError("La salida del recorte debe usar extensión .pbf.")
    if output in {source, boundary_path} or summary_path in {source, boundary_path}:
        raise ValueError("Las salidas deben ser distintas del PBF fuente y del límite oficial.")
    if not math.isfinite(buffer_m) or buffer_m < 0:
        raise ValueError("buffer_m debe ser un número finito mayor o igual que cero.")
    if source.suffix.lower() != ".pbf" or source.name.lower().endswith(".opdownload"):
        raise ValueError("La entrada debe ser una descarga PBF completa, no un archivo temporal.")
    if not source.is_file() or source.stat().st_size == 0:
        raise FileNotFoundError(f"No existe un PBF completo en {source}")
    existing_outputs = [path for path in (output, summary_path) if path.exists()]
    if existing_outputs and not overwrite:
        raise FileExistsError(
            "Ya existen salidas del recorte; usa --overwrite para reemplazarlas: "
            + ", ".join(str(path) for path in existing_outputs)
        )
    try:
        from pyrosm import OSM
    except ImportError as err:
        raise RuntimeError(
            'El recorte PBF requiere Pyrosm. Instálalo con el Python local: uv pip install '
            '--break-system-packages --python .pilot-python/cpython-3.11.17-windows-x86_64-none/python.exe '
            '-e ".[pbf]"'
        ) from err

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bj_osm_extract_", dir=output.parent) as temp_name:
        temp_dir = Path(temp_name)
        extracted_path = temp_dir / "benito_juarez_500m.osm.pbf"
        polygon, feature_count = _buffered_boundary_geometry(boundary_path, buffer_m)
        osm = OSM(
            filepath=str(source),
            bounding_box=polygon,
            keep_metadata=False,
            engine="out_of_core",
            workers=1,
        )
        osm.to_pbf(str(extracted_path), keep_relations=True, workers=1)
        if not extracted_path.is_file() or extracted_path.stat().st_size == 0:
            raise RuntimeError("Pyrosm terminó sin producir un PBF regional válido.")
        extracted_size = extracted_path.stat().st_size
        extracted_path.replace(output)

    summary = ExtractSummary(
        source_file=source.name,
        source_size_bytes=source.stat().st_size,
        source_sha256=_sha256(source),
        output_file=output.name,
        output_size_bytes=extracted_size,
        output_sha256=_sha256(output),
        boundary_file=boundary_path.name,
        boundary_features=feature_count,
        buffer_m=buffer_m,
    )
    _write_json_atomic(summary_path, summary.model_dump_json(indent=2))
    return summary


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _write_json_atomic(path: Path, contents: str) -> None:
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as temporary:
        temporary.write(contents)
        temporary_path = Path(temporary.name)
    temporary_path.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("data/raw/mexico-261130.osm.pbf"))
    parser.add_argument("--boundary", type=Path, default=Path("data/processed/bj_boundary.gpkg"))
    parser.add_argument(
        "--output", type=Path, default=Path("data/processed/benito_juarez_500m.osm.pbf")
    )
    parser.add_argument("--buffer-m", type=float, default=500.0)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if args.buffer_m < 0:
        parser.error("--buffer-m debe ser mayor o igual que cero.")
    summary = extract_pbf(
        args.source,
        args.boundary,
        args.output,
        buffer_m=args.buffer_m,
        overwrite=args.overwrite,
    )
    print(json.dumps(summary.model_dump(), ensure_ascii=False))


if __name__ == "__main__":
    main()
