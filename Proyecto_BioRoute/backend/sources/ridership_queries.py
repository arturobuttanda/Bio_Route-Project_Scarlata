"""Consultas analíticas permitidas para el cubo histórico del Metro."""

import argparse
import json
import re
from pathlib import Path
from typing import Any

import duckdb
from pydantic import BaseModel, ConfigDict, Field


class RidershipFilters(BaseModel):
    model_config = ConfigDict(frozen=True)
    snapshot: str
    year: int | None = Field(default=None, ge=2000, le=2099)
    month: int | None = Field(default=None, ge=1, le=12)
    line: str | None = None
    limit: int = Field(default=20, ge=1, le=100)


# Normalize against daily facts so alternate spellings cannot double-count a station-day.
# Conflicting rider totals for a normalized key follow the ETL's exclusion policy.
CANONICAL = """
    WITH daily AS (
        SELECT day, line, station, min(riders) AS riders
        FROM (
            SELECT day, riders,
                   CASE WHEN regexp_full_match(strip_accents(upper(trim(line))),
                                               'LINEA[[:space:]]*[0-9AB]+')
                        THEN 'Línea ' || regexp_extract(upper(trim(line)), '[0-9AB]+$')
                        ELSE trim(line) END AS line,
                   trim(station) AS station
            FROM fact_ridership WHERE snapshot=$snapshot
        )
        GROUP BY day, line, station
        HAVING min(riders)=max(riders)
    ), normalized_month AS (
        SELECT date_trunc('month', day)::DATE AS month, line, station,
               sum(riders) AS riders, count(*) AS reported_days
        FROM daily GROUP BY ALL
    ), normalized_year AS (
        SELECT year(day) AS year, line, station, count(*) AS days,
               count(DISTINCT month(day)) AS months, avg(riders) AS mean_daily,
               avg(riders) FILTER (WHERE isodow(day)>=6)
                 / NULLIF(avg(riders) FILTER (WHERE isodow(day)<6),0) AS weekend_ratio,
               stddev_pop(riders)/NULLIF(avg(riders),0) AS variation,
               count(*) FILTER (WHERE riders=0) AS zero_days
        FROM daily GROUP BY ALL
    )
"""


SQL = {
    "tendencia_mensual": """
        SELECT year(month) AS year, month(month) AS month, sum(riders) AS riders
        FROM normalized_month WHERE ($line IS NULL OR line=$line)
          AND ($year IS NULL OR year(month)=$year)
        GROUP BY year(month), month(month) ORDER BY year, month
    """,
    "totales_linea": """
        SELECT line, sum(riders) AS riders, sum(reported_days) AS station_days,
               sum(riders)/sum(reported_days) AS mean_per_station_day
        FROM normalized_month WHERE ($year IS NULL OR year(month)=$year)
          AND ($month IS NULL OR month(month)=$month)
        GROUP BY line ORDER BY riders DESC, line LIMIT $limit
    """,
    "ranking_estaciones": """
        SELECT line, station, sum(riders) AS riders, sum(reported_days) AS station_days,
               sum(riders)/sum(reported_days) AS mean_per_station_day
        FROM normalized_month WHERE ($year IS NULL OR year(month)=$year)
          AND ($month IS NULL OR month(month)=$month)
          AND ($line IS NULL OR line=$line)
        GROUP BY line, station ORDER BY riders DESC, line, station LIMIT $limit
    """,
    "perfil_anual": """
        SELECT line, station, days, months, mean_daily, weekend_ratio, variation, zero_days
        FROM normalized_year WHERE year=$year
          AND ($line IS NULL OR line=$line)
        ORDER BY mean_daily DESC, line, station LIMIT $limit
    """,
}


def query_ridership(
    database: Path, name: str, filters: RidershipFilters
) -> list[dict[str, Any]]:
    if name not in SQL:
        raise ValueError(f"Consulta histórica desconocida: {name}")
    if name == "perfil_anual" and filters.year is None:
        raise ValueError("La consulta perfil_anual requiere el filtro year.")
    values = filters.model_dump()
    statement = CANONICAL + SQL[name]
    required = set(re.findall(r"\$(\w+)", statement))
    if any(values[key] is None for key in required if key not in {"year", "month", "line"}):
        raise ValueError(f"Falta filtro requerido para {name}.")
    if values["line"]:
        match = re.fullmatch(r"l[ií]nea\s*([0-9]+|[ab])", values["line"].strip(), re.IGNORECASE)
        if match:
            values["line"] = f"Línea {match[1].upper()}"
    with duckdb.connect(str(database), read_only=True) as db:
        if not db.execute(
            "SELECT 1 FROM ridership_snapshot WHERE snapshot=?", [filters.snapshot]
        ).fetchone():
            raise ValueError("Instantánea histórica desconocida.")
        cursor = db.execute(statement, {key: values[key] for key in required})
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("query", choices=SQL)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--year", type=int)
    parser.add_argument("--month", type=int)
    parser.add_argument("--line")
    parser.add_argument("--limit", type=int, default=20)
    args = vars(parser.parse_args())
    database, name = args.pop("database"), args.pop("query")
    print(json.dumps(query_ridership(database, name, RidershipFilters(**args)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
