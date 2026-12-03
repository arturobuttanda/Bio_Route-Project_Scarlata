"""Mapa de revisión visual para el catálogo espacial de Benito Juárez."""

import argparse
import html
from pathlib import Path

import duckdb
import folium
import geopandas as gpd

COLORS = {
    "hospital": "#c0392b",
    "escuela_publica": "#2874a6",
    "escuela_privada": "#8e44ad",
    "metro": "#d35400",
    "metrobus": "#138d75",
}


def build_map(database: Path, boundary_path: Path, output: Path) -> int:
    with duckdb.connect(str(database), read_only=True) as db:
        poi = db.execute(
            "SELECT name, kind, longitude, latitude, access_verified FROM dim_poi ORDER BY kind,name"
        ).fetchall()
        stops = db.execute(
            "SELECT name, kind, longitude, latitude, access_verified FROM dim_stop_candidate ORDER BY kind,name"
        ).fetchall()
    boundary = gpd.read_file(boundary_path)
    if boundary.crs is None:
        raise ValueError("El límite no contiene CRS.")
    metric = boundary.to_crs("EPSG:32614")
    center = metric.geometry.union_all().centroid
    center_geo = gpd.GeoSeries([center], crs="EPSG:32614").to_crs("EPSG:4326").iloc[0]
    map_view = folium.Map(location=[center_geo.y, center_geo.x], zoom_start=13, control_scale=True)
    folium.GeoJson(
        boundary.to_json(),
        name="Límite Benito Juárez",
        style_function=lambda _: {"color": "#102a43", "weight": 3, "fillOpacity": 0.04},
    ).add_to(map_view)
    service_buffer = metric.geometry.union_all().buffer(500)
    buffer_geo = gpd.GeoSeries([service_buffer], crs="EPSG:32614").to_crs("EPSG:4326")
    folium.GeoJson(
        buffer_geo.to_json(),
        name="Buffer transporte 500 m",
        style_function=lambda _: {"color": "#607d8b", "weight": 1, "dashArray": "5, 5", "fillOpacity": 0.03},
    ).add_to(map_view)
    for records, label in ((poi, "POI"), (stops, "Paradas candidatas")):
        groups: dict[str, folium.FeatureGroup] = {}
        for name, kind, longitude, latitude, verified in records:
            group_name = f"{label}: {kind}"
            if group_name not in groups:
                groups[group_name] = folium.FeatureGroup(name=group_name, show=True).add_to(map_view)
            group = groups[group_name]
            safe_name = html.escape(str(name))
            status = "acceso verificado" if verified else "acceso pendiente de verificación"
            folium.CircleMarker(
                location=[latitude, longitude],
                radius=5 if label == "POI" else 4,
                color=COLORS.get(kind, "#34495e"),
                fill=True,
                fill_opacity=0.82,
                tooltip=f"{safe_name} · {html.escape(kind)}",
                popup=folium.Popup(f"{safe_name}<br>{html.escape(kind)}<br>{status}", max_width=320),
            ).add_to(group)
    folium.LayerControl(collapsed=False).add_to(map_view)
    folium.Element(
        '<div style="position:fixed;bottom:14px;left:14px;z-index:9999;max-width:440px;'
        'padding:10px 12px;background:white;border:1px solid #ccd6dd;border-radius:7px">'
        '<strong>Catálogo de referencia</strong><br>POI: peso inicial uniforme. '
        'Paradas: dentro del límite o hasta 500 m del mismo. Los puntos no son accesos '
        'verificados ni una estimación observada de demanda.</div>'
    ).add_to(map_view.get_root().html)
    minx, miny, maxx, maxy = boundary.to_crs("EPSG:4326").total_bounds
    map_view.fit_bounds([[miny - 0.004, minx - 0.004], [maxy + 0.004, maxx + 0.004]])
    output.parent.mkdir(parents=True, exist_ok=True)
    map_view.save(str(output))
    return len(poi) + len(stops)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data/processed/bj_catalog.duckdb"))
    parser.add_argument("--boundary", type=Path, default=Path("data/processed/bj_boundary.gpkg"))
    parser.add_argument("--output", type=Path, default=Path("outputs/mapa_catalogos_bj.html"))
    args = parser.parse_args()
    count = build_map(args.database, args.boundary, args.output)
    print(f"Mapa de revisión listo: {count} puntos; accesos pendientes de validación.")


if __name__ == "__main__":
    main()
