"""Tablero local del cubo de afluencia histórica del Metro CDMX."""

import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import duckdb
from pydantic import ValidationError

from backend.sources.ridership_queries import SQL, RidershipFilters, query_ridership


def choices(database: Path) -> dict[str, list[str]]:
    with duckdb.connect(str(database), read_only=True) as db:
        snapshots = [
            row[0]
            for row in db.execute("SELECT snapshot FROM ridership_snapshot ORDER BY snapshot DESC").fetchall()
        ]
    return {"snapshots": snapshots, "queries": list(SQL)}


def serve(database: Path, port: int) -> None:
    index = (Path(__file__).resolve().parents[2] / "frontend" / "ridership_dashboard.html").read_bytes()
    menu = choices(database)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            url = urlsplit(self.path)
            status = HTTPStatus.OK
            media = "application/json; charset=utf-8"
            if url.path == "/":
                body = index
                media = "text/html; charset=utf-8"
            elif url.path == "/api/menu":
                body = json.dumps(menu, ensure_ascii=False).encode()
            elif url.path == "/api/query":
                try:
                    params = {key: values[-1] for key, values in parse_qs(url.query).items()}
                    name = params.pop("query")
                    for optional in ("year", "month", "line", "limit"):
                        if params.get(optional) == "":
                            params.pop(optional)
                    result = query_ridership(database, name, RidershipFilters(**params))
                    body = json.dumps(result, ensure_ascii=False).encode()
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
        print(f"Tablero histórico local: http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    serve(args.database, args.port)


if __name__ == "__main__":
    main()
