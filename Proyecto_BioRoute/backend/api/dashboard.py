"""Tablero local para explorar consultas OLAP sin exponer archivos de datos."""

import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import duckdb
from pydantic import ValidationError

from backend.analytics.queries import SQL, Filters, query_cube
from backend.analytics.sensitivity import seed_stability_summary, urban_priority_sensitivity
from backend.analytics.service_query import ServiceNetwork, query_service_cube, service_choices
from backend.api.cube_assistant import AssistantRequest, ModelUnavailable, answer
from backend.api.ridership_dashboard import choices as metro_choices
from backend.sources.ridership_queries import RidershipFilters, query_ridership
from frontend import ASSETS, decorate


def choices(database: Path, service_database: Path | None = None) -> dict:
    with duckdb.connect(str(database), read_only=True) as db:
        plans = db.execute("""
            SELECT run_id, plan_id, scenario, method, time_band FROM fact_plan
            ORDER BY run_id, scenario, method, plan_id
        """).fetchall()
        pois = db.execute(
            "SELECT run_id, poi_id, name FROM dim_poi ORDER BY run_id, name"
        ).fetchall()
        runs = db.execute("""
            SELECT run_id, manifest->'config'->>'demand_basis',
                   manifest->'config'->>'walk_access_equivalent_m',
                   manifest->'config'->>'access_profile'
            FROM dim_run ORDER BY run_id
        """).fetchall()
    service = service_choices(service_database) if service_database and service_database.is_file() else None
    return {
        "plans": plans,
        "pois": pois,
        "queries": list(SQL),
        "runs": runs,
        "service_available": service is not None,
        "service_lines": service["lines"] if service else [],
        "service_hours": service["hours"] if service else [],
    }


