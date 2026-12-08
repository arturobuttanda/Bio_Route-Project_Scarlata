"""Análisis de sensibilidad por prioridad urbana y estabilidad multi-semilla (solo lectura)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb

URBAN_WEIGHTS: dict[str, float] = {
    "hospital": 10.0,
    "metro": 3.0,
    "metrobus": 2.0,
    "escuela": 1.0,
}


def urban_priority_sensitivity(
    database: Path, run_id: str, scenario: str = "nominal"
) -> list[dict[str, Any]]:
    """Compara cobertura unitaria (1x) vs ponderada por prioridad urbana sobre planes factibles."""
    with duckdb.connect(str(database), read_only=True) as db:
        rows = db.execute(
            """
            WITH weighted AS (
                SELECT
                    p.method,
                    p.plan_id,
                    p.mean_time_s,
                    p.overlap_m,
                    100.0 * sum(CASE WHEN c.covered THEN 1.0 ELSE 0.0 END) / count(*) AS unit_pct,
                    100.0 * sum(
                        CASE WHEN c.covered THEN
                            CASE c.kind
                                WHEN 'hospital' THEN $w_hospital
                                WHEN 'metro' THEN $w_metro
                                WHEN 'metrobus' THEN $w_metrobus
                                ELSE $w_escuela
                            END
                        ELSE 0.0 END
                    ) / sum(
                        CASE c.kind
                            WHEN 'hospital' THEN $w_hospital
                            WHEN 'metro' THEN $w_metro
                            WHEN 'metrobus' THEN $w_metrobus
                            ELSE $w_escuela
                        END
                    ) AS weighted_pct,
                    count(*) FILTER (WHERE c.covered AND c.kind = 'hospital') AS hospital_cov,
                    count(*) FILTER (WHERE c.covered AND c.kind = 'metro') AS metro_cov,
                    count(*) FILTER (WHERE c.covered AND c.kind = 'metrobus') AS metrobus_cov,
                    count(*) FILTER (WHERE c.covered AND c.kind = 'escuela') AS escuela_cov
                FROM fact_plan p
                JOIN fact_coverage c USING (run_id, plan_id)
                WHERE p.run_id = $run_id
                  AND p.scenario = $scenario
                  AND p.feasible = p.expected
                  AND p.mean_time_s IS NOT NULL
                GROUP BY p.method, p.plan_id, p.mean_time_s, p.overlap_m
            ),
            ranked AS (
                SELECT *,
                       row_number() OVER (
                           PARTITION BY method
                           ORDER BY weighted_pct DESC, unit_pct DESC, mean_time_s ASC, plan_id ASC
                       ) AS rn
                FROM weighted
            )
            SELECT
                method,
                plan_id AS best_plan_id,
                round(unit_pct, 2) AS unit_coverage_pct,
                round(weighted_pct, 2) AS weighted_coverage_pct,
                round(weighted_pct - unit_pct, 2) AS delta_weighted_pp,
                hospital_cov,
                metro_cov,
                metrobus_cov,
                escuela_cov,
                round(mean_time_s, 2) AS mean_time_s,
                round(overlap_m, 1) AS overlap_m
            FROM ranked
            WHERE rn = 1
            ORDER BY weighted_pct DESC, method ASC
            """,
            {
                "run_id": run_id,
                "scenario": scenario,
                "w_hospital": URBAN_WEIGHTS["hospital"],
                "w_metro": URBAN_WEIGHTS["metro"],
                "w_metrobus": URBAN_WEIGHTS["metrobus"],
                "w_escuela": URBAN_WEIGHTS["escuela"],
            },
        )
        cols = [col[0] for col in rows.description]
        return [dict(zip(cols, r, strict=True)) for r in rows.fetchall()]


def seed_stability_summary(
    database: Path, run_id: str, scenario: str = "nominal"
) -> list[dict[str, Any]]:
    """Resume estabilidad entre semillas para NSGA-II y SPEA2 respecto al óptimo exacto."""
    with duckdb.connect(str(database), read_only=True) as db:
        rows = db.execute(
            """
            WITH exact_opt AS (
                SELECT max(coverage) AS opt_cov
                FROM fact_plan
                WHERE run_id = $run_id AND scenario = $scenario
                  AND method = 'exact' AND feasible = expected
            ),
            per_seed AS (
                SELECT
                    p.method,
                    p.seed,
                    max(p.coverage) AS best_cov,
                    min(p.mean_time_s) FILTER (
                        WHERE p.coverage = (
                            SELECT max(p2.coverage) FROM fact_plan p2
                            WHERE p2.run_id = p.run_id AND p2.scenario = p.scenario
                              AND p2.method = p.method AND p2.seed = p.seed
                              AND p2.feasible = p2.expected
                        )
                    ) AS best_time_s,
                    count(*) AS pareto_plans
                FROM fact_plan p
                WHERE p.run_id = $run_id AND p.scenario = $scenario
                  AND p.method IN ('nsga2', 'spea2') AND p.feasible = p.expected
                GROUP BY p.method, p.seed
            )
            SELECT
                s.method,
                count(*) AS seeds,
                sum(s.pareto_plans) AS total_plans,
                round(100.0 * min(s.best_cov), 2) AS min_best_pct,
                round(100.0 * median(s.best_cov), 2) AS median_best_pct,
                round(100.0 * max(s.best_cov), 2) AS max_best_pct,
                round(coalesce(stddev_pop(100.0 * s.best_cov), 0.0), 4) AS std_pp,
                round(avg(s.best_time_s), 2) AS avg_best_time_s,
                round(
                    100.0 * count(*) FILTER (
                        WHERE abs(s.best_cov - (SELECT opt_cov FROM exact_opt)) < 1e-9
                    ) / count(*),
                    1
                ) AS exact_match_pct
            FROM per_seed s
            GROUP BY s.method
            ORDER BY s.method
            """,
            {"run_id": run_id, "scenario": scenario},
        )
        cols = [col[0] for col in rows.description]
        return [dict(zip(cols, r, strict=True)) for r in rows.fetchall()]
