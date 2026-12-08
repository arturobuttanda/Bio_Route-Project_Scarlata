"""Compara variantes de corredores del piloto y genera evidencia compacta."""

import argparse
import json
import subprocess
import sys
from html import escape
from pathlib import Path

import duckdb


def evaluate(root: Path, variant: str) -> list[dict]:
    summary = json.loads((root / "pilot_summary.json").read_text(encoding="utf-8"))
    with duckdb.connect(str(root / "pilot.duckdb"), read_only=True) as db:
        audited, excess = db.execute("""
            SELECT count(*), count(*) FILTER (WHERE status='feasible'
                AND (reference_s IS NULL OR scenario_s IS NULL OR scenario_s > 1.5*reference_s + 1e-6))
            FROM fact_route
        """).fetchone()
        rows = []
        for plan in summary["selected"]:
            plan_id = plan["plan_id"]
            total, ratio, corridors = db.execute("""
                SELECT round(sum(scenario_s) FILTER (WHERE status='feasible'),2),
                       round(max(scenario_s/nullif(reference_s,0))
                           FILTER (WHERE status='feasible'),4), count(*)
                FROM fact_route WHERE run_id=? AND plan_id=?
            """, [summary["run_id"], plan_id]).fetchone()
            covered, eligible, hospital = db.execute("""
                SELECT count(*) FILTER (WHERE covered), count(*),
                       coalesce(bool_or(covered) FILTER (WHERE kind='hospital'),false)
                FROM fact_coverage WHERE run_id=? AND plan_id=?
            """, [summary["run_id"], plan_id]).fetchone()
            scenario, method, *_ = plan_id.split(":")
            rows.append(dict(variante=variant, escenario=scenario, metodo=method,
                             puntos=covered, total_puntos=eligible, hospital=hospital,
                             corredores=plan["feasible"], total_corredores=corridors,
                             tiempo_total_s=total, maximo_relativo=ratio,
                             rutas_auditadas=audited, excesos=excess))
        return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("outputs/comparacion_hospital_bj"))
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    base = Path("outputs")
    variants = [
        (base / "piloto_exploratorio_cobertura", "Dos originales"),
        (base / "piloto_hospital_corredor_bj", "Tres con hospital"),
    ]
    for corridor in ("oeste-este", "sur-norte"):
        target = output / corridor
        subprocess.run([
            sys.executable, "-m", "backend.routing.exploratory",
            "--road", "data/processed/road_network_lscc.graphml",
            "--walk", "data/processed/peatonal.graphml",
            "--candidates", "data/processed/access_candidates.json",
            "--selection", "outputs/access_candidates_seleccionados.json",
            "--output", str(target), "--replace-corridor", corridor,
        ], check=True)
        variants.append((target, f"Reemplaza {corridor}"))
    rows = [row for root, name in variants for row in evaluate(root, name)]
    (output / "comparacion.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    labels = {
        "variante": "Variante", "escenario": "Escenario", "metodo": "Método",
        "puntos": "Puntos cubiertos", "total_puntos": "Puntos elegibles",
        "hospital": "Hospital cubierto", "corredores": "Corredores factibles",
        "total_corredores": "Corredores del plan", "tiempo_total_s": "Tiempo total (s)",
        "maximo_relativo": "Mayor razón frente a Dijkstra",
        "rutas_auditadas": "Rutas auditadas por variante", "excesos": "Excesos del límite",
    }
    header = "".join(f"<th>{escape(label)}</th>" for label in labels.values())
    body = "".join("<tr>" + "".join(
        f"<td>{escape('Sí' if value is True else 'No' if value is False else str(value))}</td>"
        for value in (row[key] for key in labels)
    ) + "</tr>" for row in rows)
    (output / "index.html").write_text(
        '<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        '<title>Comparación de corredores</title><style>'
        'body{font:16px system-ui;margin:2rem;color:#173045;background:#f4f7f8}main{overflow:auto}'
        'table{border-collapse:collapse;background:white}th,td{padding:.7rem;text-align:left;'
        'border-bottom:1px solid #ccd8de}th{background:#173045;color:white}</style>'
        '<h1>Comparación de corredores en Benito Juárez</h1>'
        '<p>Piloto exploratorio con accesos provisionales y pesos uniformes. El tiempo total suma los corredores factibles.</p>'
        f'<main><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></main></html>',
        encoding="utf-8",
    )
    print(f"Resultados comparados: {len(rows)}")


if __name__ == "__main__":
    main()