def serve(
    database: Path,
    port: int,
    comparison: Path | None = None,
    service_database: Path | None = None,
    service_network: Path | None = None,
    sandbox: Path | None = None,
    metro_database: Path | None = None,
) -> None:
    index = decorate((ASSETS / "dashboard.html").read_text(encoding="utf-8"), "asistente", "Piloto guardado").encode()
    sandbox_page = sandbox.read_bytes() if sandbox and sandbox.is_file() else None
    menu = choices(database, service_database=service_database)
    comparison_page = decorate(comparison.read_text(encoding="utf-8"), "comparar", "Corridas archivadas").encode() if comparison else None
    metro_menu = metro_choices(metro_database) if metro_database and metro_database.is_file() else None
    metro_html = (ASSETS / "ridership_dashboard.html").read_text(encoding="utf-8")
    if metro_menu:
        metro_html = metro_html.replace("'/api/", "'/api/metro/")
    else:
        metro_html = ('<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                      '<title>Afluencia del Metro</title><header><h1>Afluencia histórica del Metro</h1>'
                      '<p>Inicia BioRoute con la base histórica mediante <code>--metro-db</code> para consultar series reales.</p></header>')
    metro_page = decorate(metro_html, "metro", "Datos históricos").encode()
    network = ServiceNetwork.model_validate_json(service_network.read_bytes()) if service_network else None
    menu["comparison_available"] = comparison_page is not None
    menu["route_places"] = sorted(network.places.values()) if network else []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            if self.path != "/api/assistant":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            status = HTTPStatus.OK
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 8192:
                    raise ValueError("La solicitud está vacía o supera 8 KB.")
                question = AssistantRequest.model_validate_json(self.rfile.read(size))
                result = answer(database, question, menu, network)
            except (ValueError, ValidationError) as exc:
                status, result = HTTPStatus.BAD_REQUEST, {"error": str(exc)}
            except ModelUnavailable as exc:
                status, result = HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(exc)}
            except duckdb.Error:
                status = HTTPStatus.INTERNAL_SERVER_ERROR
                result = {"error": "DuckDB no pudo ejecutar la consulta del piloto."}
            body = json.dumps(result, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            url = urlsplit(self.path)
            status = HTTPStatus.OK
            media = "application/json; charset=utf-8"
            if url.path == "/":
                body = index
                media = "text/html; charset=utf-8"
            elif url.path == "/sandbox" and sandbox_page is not None:
                body = sandbox_page
                media = "text/html; charset=utf-8"
            elif url.path == "/metro":
                body = metro_page
                media = "text/html; charset=utf-8"
            elif url.path == "/api/metro/menu" and metro_menu is not None:
                body = json.dumps(metro_menu, ensure_ascii=False).encode()
            elif url.path == "/api/metro/query" and metro_menu is not None:
                try:
                    params = {key: values[-1] for key, values in parse_qs(url.query).items()}
                    name = params.pop("query")
                    result = query_ridership(metro_database, name, RidershipFilters(**params))
                    body = json.dumps(result, ensure_ascii=False).encode()
                except (KeyError, ValueError, ValidationError) as exc:
                    status = HTTPStatus.BAD_REQUEST
                    body = json.dumps({"error": str(exc)}, ensure_ascii=False).encode()
            elif url.path == "/comparacion" and comparison_page is not None:
                body = comparison_page
                media = "text/html; charset=utf-8"
            elif url.path == "/api/menu":
                body = json.dumps(menu, ensure_ascii=False).encode()
            elif url.path == "/api/query":
                try:
                    params = {k: v[-1] for k, v in parse_qs(url.query).items()}
                    name = params.pop("query")
                    records = query_cube(database, name, Filters(**params))
                    body = json.dumps(records, ensure_ascii=False).encode()
                except (KeyError, ValueError, ValidationError) as exc:
                    status = HTTPStatus.BAD_REQUEST
                    body = json.dumps({"error": str(exc)}, ensure_ascii=False).encode()
            elif url.path == "/api/service" and service_database and service_database.is_file():
                try:
                    params = {k: v[-1] for k, v in parse_qs(url.query).items()}
                    line = params.get("line") or None
                    hour = int(params["hour"]) if params.get("hour") else None
                    records = query_service_cube(service_database, line=line, hour=hour)
                    body = json.dumps(records, ensure_ascii=False).encode()
                except ValueError as exc:
                    status = HTTPStatus.BAD_REQUEST
                    body = json.dumps({"error": str(exc)}, ensure_ascii=False).encode()
            elif url.path == "/api/sensitivity":
                try:
                    params = {k: v[-1] for k, v in parse_qs(url.query).items()}
                    run_id = params.get("run_id") or ""
                    scenario = params.get("scenario") or "nominal"
                    valid_runs = {r[0] for r in menu["runs"]}
                    if run_id not in valid_runs:
                        raise ValueError("Corrida desconocida.")
                    payload = {
                        "urban_priority": urban_priority_sensitivity(database, run_id, scenario),
                        "seed_stability": seed_stability_summary(database, run_id, scenario),
                    }
                    body = json.dumps(payload, ensure_ascii=False).encode()
                except ValueError as exc:
                    status = HTTPStatus.BAD_REQUEST
                    body = json.dumps({"error": str(exc)}, ensure_ascii=False).encode()
            else:
                status = HTTPStatus.NOT_FOUND
                body = b'{"error":"Recurso desconocido"}'
            self.send_response(status)
            self.send_header("Content-Type", media)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Tablero local: http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--comparison", type=Path)
    parser.add_argument("--service-db", type=Path, help="Base DuckDB con cube_service (oferta y demanda horaria).")
    parser.add_argument("--service-network", type=Path, help="Red JSON exportada por el planificador.")
    parser.add_argument("--sandbox", type=Path, default=Path("outputs/planificador_rutas_bj.html"))
    parser.add_argument("--metro-db", type=Path, default=Path("data/processed/historico.duckdb"))
    args = parser.parse_args()
    example = Path("outputs/red_lineas_bj/red_ejemplo.json")
    network = args.service_network or (example if example.is_file() else None)
    serve(args.database, args.port, args.comparison, service_database=args.service_db,
          service_network=network, sandbox=args.sandbox, metro_database=args.metro_db)


if __name__ == "__main__":
    main()
