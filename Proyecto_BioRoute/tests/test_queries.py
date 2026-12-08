from pathlib import Path

import pytest

from backend.analytics.queries import SQL, Filters, query_cube
from backend.api.dashboard import choices
from backend.routing.pipeline import execute, synthetic_inputs


def test_olap_queries(tmp_path: Path) -> None:
    road, walk, config = synthetic_inputs()
    config = config.model_copy(update={"seeds": (42,), "generations": 2})
    run = execute(tmp_path, road, walk, config, {"fixture": "queries"})
    db = tmp_path / "pilot.duckdb"
    filters = Filters(
        run_id=run,
        scenario="nominal",
        plan_id="nominal:dijkstra:None:0-0",
        reference_plan="cierre:dijkstra:None:0-0",
        poi_id="P1",
    )
    results = {name: query_cube(db, name, filters) for name in SQL}
    assert len(results) == 13
    assert results["brechas_tipo"]
    assert results["servicios_criticos"]
    assert results["auditoria_limite"]
    assert len(results["sin_servicio"]) == 4
    assert len(results["factibilidad"]) == 2
    assert results["mas_rapido"][0]["mean_time_s"] == 120
    assert all(r["margin_min"] > 0 for r in results["margen"])
    assert all(r["selected_count"] == 1 for r in results["estabilidad"])
    assert all(r["poi_id"] == "P1" for r in results["paradas"])
    assert choices(db)["plans"]
    with pytest.raises(ValueError, match="Escenario desconocido"):
        query_cube(db, "cobertura", filters.model_copy(update={"scenario": "unknown"}))
