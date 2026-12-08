"""Exporta consultas reproducibles y un mapa por celdas del piloto exploratorio."""

import argparse
import json
from collections import defaultdict
from math import floor
from pathlib import Path

import duckdb
import folium
from branca.colormap import LinearColormap
from pyproj import Transformer

from backend.analytics.queries import SQL, Filters, query_cube
from backend.routing.pipeline import _digest
from backend.sources.access_candidates import AccessCandidateReport


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=Path("outputs/piloto_hospital_lateral_bj"))
    parser.add_argument("--candidates", type=Path, default=Path("data/processed/access_candidates.json"))
    parser.add_argument("--output", type=Path, default=Path("outputs/evidencia_cobertura_bj"))
    parser.add_argument("--cell-m", type=int, default=500)
    parser.add_argument("--historical", type=Path, default=Path("data/processed/historico.duckdb"))
    args = parser.parse_args()
    if not 100 <= args.cell_m <= 2000:
        parser.error("--cell-m debe estar entre 100 y 2000.")
    summary = json.loads((args.run / "pilot_summary.json").read_bytes())
    manifest = json.loads((args.run / "manifest.json").read_bytes())
    if _digest(args.candidates) != manifest["inputs"].get("candidates"):
        parser.error("El reporte de candidatos no corresponde a la corrida.")
    run_id = summary["run_id"]
    selected = {p["plan_id"].split(":")[0]: p["plan_id"] for p in summary["selected"]
                if ":nsga2:" in p["plan_id"]}
    plan = selected["nominal"]
    database = args.run / "pilot.duckdb"
    with duckdb.connect(str(database), read_only=True) as db:
        records = dict(db.execute(
            "SELECT poi_id, covered FROM fact_coverage WHERE run_id=? AND plan_id=?",
            [run_id, plan],
        ).fetchall())
        served = db.execute(
            "SELECT poi_id FROM bridge_stop_poi WHERE run_id=? AND plan_id=? ORDER BY poi_id LIMIT 1",
            [run_id, plan],
        ).fetchone()
    report = AccessCandidateReport.model_validate_json(args.candidates.read_bytes())
    candidates = {f"{c.role}:{c.record_id}": c for c in report.candidates}
    if not records or not records.keys() <= candidates.keys():
        raise ValueError("El catálogo no contiene los identificadores del plan.")
    project = Transformer.from_crs(4326, 32614, always_xy=True)
    unproject = Transformer.from_crs(32614, 4326, always_xy=True)
    cells: dict[tuple[int, int], list[int]] = defaultdict(lambda: [0, 0])
    cell_size = args.cell_m
    for identifier, covered in records.items():
        c = candidates[identifier]
        x, y = project.transform(c.longitude, c.latitude)
        totals = cells[floor(x / cell_size), floor(y / cell_size)]
        totals[0] += 1
        totals[1] += int(covered)

    figure = folium.Map(tiles=None, control_scale=True)
    largest_gap = max(total - covered for total, covered in cells.values())
    ramp = LinearColormap(["#fff1d7", "#f38a3c", "#a21632"], vmin=0, vmax=max(1, largest_gap))
    ramp.caption = "Puntos sin cobertura por celda"
    group = folium.FeatureGroup(name="Brechas de cobertura").add_to(figure)
    for (col, row), (total, covered) in sorted(cells.items()):
        polygon = [
            unproject.transform(x * cell_size, y * cell_size)[::-1]
            for x, y in ((col,row), (col+1,row), (col+1,row+1), (col,row+1))
        ]
        gap = total - covered
        folium.Polygon(
            polygon, color="#675a51", weight=1, fill=True, fill_color=ramp(gap), fill_opacity=.8,
            tooltip=f"Sin cobertura: {gap} de {total} · Cubiertos: {covered} ({covered / total:.0%})",
        ).add_to(group)
    figure.fit_bounds(group.get_bounds())
    ramp.add_to(figure)
    figure.get_root().html.add_child(folium.Element(
        '<div style="position:absolute;top:12px;left:60px;z-index:900;background:white;padding:12px;'
        'max-width:65%;box-shadow:0 1px 5px #888"><strong>Brechas del plan nominal · Benito Juárez</strong>'
        f'<br>Celdas de {cell_size} m. Cuenta puntos del catálogo con pesos uniformes.'
        '<br>Solo se dibujan celdas con puntos. Accesos aproximados.</div>'
    ))
    filters = Filters(
        run_id=run_id, plan_id=plan, reference_plan=selected.get("demora_simulada"),
        poi_id=served[0] if served else None, min_coverage=.1,
    )
    results = {}
    for name in SQL:
        if name == "paradas" and not served:
            continue
        if name == "cambio_cobertura" and not filters.reference_plan:
            continue
        rows = query_cube(database, name, filters)
        results[name] = {"filas": len(rows), "resultados": rows[:10]}
    args.output.mkdir(parents=True, exist_ok=True)
    figure.save(str(args.output / "mapa_brechas.html"))
    evidence = {
        "run_id": run_id, "plan_id": plan, "cell_m": cell_size, "cells": len(cells),
        "eligible": len(records), "covered": sum(records.values()), "max_gap": largest_gap,
        "filters": filters.model_dump(), "queries": results,
    }
    with duckdb.connect(str(args.historical), read_only=True) as db:
        totals = db.execute("""
            SELECT snapshot, grouping_level, count(*) AS grupos, sum(riders) AS total
            FROM ridership_lattice GROUP BY snapshot, grouping_level
            ORDER BY snapshot, grouping_level
        """).fetchall()
    evidence["lattice_metro"] = [
        {"snapshot": snapshot, "nivel": level, "grupos": groups, "afluencia": total}
        for snapshot, level, groups, total in totals
    ]
    (args.output / "consultas_summary.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    print(f"Consultas ejecutadas: {len(results)}. Celdas: {len(cells)}. Cobertura: {sum(records.values())}/{len(records)}.")


if __name__ == "__main__":
    main()
