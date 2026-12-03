"""ETL ciego de POI y candidatos de transporte desde recursos abiertos CDMX."""

import argparse
import hashlib
import json
import unicodedata
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Literal

import duckdb
import geopandas as gpd
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import Point
from shapely.ops import unary_union

CRS_GEO = "EPSG:4326"
CRS_METRIC = "EPSG:32614"
BOUNDARY_URL = "https://datos.cdmx.gob.mx/dataset/alcaldias/resource/8648431b-4f34-4f1a-a4b1-19142f944300"


class SourceSpec(BaseModel):
    model_config = ConfigDict(frozen=True)
    key: str
    path: Path
    source_url: str
    license: str = "CC-BY-4.0-ESP"
    updated: str
    role: Literal["boundary", "poi", "stop"]
    kind: str | None = None
    buffer_m: float = Field(default=0, ge=0, le=500)


class CatalogRow(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    record_id: str
    name: str
    kind: str
    source: str
    source_sha256: str
    weight: float = Field(default=1, ge=0)
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    x_utm_m: float
    y_utm_m: float
    access_verified: bool = False


class CatalogAudit(BaseModel):
    sources: list[dict[str, Any]]
    boundary_source: str
    boundary_matches: int
    boundary_crs: str
    metric_crs: str = CRS_METRIC
    poi_count: int
    stop_candidate_count: int
    invalid_geometry: int
    nonpoint_features_excluded: int
    outside_service_area: int
    warnings: list[str]


SOURCES = (
    SourceSpec(
        key="hospitals",
        path=Path("data/raw/hospitales_cdmx.csv"),
        source_url="https://datos.cdmx.gob.mx/dataset/f435a959-7727-4e07-8264-480ed39f713c/resource/53921c50-92f5-4585-ba5b-305727244b53/download/53921c50-92f5-4585-ba5b-305727244b53.csv",
        updated="2026-08-28",
        role="poi",
        kind="hospital",
    ),
    SourceSpec(
        key="public_schools",
        path=Path("data/raw/escuelas_publicas_cdmx.zip"),
        source_url="https://datos.cdmx.gob.mx/dataset/f4be0114-49fd-4a4a-84ab-3d12b54d9435/resource/36f5678b-1b48-43c3-bd09-8ec7751aad12/download/36f5678b-1b48-43c3-bd09-8ec7751aad12.zip",
        updated="2026-09-01",
        role="poi",
        kind="escuela_publica",
    ),
    SourceSpec(
        key="private_schools",
        path=Path("data/raw/escuelas_privadas_cdmx.zip"),
        source_url="https://datos.cdmx.gob.mx/dataset/6ab735f4-a764-449b-8e1e-f527f7fd304d/resource/f43e9251-e060-427d-a8ba-ca04008aee7d/download/f43e9251-e060-427d-a8ba-ca04008aee7d.zip",
        updated="2026-09-01",
        role="poi",
        kind="escuela_privada",
    ),
    SourceSpec(
        key="metro_stations",
        path=Path("data/raw/metro_estaciones_lineas.zip"),
        source_url="https://datos.cdmx.gob.mx/dataset/1b014317-ddb1-46c7-ac79-7330c652abe3/resource/288b10dd-4f21-4338-b1ed-239487820512/download/288b10dd-4f21-4338-b1ed-239487820512.zip",
        updated="2021-10-19",
        role="stop",
        kind="metro",
        buffer_m=500,
    ),
    SourceSpec(
        key="metrobus_stations",
        path=Path("data/raw/metrobus_estaciones_lineas.zip"),
        source_url="https://datos.cdmx.gob.mx/dataset/63a08f93-e959-430f-8dc4-bf07182401e6/resource/66cd5773-d83f-4a80-8c15-8ab34851e046/download/66cd5773-d83f-4a80-8c15-8ab34851e046.zip",
        updated="2024-02-08",
        role="stop",
        kind="metrobus",
        buffer_m=500,
    ),
)

BOUNDARY = SourceSpec(
    key="alcaldias",
    path=Path("data/raw/alcaldias_marco_2020.zip"),
    source_url=BOUNDARY_URL,
    updated="2023-02-20",
    role="boundary",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _key(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in normalized if c.isalnum())


def _text(value: Any, fallback: str) -> str:
    if value is None or pd.isna(value):
        return fallback
    value = str(value).strip()
    return value or fallback


def _extract(source: Path, target: Path) -> list[Path]:
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as archive:
        root = target.resolve()
        for member in archive.infolist():
            path = (target / member.filename).resolve()
            if root not in path.parents and path != root:
                raise ValueError(f"Miembro ZIP fuera del directorio esperado: {member.filename}")
        archive.extractall(target)
    return sorted(target.rglob("*.shp"))


def _read_boundary(path: Path, temp: Path) -> tuple[gpd.GeoDataFrame, Any, str, int]:
    shapefiles = _extract(path, temp)
    if not shapefiles:
        raise ValueError("El ZIP de alcaldías no contiene shapefile.")
    frames = [gpd.read_file(file) for file in shapefiles]
    frame = pd.concat(frames, ignore_index=True)
    boundary = gpd.GeoDataFrame(frame, geometry="geometry", crs=frames[0].crs)
    if boundary.crs is None:
        raise ValueError("El límite oficial carece de CRS; no se asumirá EPSG.")
    canonical = {_key(str(column)): str(column) for column in boundary.columns if column != "geometry"}
    name_column = next(
        (canonical[name] for name in ("nomgeo", "nombre", "alcaldia", "municipio", "name") if name in canonical),
        None,
    )
    code_column = next(
        (canonical[name] for name in ("cvegeo", "cvemun", "clave", "cve_mun") if name in canonical),
        None,
    )
    if name_column:
        matches = boundary[name_column].map(lambda value: _key(str(value)) == "benitojuarez")
    elif code_column:
        matches = boundary[code_column].map(lambda value: str(value).strip().zfill(5).endswith("014"))
    else:
        raise ValueError("No se reconoce campo nominal/código en la capa de límites.")
    selected = boundary.loc[matches].copy()
    if len(selected) != 1:
        raise ValueError("El filtro del límite de Benito Juárez no devolvió exactamente un polígono.")
    source_crs = str(boundary.crs)
    metric = selected.to_crs(CRS_METRIC)
    geometry = unary_union(metric.geometry.values)
    return selected.to_crs(CRS_GEO), geometry, source_crs, len(selected)


def _load_csv_pois(spec: SourceSpec, boundary: Any, boundary_metric: Any, sha: str) -> tuple[list[CatalogRow], dict[str, Any]]:
    frame = pd.read_csv(spec.path, dtype=str, encoding="utf-8-sig")
    canonical = {_key(str(column)): str(column) for column in frame.columns}
    required = {key: canonical.get(key) for key in ("alcaldia", "nombre", "latitud", "longitud")}
    if any(value is None for value in required.values()):
        raise ValueError(f"Faltan columnas esperadas en el catálogo {spec.key}.")
    in_borough = frame[required["alcaldia"]].map(lambda value: _key(str(value)) == "benitojuarez")
    candidates = frame.loc[in_borough].copy()
    lat = pd.to_numeric(candidates[required["latitud"]], errors="coerce")
    lon = pd.to_numeric(candidates[required["longitud"]], errors="coerce")
    valid = lat.between(-90, 90) & lon.between(-180, 180)
    records = []
    for position, (index, row) in enumerate(candidates.loc[valid].iterrows()):
        point = Point(float(lon.loc[index]), float(lat.loc[index]))
        if not boundary.covers(point):
            continue
        x, y = gpd.GeoSeries([point], crs=CRS_GEO).to_crs(CRS_METRIC).iloc[0].coords[0]
        records.append(
            CatalogRow(
                record_id=f"{spec.key}:{index}",
                name=_text(row[required["nombre"]], f"{spec.kind} {position + 1}"),
                kind=spec.kind or spec.key,
                source=spec.source_url,
                source_sha256=sha,
                longitude=float(lon.loc[index]),
                latitude=float(lat.loc[index]),
                x_utm_m=float(x),
                y_utm_m=float(y),
            )
        )
    audit = {
        "source": spec.key,
        "source_url": spec.source_url,
        "license": spec.license,
        "updated": spec.updated,
        "format": "CSV",
        "input_bytes": spec.path.stat().st_size,
        "sha256": sha,
        "input_rows": len(frame),
        "rows_in_benito_juarez_attribute": len(candidates),
        "invalid_coordinates": int((~valid).sum()),
        "accepted_rows": len(records),
    }
    return records, audit


def _feature_name(frame: gpd.GeoDataFrame, index: Any, fallback: str) -> str:
    aliases = ("nombre", "estacion", "estacionmetro", "nombreestacion", "cct", "name", "id")
    columns = {_key(str(column)): str(column) for column in frame.columns if column != "geometry"}
    for alias in aliases:
        if alias in columns:
            return _text(frame.at[index, columns[alias]], fallback)
    return fallback


def _load_spatial(
    spec: SourceSpec, temp: Path, boundary_metric: Any, sha: str
) -> tuple[list[CatalogRow], dict[str, Any], int, int, int]:
    shapefiles = _extract(spec.path, temp)
    records: list[CatalogRow] = []
    total, invalid, nonpoint, outside = 0, 0, 0, 0
    crs_names: set[str] = set()
    for layer_path in shapefiles:
        frame = gpd.read_file(layer_path)
        if frame.crs is None:
            raise ValueError(f"La capa {layer_path.stem} no contiene CRS.")
        crs_names.add(str(frame.crs))
        total += len(frame)
        good = frame.geometry.notna() & ~frame.geometry.is_empty
        point_mask = frame.geom_type.isin(("Point", "MultiPoint"))
        invalid += int((~good).sum())
        nonpoint += int((good & ~point_mask).sum())
        points = (
            frame.loc[good & point_mask]
            .copy()
            .explode(index_parts=False)
            .reset_index(drop=True)
        )
        if points.empty:
            continue
        points_geo = points.to_crs(CRS_GEO)
        metric = points.to_crs(CRS_METRIC)
        service_area = boundary_metric.buffer(spec.buffer_m)
        inside = metric.geometry.map(service_area.covers)
        outside += int((~inside).sum())
        selected = points_geo.loc[inside].copy()
        selected_metric = metric.loc[inside]
        for position, (index, row) in enumerate(selected.iterrows()):
            point = row.geometry
            projected = selected_metric.at[index, "geometry"]
            x, y = projected.x, projected.y
            records.append(
                CatalogRow(
                    record_id=f"{spec.key}:{layer_path.stem}:{index}:{position}",
                    name=_feature_name(selected, index, f"{spec.kind} {len(records) + 1}"),
                    kind=spec.kind or spec.key,
                    source=spec.source_url,
                    source_sha256=sha,
                    longitude=float(point.x),
                    latitude=float(point.y),
                    x_utm_m=float(x),
                    y_utm_m=float(y),
                )
            )
    audit = {
        "source": spec.key,
        "source_url": spec.source_url,
        "license": spec.license,
        "updated": spec.updated,
        "format": "SHP ZIP",
        "input_bytes": spec.path.stat().st_size,
        "sha256": sha,
        "input_features": total,
        "accepted_point_features": len(records),
        "invalid_geometry": invalid,
        "nonpoint_features_excluded": nonpoint,
        "outside_service_area": outside,
        "source_crs": sorted(crs_names),
        "buffer_m": spec.buffer_m,
    }
    return records, audit, invalid, nonpoint, outside


def build_catalog(root: Path, database: Path, summary_path: Path) -> CatalogAudit:
    boundary_path = root / BOUNDARY.path
    sources = [spec.model_copy(update={"path": root / spec.path}) for spec in SOURCES]
    if not boundary_path.is_file() or any(not source.path.is_file() for source in sources):
        raise FileNotFoundError("Falta una fuente configurada bajo data/raw.")
    database.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    boundary_hash = _sha256(boundary_path)
    poi_rows: list[CatalogRow] = []
    stop_rows: list[CatalogRow] = []
    source_audits = []
    invalid_geometry = nonpoint_features = outside = 0
    with TemporaryDirectory(prefix="bj-catalog-") as temp_name:
        temp = Path(temp_name)
        boundary_gdf, boundary_metric, boundary_crs, boundary_matches = _read_boundary(
            boundary_path, temp / "boundary"
        )
        boundary_path_out = database.with_name("bj_boundary.gpkg")
        if boundary_path_out.exists():
            boundary_path_out.unlink()
        boundary_gdf.to_file(boundary_path_out, layer="benito_juarez", driver="GPKG")
        for spec in sources:
            digest = _sha256(spec.path)
            if spec.role == "poi" and spec.path.suffix.casefold() == ".csv":
                rows, audit = _load_csv_pois(spec, boundary_gdf.geometry.iloc[0], boundary_metric, digest)
                poi_rows.extend(rows)
            else:
                rows, audit, invalid, nonpoint, excluded = _load_spatial(
                    spec, temp / spec.key, boundary_metric, digest
                )
                (poi_rows if spec.role == "poi" else stop_rows).extend(rows)
                invalid_geometry += invalid
                nonpoint_features += nonpoint
                outside += excluded
            source_audits.append(audit)
    warnings = [
        "Pesos de POI iniciales uniformes (=1); no representan aforos ni demanda observada.",
        "Accessos físicos a estaciones/paradas y continuidad peatonal todavía requieren validación.",
        "Las estaciones se seleccionan dentro de Benito Juárez más un buffer métrico de 500 m.",
    ]
    if not stop_rows:
        warnings.append("No se extrajeron geometrías de punto de los paquetes de transporte.")
    if not poi_rows:
        warnings.append("No se localizaron POI dentro del polígono con las reglas actuales.")
    report = CatalogAudit(
        sources=[{"source": BOUNDARY.key, "source_url": BOUNDARY.source_url,
                  "license": BOUNDARY.license, "updated": BOUNDARY.updated,
                  "input_bytes": boundary_path.stat().st_size, "sha256": boundary_hash}],
        boundary_source=BOUNDARY.source_url,
        boundary_matches=boundary_matches,
        boundary_crs=boundary_crs,
        poi_count=len(poi_rows),
        stop_candidate_count=len(stop_rows),
        invalid_geometry=invalid_geometry,
        nonpoint_features_excluded=nonpoint_features,
        outside_service_area=outside,
        warnings=warnings,
    )
    report.sources.extend(source_audits)
    with duckdb.connect(str(database)) as db:
        db.execute("BEGIN")
        db.execute("""
            CREATE TABLE IF NOT EXISTS dim_poi (
                record_id VARCHAR PRIMARY KEY, name VARCHAR, kind VARCHAR, source VARCHAR,
                source_sha256 VARCHAR, weight DOUBLE, longitude DOUBLE, latitude DOUBLE,
                x_utm_m DOUBLE, y_utm_m DOUBLE, access_verified BOOLEAN
            );
            CREATE TABLE IF NOT EXISTS dim_stop_candidate (
                record_id VARCHAR PRIMARY KEY, name VARCHAR, kind VARCHAR, source VARCHAR,
                source_sha256 VARCHAR, weight DOUBLE, longitude DOUBLE, latitude DOUBLE,
                x_utm_m DOUBLE, y_utm_m DOUBLE, access_verified BOOLEAN
            );
            CREATE TABLE IF NOT EXISTS source_audit (source VARCHAR PRIMARY KEY, audit JSON);
        """)
        db.execute("DELETE FROM dim_poi")
        db.execute("DELETE FROM dim_stop_candidate")
        db.execute("DELETE FROM source_audit")
        for table, rows in (("dim_poi", poi_rows), ("dim_stop_candidate", stop_rows)):
            if rows:
                db.executemany(
                    f"INSERT INTO {table} VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    [tuple(row.model_dump().values()) for row in rows],
                )
        db.executemany(
            "INSERT INTO source_audit VALUES (?,?)",
            [(item["source"], json.dumps(item, ensure_ascii=False)) for item in report.sources],
        )
        db.execute("COMMIT")
    summary_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--database", type=Path, default=Path("data/processed/bj_catalog.duckdb"))
    parser.add_argument("--summary", type=Path, default=Path("data/processed/bj_catalog_summary.json"))
    args = parser.parse_args()
    print(build_catalog(args.root, args.database, args.summary).model_dump_json(indent=2))


if __name__ == "__main__":
    main()
