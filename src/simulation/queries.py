"""Consultas de solo lectura del piloto. Todos los filtros se enlazan como parámetros."""

import argparse
import json
import re
from pathlib import Path
from typing import Any

import duckdb
from pydantic import BaseModel, ConfigDict, Field


class Filters(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    run_id: str
    scenario: str = "nominal"
    plan_id: str | None = None
    reference_plan: str | None = None
    poi_id: str | None = None
    min_coverage: float = Field(default=0.8, ge=0, le=1)


SQL = {
    "brechas_tipo": """
        SELECT kind, count(*) AS elegibles, count(*) FILTER (WHERE covered) AS cubiertos,
               count(*) FILTER (WHERE NOT covered) AS sin_cobertura,
               round(100.0 * avg(covered::INTEGER), 2) AS coverage_pct
        FROM fact_coverage WHERE run_id=$run_id AND plan_id=$plan_id
        GROUP BY kind ORDER BY sin_cobertura DESC, kind""",
    "servicios_criticos": """
        SELECT d.name, c.kind, c.covered
        FROM fact_coverage c JOIN dim_poi d USING (run_id, poi_id)
        WHERE c.run_id=$run_id AND c.plan_id=$plan_id AND c.kind IN ('hospital','metro','metrobus')
        ORDER BY c.kind, c.covered, d.name""",
    "auditoria_limite": """
        SELECT p.method, count(*) AS rutas,
               count(*) FILTER (WHERE r.status='feasible') AS factibles,
               count(*) FILTER (WHERE r.status='feasible' AND
                   (r.scenario_s IS NULL OR r.reference_s IS NULL
                    OR r.scenario_s > 1.5*r.reference_s + 0.000001)) AS excesos,
               round(max(r.scenario_s/nullif(r.reference_s,0))
                    FILTER (WHERE r.status='feasible'), 4) AS nominal_ratio
        FROM fact_route r JOIN fact_plan p USING(run_id, plan_id)
        WHERE p.run_id=$run_id AND p.scenario=$scenario
        GROUP BY p.method ORDER BY p.method""",
    "cobertura": """
        SELECT method, seed, plan_id, 100*coverage AS coverage_pct, covered_weight, eligible_weight
        FROM selected_plans WHERE run_id=$run_id AND scenario=$scenario ORDER BY method, seed""",
    "comparacion": """
        SELECT method, seed, plan_id, delta_coverage_pp, delta_time_s/60 AS delta_time_min,
               feasible, expected FROM selected_plans
        WHERE run_id=$run_id AND scenario=$scenario ORDER BY method, seed""",
    "sin_servicio": """
        SELECT c.poi_id, d.name, c.kind, c.zone, c.weight FROM fact_coverage c
        JOIN dim_poi d USING (run_id, poi_id)
        WHERE c.run_id=$run_id AND c.plan_id=$plan_id AND NOT c.covered ORDER BY c.kind, c.zone, c.poi_id""",
    "factibilidad": """
        SELECT corridor, status, reference_s, scenario_s, limit_s FROM cube_feasibility
        WHERE run_id=$run_id AND plan_id=$plan_id ORDER BY corridor""",
    "margen": """
        SELECT corridor, status, margin_min, nominal_ratio FROM cube_feasibility
        WHERE run_id=$run_id AND plan_id=$plan_id ORDER BY margin_min ASC NULLS LAST, corridor""",
    "cambio_cobertura": """
        SELECT c.poi_id, d.name, c.kind, c.zone, b.covered AS before, c.covered AS after
        FROM fact_coverage c JOIN fact_coverage b USING (run_id, poi_id)
        JOIN dim_poi d USING (run_id, poi_id)
        JOIN fact_plan cp ON cp.run_id=c.run_id AND cp.plan_id=c.plan_id
        JOIN fact_plan bp ON bp.run_id=b.run_id AND bp.plan_id=b.plan_id
        WHERE c.run_id=$run_id AND c.plan_id=$plan_id AND b.plan_id=$reference_plan
          AND cp.method=bp.method AND cp.time_band=bp.time_band
          AND c.covered <> b.covered ORDER BY c.poi_id""",
    "traslape": """
        SELECT plan_id, method, seed, overlap_m, coverage, mean_time_s FROM fact_plan
        WHERE run_id=$run_id AND scenario=$scenario AND feasible=expected
        ORDER BY overlap_m, coverage DESC, mean_time_s, plan_id""",
    "paradas": """
        SELECT DISTINCT d.name, b.poi_id, b.corridor, b.stop_id
        FROM bridge_stop_poi b JOIN dim_poi d USING (run_id, poi_id)
        WHERE run_id=$run_id AND plan_id=$plan_id AND poi_id=$poi_id ORDER BY corridor, stop_id""",
    "mas_rapido": """
        SELECT plan_id, method, seed, coverage, mean_time_s FROM fact_plan
        WHERE run_id=$run_id AND scenario=$scenario AND feasible=expected AND coverage >= $min_coverage
        ORDER BY mean_time_s, coverage DESC, overlap_m, plan_id LIMIT 1""",
    "estabilidad": """
        SELECT * EXCLUDE(run_id) FROM cube_methods WHERE run_id=$run_id
          AND scenario=$scenario AND method IN ('nsga2','spea2') ORDER BY method""",
}


def query_cube(database: Path, name: str, filters: Filters) -> list[dict[str, Any]]:
    statement = SQL[name]
    required = set(re.findall(r"\$(\w+)", statement))
    values = filters.model_dump(include=required)
    if any(value is None for value in values.values()):
        raise ValueError(f"Filtros requeridos para {name}: {', '.join(sorted(required))}")
    with duckdb.connect(str(database), read_only=True) as db:
        if not db.execute("SELECT 1 FROM dim_run WHERE run_id=?", [filters.run_id]).fetchone():
            raise ValueError("Corrida desconocida.")
        for param in ("plan_id", "reference_plan"):
            if (
                param in required
                and not db.execute(
                    "SELECT 1 FROM fact_plan WHERE run_id=? AND plan_id=?",
                    [filters.run_id, values[param]],
                ).fetchone()
            ):
                raise ValueError("Plan desconocido en la corrida.")
        if (
            "scenario" in required
            and not db.execute(
                "SELECT 1 FROM dim_scenario WHERE run_id=? AND scenario=?",
                [filters.run_id, filters.scenario],
            ).fetchone()
        ):
            raise ValueError("Escenario desconocido en la corrida.")
        if (
            "poi_id" in required
            and not db.execute(
                "SELECT 1 FROM dim_poi WHERE run_id=? AND poi_id=?",
                [filters.run_id, filters.poi_id],
            ).fetchone()
        ):
            raise ValueError("Punto de interés desconocido en la corrida.")
        if (
            "reference_plan" in required
            and not db.execute(
                """SELECT 1 FROM fact_plan a JOIN fact_plan b USING(run_id,method,time_band)
               WHERE a.run_id=? AND a.plan_id=? AND b.plan_id=?""",
                [filters.run_id, filters.plan_id, filters.reference_plan],
            ).fetchone()
        ):
            raise ValueError("La comparación requiere planes del mismo método y franja.")
        cursor = db.execute(statement, values)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("query", choices=SQL)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--scenario", default="nominal")
    parser.add_argument("--plan-id")
    parser.add_argument("--reference-plan")
    parser.add_argument("--poi-id")
    parser.add_argument("--min-coverage", type=float, default=0.8)
    args = vars(parser.parse_args())
    database, name = args.pop("database"), args.pop("query")
    print(json.dumps(query_cube(database, name, Filters(**args)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
