"""Normaliza candidatos DENUE y GTFS para revisión y anclaje manual."""

import argparse
import csv
from collections import Counter
from hashlib import file_digest
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CatalogEntry(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    poi_id: str
    name: str
    kind: Literal["hospital", "escuela", "metro", "metrobus"]
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    source: str
    access_verified: bool = False


class CatalogAudit(BaseModel):
    source: str
    dataset: str
    input_sha256: str
    input_bytes: int
    bounds: tuple[float, float, float, float]
    input_rows: int
    accepted_rows: int
    excluded_by_reason: dict[str, int]


class Catalog(BaseModel):
    entries: list[CatalogEntry]
    audit: CatalogAudit | None = None


def read_catalog(
    path: Path,
    dataset: Literal["denue", "metro", "metrobus"],
    source: str,
    bounds: tuple[float, float, float, float],
    encoding: str = "utf-8-sig",
) -> Catalog:
    """Filtra por ventana geográfica. Cada entrada requiere revisión antes del piloto."""
    west, south, east, north = bounds
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("Ventana geográfica inválida. Usa oeste, sur, este y norte.")
    entries: dict[str, CatalogEntry] = {}
    exclusions: Counter[str] = Counter()
    input_rows = 0
    denue = dataset == "denue"
    id_col, name_col, lon_col, lat_col = (
        ("id", "nom_estab", "longitud", "latitud")
        if denue
        else ("stop_id", "stop_name", "stop_lon", "stop_lat")
    )
    required = {id_col, name_col, lon_col, lat_col}
    if denue:
        required.add("codigo_act")
    with path.open(encoding=encoding, newline="") as stream:
        reader = csv.DictReader(stream)
        if missing := required.difference(reader.fieldnames or ()):
            raise ValueError(f"Faltan columnas requeridas: {', '.join(sorted(missing))}")
        for row in reader:
            input_rows += 1
            if denue:
                code = (row["codigo_act"] or "").strip()
                if code.startswith("622"):
                    kind = "hospital"
                elif code.startswith("611"):
                    kind = "escuela"
                else:
                    exclusions["actividad_fuera_de_alcance" if code else "actividad_ausente"] += 1
                    continue
            else:
                kind = dataset
            if not (row[lon_col] or "").strip() or not (row[lat_col] or "").strip():
                exclusions["coordenadas_ausentes"] += 1
                continue
            lon, lat = float(row[lon_col]), float(row[lat_col])
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                exclusions["coordenadas_invalidas"] += 1
                continue
            if not (west <= lon <= east and south <= lat <= north):
                exclusions["fuera_de_ventana"] += 1
                continue
            identifier = (row[id_col] or "").strip()
            name = (row[name_col] or "").strip()
            if not identifier or not name:
                raise ValueError(f"Identificador o nombre vacío en fila {reader.line_num}.")
            uid = f"{dataset}:{identifier}"
            item = CatalogEntry(
                poi_id=uid,
                name=name,
                kind=kind,
                longitude=lon,
                latitude=lat,
                source=source,
            )
            if uid in entries and entries[uid] != item:
                raise ValueError(f"Identificador duplicado con datos conflictivos: {uid}")
            if uid in entries:
                exclusions["duplicado_exacto"] += 1
            entries[uid] = item
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    return Catalog(
        entries=sorted(entries.values(), key=lambda entry: entry.poi_id),
        audit=CatalogAudit(
            source=source,
            dataset=dataset,
            input_sha256=digest,
            input_bytes=path.stat().st_size,
            bounds=bounds,
            input_rows=input_rows,
            accepted_rows=len(entries),
            excluded_by_reason=dict(exclusions),
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=("denue", "metro", "metrobus"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", required=True, help="URL y versión de la fuente.")
    parser.add_argument(
        "--bounds", nargs=4, type=float, required=True, metavar=("W", "S", "E", "N")
    )
    parser.add_argument("--encoding", default="utf-8-sig")
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("El origen y la salida deben ser archivos distintos.")
    catalog = read_catalog(args.input, args.dataset, args.source, tuple(args.bounds), args.encoding)
    args.output.write_text(catalog.model_dump_json(indent=2), encoding="utf-8")
    print(f"{len(catalog.entries)} candidatos para revisión.")


if __name__ == "__main__":
    main()
