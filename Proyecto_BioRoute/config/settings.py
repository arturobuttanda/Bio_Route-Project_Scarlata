"""Configuración centralizada del sistema mediante Pydantic Settings."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Ajustes de entorno y rutas del sistema."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Identificación
    app_name: str = "benito_juarez_spatial_optimization"
    debug: bool = False
    random_seed: int = 42

    # Rutas base del proyecto
    base_dir: Path = Path(__file__).resolve().parent.parent
    data_dir: Path = base_dir / "data"
    raw_data_dir: Path = data_dir / "raw"
    interim_data_dir: Path = data_dir / "interim"
    processed_data_dir: Path = data_dir / "processed"
    outputs_dir: Path = base_dir / "outputs"
    config_dir: Path = base_dir / "config"

    # Configuración de Base de Datos PostGIS
    db_host: str = Field(default="localhost", alias="POSTGRES_HOST")
    db_port: int = Field(default=5432, alias="POSTGRES_PORT")
    db_user: str = Field(default="postgres", alias="POSTGRES_USER")
    db_password: str = Field(default="postgres", alias="POSTGRES_PASSWORD")
    db_name: str = Field(default="mobility_bj", alias="POSTGRES_DB")

    @property
    def database_url(self) -> str:
        """Retorna la URI de conexión para SQLAlchemy / GeoAlchemy."""
        return (
            f"postgresql+psycopg2://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


settings = AppSettings()
