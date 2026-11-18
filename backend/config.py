"""
Módulo de Configuración Central para matriz3dlab.
Carga variables de entorno utilizando Pydantic BaseSettings siguiendo los principios de 12-factor app.
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración general de la aplicación."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "matriz3dlab"
    APP_ENV: str = "production"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    DEBUG: bool = False

    # Configuración de Base de Datos (PostgreSQL por defecto, SQLite soportado)
    POSTGRES_DB: str = "matriz3dlab_db"
    POSTGRES_USER: str = "matriz_admin"
    POSTGRES_PASSWORD: str = "matriz_secret"
    DB_HOST: str = "db"
    DB_PORT: int = 5432
    DATABASE_URL: str = "postgresql://matriz_admin:matriz_secret@db:5432/matriz3dlab_db"

    # Directorios persistentes
    LOGS_DIR: str = "./logs"
    EXPORTS_DIR: str = "./exports"

    # Moneda e impuestos por defecto
    CURRENCY_CODE: str = "CLP"
    CURRENCY_SYMBOL: str = "$"
    DEFAULT_IVA_PERCENT: float = 19.0
    DEFAULT_QUOTE_VALIDITY_DAYS: int = 7

    def get_database_url(self) -> str:
        """Devuelve la URL adecuada asegurando compatibilidad con PostgreSQL y SQLite."""
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg2://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
        elif url.startswith("sqlite"):
            db_path_str = url.replace("sqlite:///", "")
            if db_path_str and not db_path_str.startswith(":memory:"):
                db_file = Path(db_path_str)
                db_file.parent.mkdir(parents=True, exist_ok=True)
        return url

    def ensure_directories(self) -> None:
        """Garantiza la creación de directorios requeridos."""
        Path(self.LOGS_DIR).mkdir(parents=True, exist_ok=True)
        Path(self.EXPORTS_DIR).mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()

