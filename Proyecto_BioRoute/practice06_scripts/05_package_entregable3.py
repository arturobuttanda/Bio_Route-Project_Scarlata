"""Práctica 6 - Entregable 3: Empaqueta por separado Datos Originales, BD Histórica y Código Fuente.
Cumple estrictamente la regla de la plataforma: NO subir un solo ZIP ni archivos vacíos/basura.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

P06_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = P06_DIR / "entregables" / "03_Datos_y_Codigo"
OUT_DIR.mkdir(parents=True, exist_ok=True)
PROJ_DIR = P06_DIR.parent.parent / "Data_Mining_Project" / "Mineria_Datos"

IGNORE_PARTS = {"__pycache__", ".venv", ".git", ".pytest_cache", ".ruff_cache", ".vscode"}


def make_zip(zip_path: Path, files: list[tuple[Path, str]]) -> None:
    count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for src, arc in files:
            if src.is_file() and src.stat().st_size > 0 and not (IGNORE_PARTS & set(src.parts)):
                z.write(src, arcname=arc)
                count += 1
    size_mb = zip_path.stat().st_size / (1024 * 1024)
    print(f"==> {zip_path.name}: {count} archivos ({size_mb:.2f} MB)")


def main() -> None:
    # 3a: Datos recolectados originales (data/raw)
    raw_files = [
        (p, f"datos_originales/{p.name}")
        for p in sorted((PROJ_DIR / "data" / "raw").iterdir())
        if p.is_file() and not p.name.startswith(".")
    ]
    make_zip(OUT_DIR / "03a_Datos_Recolectados_Originales.zip", raw_files)

    # 3b: Base de datos histórica y analítica (DuckDB, SQLite, Parquets y resúmenes)
    db_files: list[tuple[Path, str]] = []
    for rel in [
        "data/processed/historico.duckdb",
        "data/processed/bj_catalog.duckdb",
        "data/processed/afluencia_357c406ceadd_summary.json",
        "data/processed/bj_catalog_summary.json",
        "data/processed/peatonal.summary.json",
        "data/processed/network_summary.json",
        "outputs/perfiles_metro_2025/profiles_summary.json",
        "outputs/perfiles_metro_2025/station_profiles.csv",
    ]:
        p = PROJ_DIR / rel
        if p.exists():
            db_files.append((p, rel))
    for p in sorted((PROJ_DIR / "outputs" / "corrida_final_bj").rglob("*")):
        if p.is_file():
            db_files.append((p, str(p.relative_to(PROJ_DIR))))
    make_zip(OUT_DIR / "03b_Base_Datos_Historica.zip", db_files)

    # 3c: Código fuente (ETL + Optimización + OLAP + ML + Web + Tests)
    code_files: list[tuple[Path, str]] = []
    for folder in ("src", "config", "tests"):
        for p in sorted((PROJ_DIR / folder).rglob("*")):
            if p.is_file() and not (IGNORE_PARTS & set(p.parts)):
                code_files.append((p, str(p.relative_to(PROJ_DIR))))
    for root_file in ("Makefile", "pyproject.toml", "requirements.txt", "README.md", "CONTEXT.md", ".env.example"):
        p = PROJ_DIR / root_file
        if p.exists():
            code_files.append((p, root_file))
    # Incluir también scripts de auditoría/clustering de Práctica 6
    for p in sorted((P06_DIR / "scripts").glob("0*.py")):
        code_files.append((p, f"practice06_scripts/{p.name}"))
    make_zip(OUT_DIR / "03c_Codigo_Fuente_ETL_ML.zip", code_files)


if __name__ == "__main__":
    main()
