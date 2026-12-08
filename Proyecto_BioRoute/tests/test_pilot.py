from pathlib import Path

import duckdb
import pytest

from backend.analytics.analytics import answer
from backend.models.schemas import EdgeRestriction, Scenario
from backend.routing.pilot import run_plans, stop_coverage
from backend.routing.pipeline import execute, synthetic_inputs
from backend.sources.catalog import read_catalog


@pytest.fixture(scope="module")
def demo(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str]:
    output = tmp_path_factory.mktemp("pilot")
    road, walk, config = synthetic_inputs()
    inputs = {"fixture": "integration"}
    run_id = execute(output, road, walk, config, inputs)
    assert execute(output, road, walk, config, inputs) == run_id
    return output, run_id


def test_plans_cover_shared_poi_once_and_obey_limit() -> None:
    road, walk, config = synthetic_inputs()
    plans, baseline = run_plans(road, walk, config)
    best = next(p for p in plans if p.scenario_id == "nominal" and p.method == "exact")
    assert best.coverage == 1
    assert len({x for p in best.paths if p for x in p.covered}) == len(config.pois)
    both_closed = Scenario(
        scenario_id="both_closed",
        restrictions=(
            EdgeRestriction(edge=(1, 2, 0), reason="fixture", closed=True),
            EdgeRestriction(edge=(4, 5, 0), reason="fixture", closed=True),
        ),
    )
    shared_plans, _ = run_plans(road, walk, config.model_copy(update={"scenarios": (both_closed,)}))
    shared = shared_plans[0]
    assert "P2" in shared.paths[0].covered and "P2" in shared.paths[1].covered
    assert shared.weighted_covered == shared.total_weight
    assert {p.method for p in plans} == {"dijkstra", "nsga2", "spea2", "exact"}
    limits = {(r.scenario_id, r.corridor_id): r.max_time_s for r in baseline}
    for plan in plans:
        for corridor, path in zip(config.corridors, plan.paths, strict=True):
            if path:
                assert path.seconds <= limits[plan.scenario_id, corridor.corridor_id]
    assert any(r.status == "disconnected" and r.scenario_id == "cierre" for r in baseline)


def test_walking_access_respects_direction_and_threshold() -> None:
    _, walk, config = synthetic_inputs()
    walk[100][2]["length_m"] = 400
    assert "P1" in stop_coverage(walk, config)["A-terminal"]
    walk[100][2]["length_m"] = 401
    assert "P1" not in stop_coverage(walk, config)["A-terminal"]
    walk.remove_edge(100, 2)
    walk.add_edge(2, 100, length_m=10)
    assert "P1" not in stop_coverage(walk, config)["A-terminal"]


def test_cube_matches_coverage_and_keeps_infeasible_corridors(demo: tuple[Path, str]) -> None:
    output, run_id = demo
    with duckdb.connect(str(output / "pilot.duckdb"), read_only=True) as db:
        assert db.execute("SELECT COUNT(*) FROM dim_run").fetchone() == (1,)
        assert db.execute("""
            SELECT COUNT(*) FROM fact_plan p JOIN coverage_rollup r USING(run_id, plan_id)
            WHERE r.all_zones = 1 AND r.all_kinds = 1 AND abs(p.coverage - r.coverage) > 1e-10
        """).fetchone() == (0,)
        assert db.execute(
            """
            SELECT COUNT(*) FROM fact_route WHERE run_id = ? AND status = 'disconnected'
        """,
            [run_id],
        ).fetchone() == (1,)
    assert (output / "mapa.html").is_file()
    assert (output / "fact_plan.parquet").is_file()


@pytest.mark.parametrize(
    ("question", "plan", "expected"),
    [
        ("¿Cuál es el límite nominal?", None, "1.5"),
        ("¿Cómo funciona la cobertura?", None, "presupuesto peatonal de la corrida"),
        ("¿Cómo se tratan los cierres?", None, "arista dirigida"),
        ("¿Qué mide la demanda estimada?", None, "acceso potencial"),
        ("¿Qué porcentaje cubre?", "nominal:exact:None:0-1", "100.0%"),
        ("¿Cuántos corredores son factibles?", "cierre:dijkstra:None:0-0", "cubo/factibilidad"),
        ("Compara los resultados", "nominal:dijkstra:None:0-0", "+0.00"),
        ("¿Cuál es el tiempo medio?", "nominal:dijkstra:None:0-0", "100.00 s"),
        ("¿Cuánto cubre y cuál es el límite?", "cierre:dijkstra:None:0-0", "[corpus#limite]"),
        ("¿Qué porcentaje de cobertura?", "nominal:dijkstra:None:0-0", "cubo/cobertura"),
        ("¿Cuántos corredores?", None, "Indica la corrida"),
        ("¿Cuál es el tiempo medio?", "inexistente", "No encontré una corrida"),
        ("Astronomía extraterrestre", None, "No encontré evidencia"),
    ],
)
def test_grounded_answer(
    demo: tuple[Path, str], question: str, plan: str | None, expected: str
) -> None:
    output, run_id = demo
    assert expected in answer(output, question, run_id, plan)


def test_catalog_from_synthetic_gtfs(tmp_path: Path) -> None:
    source = tmp_path / "stops.txt"
    source.write_text(
        "stop_id,stop_name,stop_lon,stop_lat\na,Ejemplo,-99.16,19.39\n", encoding="utf-8"
    )
    catalog = read_catalog(source, "metro", "fixture", (-99.2, 19.3, -99.1, 19.5))
    (entry,) = catalog.entries
    assert entry.poi_id == "metro:a"
    assert not entry.access_verified
