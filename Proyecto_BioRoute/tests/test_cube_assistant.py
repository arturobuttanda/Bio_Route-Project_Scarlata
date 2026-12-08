import json
import socket
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import duckdb
import pytest

from backend.analytics.queries import Filters
from backend.analytics.service_query import (
    ServiceLine,
    ServiceNetwork,
    ServiceStop,
    write_service_cube,
)
from backend.api import cube_assistant
from backend.api.cube_assistant import (
    DESCRIPTIONS,
    AssistantRequest,
    ModelUnavailable,
    answer,
    explain,
    recommend_plan,
    route_answer,
)
from backend.api.dashboard import choices, serve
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


@pytest.fixture(scope="module")
def pilot_env(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("assistant_pilot")
    road, walk, config = synthetic_inputs()
    config = config.model_copy(update={"seeds": (42, 7), "generations": 2})
    run_id = execute(root, road, walk, config, {"fixture": "cube_assistant"})
    db_path = root / "pilot.duckdb"
    service_db = root / "servicio.duckdb"
    network = _sample_network()
    write_service_cube(network, service_db)
    menu = choices(db_path, service_database=service_db)
    menu["route_places"] = sorted(network.places.values())
    return {
        "db": db_path,
        "service_db": service_db,
        "run_id": run_id,
        "menu": menu,
        "network": network,
    }


def _filters(pilot_env: dict, **overrides) -> Filters:
    base = {
        "run_id": pilot_env["run_id"],
        "scenario": "nominal",
        "plan_id": "nominal:dijkstra:None:0-0",
        "reference_plan": "nominal:dijkstra:None:0-0",
        "poi_id": "P1",
        "min_coverage": 0.8,
    }
    base.update(overrides)
    return Filters(**base)


def _http_call(
    url: str, *, method: str = "GET", body: bytes | None = None, content_type: str | None = None
) -> tuple[int, dict | list | str]:
    headers = {}
    if content_type is not None:
        headers["Content-Type"] = content_type
    req = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            ctype = resp.headers.get("Content-Type", "")
            return resp.status, json.loads(raw) if "json" in ctype else raw
    except HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, raw


def test_olap_shortlisting_and_selection(pilot_env: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    captured_schemas: list[dict] = []

    def fake_generate(prompt: str, *, schema: dict | None = None, max_tokens: int = 120) -> str:
        assert schema is not None
        captured_schemas.append(schema)
        if "indices" in schema["properties"]:
            return json.dumps({"indices": [0]})
        return json.dumps({"query": "comparacion", "scenario": None, "min_coverage": None})

    monkeypatch.setattr(cube_assistant, "generate", fake_generate)

    # Single QUERY_TERMS match ("frente a dijkstra") narrows enum to [match, "aclarar"]
    req_single = AssistantRequest(
        question="Compara cobertura y tiempo frente a Dijkstra",
        filters=_filters(pilot_env),
    )
    res_single = answer(pilot_env["db"], req_single, pilot_env["menu"], pilot_env["network"])
    assert captured_schemas[0]["properties"]["query"]["enum"] == ["comparacion", "aclarar"]
    assert res_single["query"] == "comparacion"
    assert res_single["rows"]
    assert res_single["charts"] == [("method", "delta_coverage_pp"), ("method", "delta_time_min")]
    assert res_single["interpretation"]

    # Zero QUERY_TERMS matches keeps full catalog + "aclarar"
    captured_schemas.clear()
    req_none = AssistantRequest(
        question="Resume el comportamiento del piloto",
        filters=_filters(pilot_env),
    )
    answer(pilot_env["db"], req_none, pilot_env["menu"], pilot_env["network"])
    assert captured_schemas[0]["properties"]["query"]["enum"] == [*list(DESCRIPTIONS), "aclarar"]

    # Multiple QUERY_TERMS matches ("traslape" + "estabilidad") keeps full catalog + "aclarar"
    captured_schemas.clear()
    req_multi = AssistantRequest(
        question="Compara traslape y estabilidad",
        filters=_filters(pilot_env),
    )
    answer(pilot_env["db"], req_multi, pilot_env["menu"], pilot_env["network"])
    assert captured_schemas[0]["properties"]["query"]["enum"] == [*list(DESCRIPTIONS), "aclarar"]


def test_olap_scenario_override_min_coverage_and_errors(
    pilot_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    responses: list[str] = []

    def fake_generate(prompt: str, *, schema: dict | None = None, max_tokens: int = 120) -> str:
        return responses.pop(0)

    monkeypatch.setattr(cube_assistant, "generate", fake_generate)

    # Scenario override + min_coverage injection on mas_rapido
    responses.extend(
        [
            json.dumps({"query": "mas_rapido", "scenario": "congestion", "min_coverage": 0.5}),
            json.dumps({"indices": [0]}),
        ]
    )
    res = answer(
        pilot_env["db"],
        AssistantRequest(
            question="¿Cuál es el plan más rápido en congestion con 50%?",
            filters=_filters(pilot_env, scenario="nominal", min_coverage=0.95),
        ),
        pilot_env["menu"],
        pilot_env["network"],
    )
    assert res["query"] == "mas_rapido"
    assert res["filters"]["scenario"] == "congestion"
    assert res["filters"]["min_coverage"] == 0.5
    assert len(res["rows"]) == 1
    assert res["rows"][0]["coverage"] >= 0.5

    # Invalid scenario override -> ValueError
    responses.append(
        json.dumps({"query": "cobertura", "scenario": "inventado", "min_coverage": None})
    )
    with pytest.raises(ValueError, match="El escenario solicitado no existe"):
        answer(
            pilot_env["db"],
            AssistantRequest(question="cobertura por metodo", filters=_filters(pilot_env)),
            pilot_env["menu"],
        )

    # "aclarar" -> ValueError redirecting to Metro dashboard
    responses.append(json.dumps({"query": "aclarar", "scenario": None, "min_coverage": None}))
    with pytest.raises(ValueError, match="histórico Metro"):
        answer(
            pilot_env["db"],
            AssistantRequest(
                question="¿Cuántos pasajeros tuvo el Metro en 2024?", filters=_filters(pilot_env)
            ),
            pilot_env["menu"],
        )

    # Malformed LLM JSON (ValidationError) -> ModelUnavailable
    responses.append("{malformed")
    with pytest.raises(ModelUnavailable, match="selección válida"):
        answer(
            pilot_env["db"],
            AssistantRequest(question="cobertura por metodo", filters=_filters(pilot_env)),
            pilot_env["menu"],
        )


def test_olap_empty_sql_result_skips_explain(
    pilot_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0

    def fake_generate(prompt: str, *, schema: dict | None = None, max_tokens: int = 120) -> str:
        nonlocal calls
        calls += 1
        return json.dumps({"query": "cambio_cobertura", "scenario": None, "min_coverage": None})

    monkeypatch.setattr(cube_assistant, "generate", fake_generate)
    res = answer(
        pilot_env["db"],
        AssistantRequest(
            question="Qué puntos ganaron o perdieron entre el plan y su referencia",
            filters=_filters(
                pilot_env,
                plan_id="nominal:dijkstra:None:0-0",
                reference_plan="nominal:dijkstra:None:0-0",
            ),
        ),
        pilot_env["menu"],
    )
    assert res["query"] == "cambio_cobertura"
    assert res["rows"] == []
    assert res["interpretation"] == "La consulta no devolvió filas para los filtros aplicados."
    assert calls == 1


def test_dijkstra_itinerary_departure_deadline_and_missing_network(
    pilot_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        cube_assistant,
        "generate",
        lambda *args, **kwargs: json.dumps({"indices": [0, 1]}),
    )
    network = pilot_env["network"]

    # Departure-time query via answer()
    res_dep = answer(
        pilot_env["db"],
        AssistantRequest(
            question="Desde Hospital Xoco hacia Metro Eugenia a las 07:00",
            filters=_filters(pilot_env),
        ),
        pilot_env["menu"],
        network,
    )
    assert res_dep["query"] == "itinerario"
    assert res_dep["filters"] == {"origen": "Hospital Xoco", "destino": "Metro Eugenia", "hora": 7}
    assert [row["node"] for row in res_dep["rows"]] == [1, 2, 2, 3]
    assert res_dep["route"]["access_s"] == 210
    assert res_dep["route"]["wait_s"] == 660
    assert res_dep["route"]["travel_s"] == 780
    assert res_dep["route"]["total_s"] == 1650
    assert res_dep["route"]["transfers"] == 1
    assert "Dijkstra minimizó" in res_dep["interpretation"]
    assert "caminata" in res_dep["interpretation"]

    # Arrival-deadline query invoking latest_departure()
    res_arr = route_answer(
        network, "Desde Hospital Xoco hacia Metro Eugenia, debo llegar antes de las 07:15"
    )
    assert res_arr["query"] == "itinerario"
    assert res_arr["filters"]["hora"] == 6
    assert res_arr["filters"]["salida"] == "06:47"
    assert res_arr["filters"]["hora_limite"] == "07:15"
    assert res_arr["filters"]["llegada_estimada"] == "07:15"
    assert "sal a más tardar a las 06:47" in res_arr["interpretation"]
    assert "Llegada estimada: 07:15" in res_arr["interpretation"]

    # Missing network raises ValueError
    with pytest.raises(ValueError, match="red de líneas"):
        answer(
            pilot_env["db"],
            AssistantRequest(
                question="Desde Hospital Xoco hacia Metro Eugenia a las 07:00",
                filters=_filters(pilot_env),
            ),
            pilot_env["menu"],
            network=None,
        )


def test_recommend_plan_criteria_thresholds_and_errors(
    pilot_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        cube_assistant,
        "generate",
        lambda *args, **kwargs: json.dumps({"indices": [0]}),
    )
    db_path = pilot_env["db"]
    run_id = pilot_env["run_id"]
    scenarios = sorted({row[2] for row in pilot_env["menu"]["plans"] if row[0] == run_id})

    with duckdb.connect(str(db_path), read_only=True) as db:
        expected_cov = db.execute(
            """SELECT plan_id FROM fact_plan
               WHERE run_id=? AND scenario='nominal' AND feasible=expected AND mean_time_s IS NOT NULL
               ORDER BY coverage DESC, mean_time_s, overlap_m, plan_id LIMIT 1""",
            [run_id],
        ).fetchone()[0]
        expected_time = db.execute(
            """SELECT plan_id FROM fact_plan
               WHERE run_id=? AND scenario='nominal' AND feasible=expected AND mean_time_s IS NOT NULL
               ORDER BY mean_time_s, coverage DESC, overlap_m, plan_id LIMIT 1""",
            [run_id],
        ).fetchone()[0]
        expected_overlap = db.execute(
            """SELECT plan_id FROM fact_plan
               WHERE run_id=? AND scenario='nominal' AND feasible=expected AND mean_time_s IS NOT NULL
               ORDER BY overlap_m, coverage DESC, mean_time_s, plan_id LIMIT 1""",
            [run_id],
        ).fetchone()[0]
        expected_thresh = db.execute(
            """SELECT plan_id FROM fact_plan
               WHERE run_id=? AND scenario='nominal' AND feasible=expected AND mean_time_s IS NOT NULL
                     AND coverage >= 0.8
               ORDER BY mean_time_s, coverage DESC, overlap_m, plan_id LIMIT 1""",
            [run_id],
        ).fetchone()[0]
        cierre_feasible = db.execute(
            """SELECT COUNT(*) FROM fact_plan
               WHERE run_id=? AND scenario='cierre' AND feasible=expected AND mean_time_s IS NOT NULL""",
            [run_id],
        ).fetchone()[0]

    # Default criterion: cobertura
    res_cov = answer(
        db_path,
        AssistantRequest(question="Recomienda un plan para el piloto", filters=_filters(pilot_env)),
        pilot_env["menu"],
    )
    assert res_cov["query"] == "plan_recomendado"
    assert res_cov["filters"]["criterio"] == "cobertura"
    assert expected_cov in res_cov["interpretation"]
    assert res_cov["rows"] and "stops_with_coverage" in res_cov["rows"][0]

    # Menor tiempo
    res_time = recommend_plan(
        db_path,
        AssistantRequest(
            question="Recomienda el plan con menor tiempo", filters=_filters(pilot_env)
        ),
        scenarios,
    )
    assert res_time["filters"]["criterio"] == "tiempo"
    assert expected_time in res_time["interpretation"]

    # Menor traslape
    res_overlap = recommend_plan(
        db_path,
        AssistantRequest(question="Elige una ruta con menor traslape", filters=_filters(pilot_env)),
        scenarios,
    )
    assert res_overlap["filters"]["criterio"] == "traslape"
    assert expected_overlap in res_overlap["interpretation"]

    # "al menos 80 %" threshold
    res_thresh = recommend_plan(
        db_path,
        AssistantRequest(
            question="Recomienda el plan más rápido con al menos 80 % de cobertura",
            filters=_filters(pilot_env),
        ),
        scenarios,
    )
    assert res_thresh["filters"]["cobertura_minima_pct"] == 80.0
    assert expected_thresh in res_thresh["interpretation"]

    # Threshold > 100 % raises ValueError
    with pytest.raises(ValueError, match="entre 0 y 100"):
        recommend_plan(
            db_path,
            AssistantRequest(
                question="Recomienda un plan con al menos 105 % de cobertura",
                filters=_filters(pilot_env),
            ),
            scenarios,
        )

    # Infeasible scenario/threshold raises ValueError
    assert cierre_feasible == 0
    with pytest.raises(ValueError, match="no tiene planes factibles"):
        recommend_plan(
            db_path,
            AssistantRequest(
                question="Recomienda un plan en cierre con al menos 99.9 % de cobertura",
                filters=_filters(pilot_env),
            ),
            scenarios,
        )
    with pytest.raises(ValueError, match="no tiene planes factibles"):
        recommend_plan(
            db_path,
            AssistantRequest(
                question="Recomienda un plan en cierre",
                filters=_filters(pilot_env),
            ),
            scenarios,
        )

    # Invalid scenario raises ValueError
    with pytest.raises(ValueError, match="El escenario solicitado no existe"):
        recommend_plan(
            db_path,
            AssistantRequest(
                question="Recomienda un plan",
                filters=_filters(pilot_env, scenario="desconocido"),
            ),
            scenarios,
        )


def test_safe_degradation_when_ollama_unavailable(
    pilot_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    facts = ["Hecho 1.", "Hecho 2.", "Hecho 3."]

    # explain() fallback when generate raises ModelUnavailable
    monkeypatch.setattr(
        cube_assistant,
        "generate",
        lambda *args, **kwargs: (_ for _ in ()).throw(ModelUnavailable("Ollama caído")),
    )
    assert explain("¿Qué pasó?", facts) == "Hecho 2. Hecho 3."

    # route_answer still completes when Ollama is unreachable
    route_res = route_answer(
        pilot_env["network"], "Desde Hospital Xoco hacia Metro Eugenia a las 07:00"
    )
    assert route_res["query"] == "itinerario"
    assert "caminata" in route_res["interpretation"]
    assert "transbordo" in route_res["interpretation"]

    # recommend_plan still completes when Ollama is unreachable
    scenarios = sorted(
        {row[2] for row in pilot_env["menu"]["plans"] if row[0] == pilot_env["run_id"]}
    )
    rec_res = recommend_plan(
        pilot_env["db"],
        AssistantRequest(question="Recomienda un plan", filters=_filters(pilot_env)),
        scenarios,
    )
    assert rec_res["query"] == "plan_recomendado"
    assert "Se recomienda el plan" in rec_res["interpretation"]

    # OLAP answer with QUERY_TERMS match degrades cleanly to DuckDB when Ollama is unavailable
    fb_res = answer(
        pilot_env["db"],
        AssistantRequest(question="cobertura por metodo", filters=_filters(pilot_env)),
        pilot_env["menu"],
        pilot_env["network"],
    )
    assert fb_res["query"] == "cobertura"
    assert "Ollama no disponible" in fb_res["note"]

    # Ambiguous OLAP answer without QUERY_TERMS match raises ModelUnavailable cleanly
    with pytest.raises(ModelUnavailable):
        answer(
            pilot_env["db"],
            AssistantRequest(question="Resume el comportamiento del piloto", filters=_filters(pilot_env)),
            pilot_env["menu"],
            pilot_env["network"],
        )

    # explain() fallback on invalid JSON (ValidationError)
    monkeypatch.setattr(cube_assistant, "generate", lambda *args, **kwargs: "{bad json")
    assert explain("¿Qué pasó?", facts) == "Hecho 2. Hecho 3."


def test_dashboard_http_server_endpoints_and_assistant_statuses(
    pilot_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    # Provide service_network via a temp file next to pilot.duckdb
    network_path = pilot_env["db"].parent / "red.json"
    network_path.write_text(pilot_env["network"].model_dump_json(), encoding="utf-8")

    thread = threading.Thread(
        target=serve,
        args=(pilot_env["db"], port),
        kwargs={"service_database": pilot_env["service_db"], "service_network": network_path},
        daemon=True,
    )
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            status, _ = _http_call(f"{base_url}/api/menu")
            if status == 200:
                break
        except OSError:
            time.sleep(0.05)
    else:
        pytest.fail("El servidor de pruebas no respondió a tiempo.")

    # GET endpoints
    status_root, html = _http_call(f"{base_url}/")
    assert status_root == 200 and "Consultas de movilidad" in html

    status_menu, menu = _http_call(f"{base_url}/api/menu")
    assert status_menu == 200
    assert menu["service_available"] is True
    assert len(menu["route_places"]) == 3

    status_query, rows = _http_call(
        f"{base_url}/api/query?query=cobertura&run_id={pilot_env['run_id']}&scenario=nominal"
    )
    assert status_query == 200 and len(rows) > 0

    status_service, svc = _http_call(f"{base_url}/api/service?hour=7")
    assert status_service == 200 and len(svc) == 2

    status_404, _ = _http_call(f"{base_url}/no-existe")
    assert status_404 == 404

    filters_dict = _filters(pilot_env).model_dump()

    # POST /api/assistant 200 (itinerary + mocked OLAP)
    monkeypatch.setattr(
        cube_assistant,
        "generate",
        lambda prompt, *, schema=None, max_tokens=120: json.dumps(
            {"indices": [0]}
            if schema and "indices" in schema["properties"]
            else {"query": "cobertura", "scenario": None, "min_coverage": None}
        ),
    )
    status_it, body_it = _http_call(
        f"{base_url}/api/assistant",
        method="POST",
        body=json.dumps(
            {
                "question": "Desde Hospital Xoco hacia Metro Eugenia a las 07:00",
                "filters": filters_dict,
            }
        ).encode(),
        content_type="application/json",
    )
    assert status_it == 200 and body_it["query"] == "itinerario"

    status_olap, body_olap = _http_call(
        f"{base_url}/api/assistant",
        method="POST",
        body=json.dumps({"question": "cobertura por metodo", "filters": filters_dict}).encode(),
        content_type="application/json",
    )
    assert status_olap == 200 and body_olap["query"] == "cobertura"

    # POST /api/assistant 400 (invalid JSON / oversized > 8192)
    status_bad, err_bad = _http_call(
        f"{base_url}/api/assistant",
        method="POST",
        body=b"{not-json",
        content_type="application/json",
    )
    assert status_bad == 400 and "error" in err_bad

    status_big, err_big = _http_call(
        f"{base_url}/api/assistant",
        method="POST",
        body=b"x" * 9000,
        content_type="application/json",
    )
    assert status_big == 400 and "8 KB" in err_big["error"]

    # POST /api/assistant degrades cleanly to DuckDB when QUERY_TERMS matches even if Ollama is down
    monkeypatch.setattr(
        cube_assistant,
        "generate",
        lambda *args, **kwargs: (_ for _ in ()).throw(ModelUnavailable("Ollama sin respuesta")),
    )
    status_fb, body_fb = _http_call(
        f"{base_url}/api/assistant",
        method="POST",
        body=json.dumps({"question": "cobertura por metodo", "filters": filters_dict}).encode(),
        content_type="application/json",
    )
    assert status_fb == 200 and body_fb["query"] == "cobertura" and "Ollama no disponible" in body_fb["note"]

    # POST /api/assistant returns 503 when Ollama is down and no QUERY_TERMS shortcut matches
    status_503, err_503 = _http_call(
        f"{base_url}/api/assistant",
        method="POST",
        body=json.dumps({"question": "Resume el comportamiento del piloto", "filters": filters_dict}).encode(),
        content_type="application/json",
    )
    assert status_503 == 503 and "Ollama" in err_503["error"]

    # Recommend natural phrasing ("Recomienda el mejor plan...")
    status_rec, body_rec = _http_call(
        f"{base_url}/api/assistant",
        method="POST",
        body=json.dumps({"question": "Recomienda el mejor plan en nominal", "filters": filters_dict}).encode(),
        content_type="application/json",
    )
    assert status_rec == 200 and body_rec["query"] == "plan_recomendado"

    # GET /api/sensitivity
    status_sens, body_sens = _http_call(
        f"{base_url}/api/sensitivity?run_id={pilot_env['run_id']}&scenario=nominal"
    )
    assert status_sens == 200
    assert "urban_priority" in body_sens and "seed_stability" in body_sens

    # Conversational guide with history + executable actions
    status_guide, body_guide = _http_call(
        f"{base_url}/api/assistant",
        method="POST",
        body=json.dumps({
            "question": "Guíame y propón pruebas para ejecutar en el mapa",
            "filters": filters_dict,
            "history": [{"role": "user", "text": "Hola"}],
        }).encode(),
        content_type="application/json",
    )
    assert status_guide == 200
    assert body_guide["query"] == "guia_interactiva"
    assert len(body_guide.get("actions", [])) >= 1
