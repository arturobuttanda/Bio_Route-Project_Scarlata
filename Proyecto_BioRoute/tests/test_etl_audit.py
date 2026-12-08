from pathlib import Path

import duckdb

from backend.sources.catalog import read_catalog
from backend.sources.ridership import load_ridership


def test_ridership_snapshot_reconciles_and_reloads(tmp_path: Path) -> None:
    source = tmp_path / "metro.csv"
    source.write_text(
        "fecha,linea,estacion,afluencia\n"
        "2026-01-01,L1,Estación,10\n"
        "2026-01-01,L1,Estación,10\n"
        "2026-01-02,L1,Estación,11\n"
        "2026-01-02,L1,Estación,12\n"
        "2026-01-03,L1,Estación,-1\n"
        "04/01/2026,L1,Estación,0\n",
        encoding="cp1252",
    )
    database = tmp_path / "test.duckdb"
    audit = load_ridership(source, database, "fixture")
    assert audit == load_ridership(source, database, "fixture")
    assert (
        audit.input_rows,
        audit.accepted_rows,
        audit.duplicate_rows,
        audit.conflict_rows,
        audit.invalid_rows,
    ) == (6, 2, 1, 2, 1)
    with duckdb.connect(str(database), read_only=True) as db:
        assert db.execute("SELECT riders, reported_days FROM station_month").fetchone() == (10, 2)


def test_catalog_reconciles_exclusions(tmp_path: Path) -> None:
    source = tmp_path / "stops.txt"
    source.write_text(
        "stop_id,stop_name,stop_lon,stop_lat\na,A,-99.1,19.4\na,A,-99.1,19.4\nb,B,,\nc,C,-100,20\n",
        encoding="utf-8",
    )
    catalog = read_catalog(source, "metro", "fixture", (-99.2, 19.3, -99.0, 19.5))
    assert catalog.audit.input_rows == 4
    assert catalog.audit.accepted_rows == 1
    assert catalog.audit.excluded_by_reason == {
        "duplicado_exacto": 1,
        "coordenadas_ausentes": 1,
        "fuera_de_ventana": 1,
    }
