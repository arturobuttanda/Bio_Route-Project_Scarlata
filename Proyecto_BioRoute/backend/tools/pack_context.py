"""Generador de paquete de contexto ultracompacto para LLMs / Coding Agents.

Excluye datos brutos, formatos binarios y archivos de configuración privados.
"""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
IGNORE_PATTERNS = {
    "data",
    ".venv",
    "venv",
    ".git",
    "__pycache__",
    ".pytest_cache",
    "docker/pgdata",
    ".env",
}
ALLOWED_EXTENSIONS = {".py", ".md", ".toml", ".yaml", ".yml", ".sql", ".json"}
IGNORE_EXTENSIONS = {
    ".geojson",
    ".gpkg",
    ".parquet",
    ".geoparquet",
    ".graphml",
    ".osm",
    ".pbf",
    ".duckdb",
    ".sqlite",
    ".db",
}


def should_include(path: Path) -> bool:
    rel = path.relative_to(ROOT_DIR)
    parts = set(rel.parts)
    if parts & IGNORE_PATTERNS:
        return False
    if path.suffix in IGNORE_EXTENSIONS:
        return False
    if path.suffix not in ALLOWED_EXTENSIONS and path.name not in {
        "Makefile",
        ".aiignore",
        ".gitignore",
    }:
        return False
    return True


def build_context_pack(output_file: str = "context_pack.md") -> int:
    destination = (ROOT_DIR / output_file).resolve()
    files_to_pack = sorted(
        p for p in ROOT_DIR.rglob("*")
        if p.is_file() and p.resolve() != destination and should_include(p)
    )

    total_chars = 0
    with destination.open("w", encoding="utf-8") as out:
        out.write("# REPOSITORY CONTEXT PACK (TOKEN-OPTIMIZED)\n\n")
        out.write("> Autogenerado para alimentar LLMs de forma económica y sin datos pesados.\n\n")

        for file_path in files_to_pack:
            rel_path = file_path.relative_to(ROOT_DIR).as_posix()
            try:
                content = file_path.read_text(encoding="utf-8")
                block = f"## File: `{rel_path}`\n```\n{content}\n```\n\n"
                out.write(block)
                total_chars += len(block)
            except Exception as e:
                out.write(f"## File: `{rel_path}` (Error de lectura: {e})\n\n")

    estimated_tokens = total_chars // 4
    print(f"Paquete generado: {output_file}")
    print(f"Archivos empaquetados: {len(files_to_pack)}")
    print(f"Tokens estimados: ~{estimated_tokens}")
    return estimated_tokens


if __name__ == "__main__":
    build_context_pack()
