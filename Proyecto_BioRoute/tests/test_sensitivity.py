"""Pruebas unitarias del módulo de sensibilidad urbana y estabilidad multi-semilla."""

from __future__ import annotations

from pathlib import Path

from backend.analytics.sensitivity import (
    URBAN_WEIGHTS,
    seed_stability_summary,
    urban_priority_sensitivity,
)

OFFICIAL_DB = Path(__file__).resolve().parents[1] / "outputs" / "corrida_final_bj" / "pilot.duckdb"


def test_urban_priority_sensitivity_official() -> None:
    rows = urban_priority_sensitivity(OFFICIAL_DB, "8060b0ba42bb1775", "nominal")
    assert len(rows) == 4
    by_method = {row["method"]: row for row in rows}
    assert set(by_method) == {"dijkstra", "exact", "nsga2", "spea2"}
    assert by_method["nsga2"]["unit_coverage_pct"] == 12.88
    assert by_method["nsga2"]["weighted_coverage_pct"] > by_method["nsga2"]["unit_coverage_pct"]
    assert by_method["nsga2"]["weighted_coverage_pct"] > by_method["dijkstra"]["weighted_coverage_pct"]
    assert URBAN_WEIGHTS["hospital"] > URBAN_WEIGHTS["metro"] > URBAN_WEIGHTS["escuela"]


def test_seed_stability_summary_official() -> None:
    rows = seed_stability_summary(OFFICIAL_DB, "8060b0ba42bb1775", "nominal")
    assert len(rows) == 2
    for row in rows:
        assert row["seeds"] == 3
        assert row["total_plans"] == 27
        assert row["min_best_pct"] == 12.88
        assert row["max_best_pct"] == 12.88
        assert row["std_pp"] == 0.0
        assert row["exact_match_pct"] == 100.0
