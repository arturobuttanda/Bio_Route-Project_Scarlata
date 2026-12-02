"""Resume resultados por método y revisa el límite de viaje en cubos del piloto."""

import argparse
import json
from pathlib import Path

import duckdb
from pydantic import BaseModel


class MethodResult(BaseModel):
    run_id: str
    scenario: str
    method: str
    plans: int
    full_plans: int
    best_coverage_pct: float | None
    best_plan_time_s: float | None
    routes_over_limit: int


def summarize(database: Path) -> list[MethodResult]:
    with duckdb.connect(str(database), read_only=True) as db:
        result = db.execute("""
            WITH limits AS (
                SELECT run_id, plan_id,
                    count(*) FILTER (WHERE status = 'feasible'
                        AND (scenario_s IS NULL OR limit_s IS NULL
                             OR scenario_s > limit_s + 0.000001)) AS violations
                FROM fact_route GROUP BY run_id, plan_id
            )
            SELECT p.run_id, scenario, method, count(*) AS plans,
                   count(*) FILTER (WHERE feasible = expected) AS full_plans,
                   round(100 * max(coverage) FILTER (WHERE feasible = expected), 2)
                       AS best_coverage_pct,
                   first(mean_time_s ORDER BY coverage DESC, mean_time_s, plan_id)
                       FILTER (WHERE feasible = expected) AS best_plan_time_s,
                   coalesce(sum(violations), 0) AS routes_over_limit
            FROM fact_plan p LEFT JOIN limits USING (run_id, plan_id)
            GROUP BY p.run_id, scenario, method ORDER BY p.run_id, scenario, method
        """)
        names = [column[0] for column in result.description]
        return [MethodResult.model_validate(dict(zip(names, row, strict=True))) for row in result.fetchall()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("databases", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = [item for database in args.databases for item in summarize(database)]
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump([row.model_dump() for row in rows], stream, indent=2, allow_nan=False)
    print(f"Grupos comparados: {len(rows)}")


if __name__ == "__main__":
    main()
