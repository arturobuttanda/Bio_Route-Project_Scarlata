"""Tablero local para explorar consultas OLAP sin exponer archivos de datos."""

import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import duckdb
from pydantic import ValidationError

from src.simulation.queries import SQL, Filters, query_cube


def choices(database: Path) -> dict:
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
    return {"plans": plans, "pois": pois, "queries": list(SQL), "runs": runs}


def serve(database: Path, port: int, comparison: Path | None = None) -> None:
    index = Path(__file__).with_name("dashboard.html").read_bytes()
    menu = choices(database)
    comparison_page = comparison.read_bytes() if comparison else None
    menu["comparison_available"] = comparison_page is not None

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            url = urlsplit(self.path)
            status = HTTPStatus.OK
            media = "application/json; charset=utf-8"
            if url.path == "/":
                body = index
                media = "text/html; charset=utf-8"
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
            else:
                status = HTTPStatus.NOT_FOUND
                body = b'{"error":"Recurso desconocido"}'
            self.send_response(status)
            self.send_header("Content-Type", media)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Tablero local: http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--comparison", type=Path)
    args = parser.parse_args()
    serve(args.database, args.port, args.comparison)


if __name__ == "__main__":
    main()
