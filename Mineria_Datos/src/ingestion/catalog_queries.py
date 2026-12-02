"""Consultas parametrizadas del catálogo espacial de Benito Juárez."""

import argparse
import json
import re
from pathlib import Path
from typing import Any, Literal

import duckdb
from pydantic import BaseModel, ConfigDict, Field


class CatalogFilters(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    kind: Literal[
        "hospital", "escuela_publica", "escuela_privada", "metro", "metrobus"
    ] | None = None
    term: str | None = Field(default=None, min_length=1, max_length=80)
    limit: int = Field(default=20, ge=1, le=100)


SQL = {
    "conteo_poi": """
        SELECT kind, count(*) AS records, count(DISTINCT source) AS sources,
               sum(weight) AS total_weight
        FROM dim_poi WHERE ($kind IS NULL OR kind=$kind)
        GROUP BY kind ORDER BY kind
    """,
    "conteo_transporte": """
        SELECT kind, count(*) AS records, count(DISTINCT source) AS sources
        FROM dim_stop_candidate WHERE ($kind IS NULL OR kind=$kind)
        GROUP BY kind ORDER BY kind
    """,
    "buscar_poi": """
        SELECT record_id, name, kind, source, access_verified
        FROM dim_poi
        WHERE ($kind IS NULL OR kind=$kind)
          AND ($term IS NULL OR contains(lower(name), lower($term)))
        ORDER BY kind, name, record_id LIMIT $limit
    """,
    "buscar_transporte": """
        SELECT record_id, name, kind, source, access_verified
        FROM dim_stop_candidate
        WHERE ($kind IS NULL OR kind=$kind)
          AND ($term IS NULL OR contains(lower(name), lower($term)))
        ORDER BY kind, name, record_id LIMIT $limit
    """,
}


def query_catalog(database: Path, name: str, filters: CatalogFilters) -> list[dict[str, Any]]:
    if name not in SQL:
        raise ValueError(f"Consulta de catálogo desconocida: {name}")
    required = set(re.findall(r"\$(\w+)", SQL[name]))
    values = filters.model_dump(include=required)
    with duckdb.connect(str(database), read_only=True) as db:
        table = "dim_stop_candidate" if name in {"conteo_transporte", "buscar_transporte"} else "dim_poi"
        if not db.execute("SELECT 1 FROM information_schema.tables WHERE table_name=?", [table]).fetchone():
            raise ValueError("El catálogo geoespacial no contiene la tabla requerida.")
        cursor = db.execute(SQL[name], values)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("query", choices=SQL)
    parser.add_argument("--kind")
    parser.add_argument("--term")
    parser.add_argument("--limit", type=int, default=20)
    args = vars(parser.parse_args())
    database, name = args.pop("database"), args.pop("query")
    print(json.dumps(query_catalog(database, name, CatalogFilters(**args)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
