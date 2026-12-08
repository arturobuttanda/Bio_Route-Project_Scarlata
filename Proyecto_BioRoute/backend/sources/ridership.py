"""ETL histórico de afluencia simple del Metro de CDMX."""

import argparse
import codecs
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
from pydantic import BaseModel


class RidershipAudit(BaseModel):
    source_url: str
    sha256: str
    input_bytes: int
    encoding: str
    input_rows: int
    invalid_rows: int
    duplicate_rows: int
    conflict_rows: int
    accepted_rows: int
    first_date: str
    last_date: str
    station_line_pairs: int
    scope: str = "Red del Metro de Ciudad de México"
    text_normalization: str = "Reparación reversible de UTF-8 decodificado como Latin-1"


def _repair_mojibake(value: str | None) -> str | None:
    """Repara texto UTF-8 que una publicación haya decodificado como Latin-1."""
    if value is None or not any(marker in value for marker in ("Ã", "Â", "â")):
        return value
    try:
        return value.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return value


def _encoding(source: Path) -> str:
    decoder = codecs.getincrementaldecoder("utf-8-sig")()
    try:
        with source.open("rb") as stream:
            for chunk in iter(lambda: stream.read(256 * 1024), b""):
                decoder.decode(chunk)
            decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        return "cp1252"
    return "utf-8-sig"


def load_ridership(source: Path, database: Path, source_url: str) -> RidershipAudit:
    """Carga una instantánea versionada. Conflictos en la misma clave quedan excluidos."""
    if source.resolve() == database.resolve():
        raise ValueError("Entrada y base de datos deben ser archivos distintos.")
    with source.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    encoding = _encoding(source)
    database.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp, duckdb.connect(str(database)) as db:
        db.create_function("repair_mojibake", _repair_mojibake, ["VARCHAR"], "VARCHAR", null_handling="special")
        csv_path = source
        if encoding == "cp1252":
            csv_path = Path(temp) / "decoded.csv"
            with (
                source.open(encoding=encoding, newline="") as raw,
                csv_path.open("w", encoding="utf-8", newline="") as target,
            ):
                for line in raw:
                    target.write(line)
        db.execute("BEGIN")
        db.execute(
            """
            CREATE TEMP TABLE incoming AS
            SELECT coalesce(try_strptime(trim(fecha), '%Y-%m-%d'),
                            try_strptime(trim(fecha), '%d/%m/%Y'))::DATE AS day,
                   nullif(trim(repair_mojibake(trim(linea))), '') AS line,
                   nullif(trim(repair_mojibake(trim(estacion))), '') AS station,
                   CASE WHEN regexp_full_match(trim(afluencia), '[0-9]+')
                        THEN try_cast(trim(afluencia) AS BIGINT) END AS riders
            FROM read_csv(?, header=true, all_varchar=true)
        """,
            [str(csv_path)],
        )
        db.execute("""
            CREATE TEMP TABLE grouped AS
            SELECT day, line, station, min(riders) AS riders, count(*) AS n,
                   min(riders) <> max(riders) AS conflict
            FROM incoming WHERE day IS NOT NULL AND line IS NOT NULL
              AND station IS NOT NULL AND riders IS NOT NULL
            GROUP BY day, line, station
        """)
        total = db.execute("SELECT count(*) FROM incoming").fetchone()[0]
        valid, conflicts, duplicates, accepted, start, end, pairs = db.execute("""
            SELECT coalesce(sum(n), 0), coalesce(sum(n) FILTER (WHERE conflict), 0),
                   coalesce(sum(n-1) FILTER (WHERE NOT conflict), 0),
                   count(*) FILTER (WHERE NOT conflict), min(day) FILTER (WHERE NOT conflict),
                   max(day) FILTER (WHERE NOT conflict),
                   count(DISTINCT (line, station)) FILTER (WHERE NOT conflict)
            FROM grouped
        """).fetchone()
        if not accepted or total != total - valid + conflicts + duplicates + accepted:
            raise ValueError("El ETL no produjo un conjunto válido y conciliado.")
        audit = RidershipAudit(
            source_url=source_url,
            sha256=digest,
            input_bytes=source.stat().st_size,
            encoding=encoding,
            input_rows=total,
            invalid_rows=total - valid,
            conflict_rows=conflicts,
            duplicate_rows=duplicates,
            accepted_rows=accepted,
            first_date=start.isoformat(),
            last_date=end.isoformat(),
            station_line_pairs=pairs,
        )
        db.execute("""
            CREATE TABLE IF NOT EXISTS ridership_snapshot (
                snapshot VARCHAR PRIMARY KEY, audit JSON NOT NULL
            );
            CREATE TABLE IF NOT EXISTS fact_ridership (
                snapshot VARCHAR, day DATE, line VARCHAR, station VARCHAR, riders BIGINT,
                PRIMARY KEY(snapshot,day,line,station)
            );
            CREATE OR REPLACE VIEW station_month AS
            SELECT snapshot, date_trunc('month',day)::DATE AS month, line, station,
                   sum(riders) AS riders, count(*) AS reported_days, avg(riders) AS daily_mean
            FROM fact_ridership GROUP BY ALL;
            CREATE OR REPLACE VIEW station_year AS
            SELECT snapshot, year(day) AS year, line, station,
                   count(*) AS days, count(DISTINCT month(day)) AS months,
                   sum(riders) AS riders, avg(riders) AS mean_daily,
                   avg(riders) FILTER (WHERE isodow(day)>=6)
                     / NULLIF(avg(riders) FILTER (WHERE isodow(day)<6),0) AS weekend_ratio,
                   stddev_pop(riders)/NULLIF(avg(riders),0) AS variation,
                   count(*) FILTER (WHERE riders=0) AS zero_days
            FROM fact_ridership GROUP BY ALL;
            CREATE OR REPLACE VIEW ridership_lattice AS
            SELECT snapshot, month, line, station,
                   grouping_id(month,line,station) AS grouping_level,
                   sum(riders) AS riders, sum(reported_days) AS station_days,
                   sum(riders)/sum(reported_days) AS mean_per_station_day
            FROM station_month GROUP BY snapshot, CUBE(month,line,station);
        """)
        db.execute("DELETE FROM fact_ridership WHERE snapshot=?", [digest])
        db.execute(
            "INSERT INTO fact_ridership SELECT ?, day, line, station, riders FROM grouped WHERE NOT conflict",
            [digest],
        )
        db.execute(
            "INSERT OR REPLACE INTO ridership_snapshot VALUES (?,?)",
            [digest, audit.model_dump_json()],
        )
        db.execute("COMMIT")
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("database", type=Path)
    parser.add_argument("--source-url", required=True)
    args = parser.parse_args()
    report = load_ridership(args.source, args.database, args.source_url)
    output = args.database.with_name(f"afluencia_{report.sha256[:12]}_summary.json")
    output.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    print(report.model_dump_json())


if __name__ == "__main__":
    main()
