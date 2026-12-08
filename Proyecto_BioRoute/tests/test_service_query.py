from pathlib import Path

import duckdb
import pytest

from backend.analytics.service_query import (
    ServiceLine,
    ServiceNetwork,
    ServiceStop,
    answer_question,
    itinerary,
    itinerary_details,
    latest_departure,
    query_service_cube,
    service_choices,
    write_service_cube,
)
from backend.api.dashboard import choices
from backend.routing.pipeline import execute, synthetic_inputs


def _sample_network() -> ServiceNetwork:
    headways_l1 = [10.0] * 19
    headways_l2 = [12.0] * 19
    demand_ida = [120.0 if i == 2 else 60.0 for i in range(19)]
    demand_vuelta = [240.0 if i == 2 else 40.0 for i in range(19)]
    return ServiceNetwork(
        version="1.0",
        places={
            "xoco": "Hospital Xoco",
            "parque": "Parque Hundido",
            "eugenia": "Metro Eugenia",
        },
        lines=[
            ServiceLine(
                name="Línea Sur-Norte",
                capacity=80,
                cycle=40.0,
                headways=headways_l1,
                stops=[
                    ServiceStop(node=1, travel=0.0, access={"xoco": (120.0, 120.0)}),
                    ServiceStop(node=2, travel=420.0, access={"parque": (60.0, 60.0)}),
                ],
                demand_by_hour={"ida": demand_ida, "vuelta": demand_vuelta},
            ),
            ServiceLine(
                name="Línea Poniente-Oriente",
                capacity=60,
                cycle=30.0,
                headways=headways_l2,
                stops=[
                    ServiceStop(node=2, travel=0.0, access={"parque": (60.0, 60.0)}),
                    ServiceStop(node=3, travel=360.0, access={"eugenia": (90.0, 90.0)}),
                ],
            ),
        ],
    )


def test_itinerary_direct_and_transfer() -> None:
    network = _sample_network()
    direct = itinerary(network, "xoco", "parque", 7)
    assert "Línea Sur-Norte" in direct

    transfer = itinerary(network, "xoco", "eugenia", 7)
    assert "Línea Sur-Norte" in transfer
    assert "Línea Poniente-Oriente" in transfer


def test_itinerary_details_preserve_stop_order_and_time_breakdown() -> None:
    route = itinerary_details(_sample_network(), "xoco", "eugenia", 7)
    assert [stop.node for stop in route.stops] == [1, 2, 2, 3]
    assert [stop.action for stop in route.stops] == ["subir", "viajar", "transbordar", "viajar"]
    assert (route.access_s, route.wait_s, route.travel_s) == (210, 660, 780)
    assert route.total_s == route.access_s + route.wait_s + route.travel_s
    assert route.transfers == 1


def test_arrival_deadline_crosses_hour_boundary() -> None:
    network = _sample_network()
    minute, route = latest_departure(network, "xoco", "eugenia", 7 * 60 + 15)
    assert minute == 6 * 60 + 47
    assert route.hour == 6
    assert minute * 60 + route.total_s <= (7 * 60 + 15) * 60
    with pytest.raises(ValueError, match="No hay una salida"):
        latest_departure(network, "xoco", "eugenia", 5 * 60 + 10)


def test_answer_question_and_service_cube_with_demand(tmp_path: Path) -> None:
    network = _sample_network()
    reply = answer_question(network, "¿Cómo voy de Hospital Xoco a Metro Eugenia a las 07:00?")
    assert "Línea Sur-Norte" in reply
    assert "Línea Poniente-Oriente" in reply

    db_path = tmp_path / "servicio.duckdb"
    write_service_cube(network, db_path)
    with duckdb.connect(str(db_path), read_only=True) as db:
        rows = db.execute("SELECT COUNT(*) FROM cube_service").fetchone()
    assert rows == (38,)

    meta = service_choices(db_path)
    assert meta["lines"] == ["Línea Poniente-Oriente", "Línea Sur-Norte"]
    assert len(meta["hours"]) == 19

    peak = query_service_cube(db_path, line="Línea Sur-Norte", hour=7)
    assert len(peak) == 1
    assert peak[0]["demanda_ida"] == 120.0
    assert peak[0]["demanda_vuelta"] == 240.0
    assert peak[0]["demanda_pico"] == 240.0
    assert peak[0]["capacidad_horaria"] == 480
    assert peak[0]["ocupacion_pct"] == 50.0

    no_demand = query_service_cube(db_path, line="Línea Poniente-Oriente", hour=7)
    assert no_demand[0]["demanda_pico"] is None
    assert no_demand[0]["ocupacion_pct"] is None

    with pytest.raises(ValueError, match="entre 5 y 23"):
        query_service_cube(db_path, hour=24)


def test_dashboard_choices_includes_service_cube(tmp_path: Path) -> None:
    road, walk, config = synthetic_inputs()
    config = config.model_copy(update={"seeds": (42,), "generations": 2})
    pilot_dir = tmp_path / "pilot"
    execute(pilot_dir, road, walk, config, {"fixture": "dashboard"})
    service_db = tmp_path / "servicio.duckdb"
    write_service_cube(_sample_network(), service_db)

    menu = choices(pilot_dir / "pilot.duckdb", service_database=service_db)
    assert menu["service_available"] is True
    assert len(menu["service_lines"]) == 2
    assert len(menu["service_hours"]) == 19
