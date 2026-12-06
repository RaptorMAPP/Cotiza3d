"""
Módulo de Configuración Central para Cotiza3D.
Carga variables de entorno utilizando Pydantic BaseSettings siguiendo los principios de 12-factor app.
"""

from typing import Optional
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración general de la aplicación."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "Cotiza3D"
    APP_ENV: str = "production"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8001
    DEBUG: bool = False

    # Configuración de Base de Datos
    POSTGRES_DB: Optional[str] = None
    POSTGRES_USER: Optional[str] = None
    POSTGRES_PASSWORD: Optional[str] = None
    DB_HOST: str = "db"
    DB_PORT: int = 5432
    DATABASE_URL: Optional[str] = None

    # Directorios persistentes
    LOGS_DIR: str = "./logs"
    EXPORTS_DIR: str = "./exports"
    UPLOADS_DIR: str = "./uploads"

    # Clave local para firma de sesión opcional
    SECRET_KEY: str = "cotiza3d-local-session-secret"

    # Moneda e impuestos por defecto
    CURRENCY_CODE: str = "CLP"
    CURRENCY_SYMBOL: str = "$"
    DEFAULT_IVA_PERCENT: float = 19.0
    DEFAULT_QUOTE_VALIDITY_DAYS: int = 7

    def get_database_url(self) -> str:
        """
        Devuelve la URL adecuada asegurando compatibilidad con PostgreSQL y SQLite.
        Si DATABASE_URL no se especifica explícitamente, se construye dinámicamente
        desde las variables de conexión o se utiliza SQLite local como fallback seguro.
        """
        if self.DATABASE_URL:
            url = self.DATABASE_URL
        elif self.POSTGRES_USER and self.POSTGRES_PASSWORD and self.POSTGRES_DB:
            url = f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.POSTGRES_DB}"
        else:
            legacy_db = Path("./data/matriz3dlab.db")
            url = "sqlite:///./data/matriz3dlab.db" if legacy_db.is_file() else "sqlite:///./data/cotiza3d.db"

        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg2://", 1)
        elif url.startswith("postgresql://") and not url.startswith("postgresql+psycopg2://"):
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
        Path(self.UPLOADS_DIR).mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
