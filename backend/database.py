"""
Capa de Persistencia y Conexión de Base de Datos para Cotiza3D.
Configura el motor SQLAlchemy con soporte robusto para PostgreSQL y SQLite,
manejo exhaustivo de errores de conexión con diagnósticos detallados,
registro en archivos de log y consola, y ciclo transaccional.
"""

import importlib
import time
from typing import Dict, Generator, List, Optional, Tuple
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from backend.config import settings
from backend.logger import logger

ColumnMigrationSpec = Tuple[str, str, Optional[str]]

SCHEMA_MIGRATION_COLUMNS: Dict[str, List[ColumnMigrationSpec]] = {
    "general_rates": [
        ("banco", "VARCHAR(100)", "'Banco de Chile'"),
        ("tipo_cuenta", "VARCHAR(100)", "'Cuenta Corriente'"),
        ("numero_cuenta", "VARCHAR(100)", "'123-45678-00'"),
        ("titular_cuenta", "VARCHAR(150)", "'Mi Taller 3D SpA'"),
        ("rut_titular", "VARCHAR(30)", "'76.987.654-3'"),
        ("correo_pagos", "VARCHAR(150)", "'pagos@mitaller3d.com'"),
    ],
    "cotizaciones": [
        ("subtotal_hardware_neto", "FLOAT", "0.0"),
        ("horas_diseno_cad_reales", "FLOAT", None),
        ("costo_envio_embalaje_real_clp", "INTEGER", None),
    ],
    "cotizacion_items": [
        ("gramos_reales_totales", "FLOAT", None),
        ("horas_impresion_reales_totales", "FLOAT", None),
    ],
    "user_profiles": [
        ("require_login", "BOOLEAN", "FALSE"),
        ("logo_path", "VARCHAR(255)", None),
        ("currency_code", "VARCHAR(10)", "'CLP'"),
        ("default_language", "VARCHAR(5)", "'es'"),
        ("infill_factor", "FLOAT", "0.35"),
    ],
}

db_url = settings.get_database_url()

engine_kwargs = {}
if db_url.startswith("postgresql"):
    engine_kwargs.update({
        "pool_pre_ping": True,
        "pool_size": 10,
        "max_overflow": 20,
        "pool_recycle": 3600,
    })
elif db_url.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}

try:
    engine = create_engine(db_url, **engine_kwargs)
except Exception as exc:
    logger.critical(
        "Error fatal al inicializar el motor SQLAlchemy con la URL '%s': %s",
        db_url,
        exc,
        exc_info=True
    )
    raise

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Generador de contexto para inyección de dependencia de sesión de base de datos."""
    db: Session = SessionLocal()
    try:
        yield db
    except Exception as exc:
        logger.error("Error en la sesión de base de datos: %s", exc, exc_info=True)
        db.rollback()
        raise
    finally:
        db.close()


def _probe_connection() -> Optional[Exception]:
    """Ejecuta una consulta ligera SELECT 1 y retorna None si es exitosa o la excepción capturada."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return None
    except (OperationalError, SQLAlchemyError, Exception) as exc:
        return exc


def test_db_connection(max_retries: int = 15, retry_delay: float = 2.0) -> bool:
    """
    Comprueba activamente la conectividad con el servidor de base de datos.
    Reintenta hasta 'max_retries' veces y registra diagnósticos completos en log y stdout.
    """
    sanitized_target = db_url.split("@")[-1] if "@" in db_url else db_url
    logger.info("Comprobando conectividad con base de datos: %s", sanitized_target)
    for attempt in range(1, max_retries + 1):
        exc = _probe_connection()
        if exc is None:
            logger.info("Conexión con base de datos verificada con éxito (Intento %d/%d).", attempt, max_retries)
            return True
        logger.warning("Fallo al conectar con la base de datos [Intento %d/%d]: %s", attempt, max_retries, exc)
        if attempt == max_retries:
            logger.critical(
                "No se pudo establecer conexión con la base de datos tras %d intentos consecutivos.\n"
                "Detalle de la conexión: %s\nError: %s",
                max_retries,
                db_url,
                exc,
                exc_info=True
            )
            return False
        time.sleep(retry_delay)
    return False


def _format_add_column_clause(spec: ColumnMigrationSpec, if_not_exists: bool = False) -> str:
    """Construye la cláusula SQL ALTER TABLE ADD COLUMN de manera uniforme."""
    col_name, col_type, default_val = spec
    prefix = "ADD COLUMN IF NOT EXISTS" if if_not_exists else "ADD COLUMN"
    default_sql = f" DEFAULT {default_val}" if default_val is not None else ""
    return f"{prefix} {col_name} {col_type}{default_sql}"


def _add_postgres_column(conn: Connection, table_name: str, spec: ColumnMigrationSpec) -> None:
    """Agrega de forma idempotente una columna en PostgreSQL registrando cualquier aviso menor."""
    clause = _format_add_column_clause(spec, if_not_exists=True)
    try:
        conn.execute(text(f"ALTER TABLE {table_name} {clause};"))
    except Exception as col_exc:
        logger.debug("Verificación de columna %s.%s: %s", table_name, spec[0], col_exc)


def _sync_postgres_schema(conn: Connection, migrations: Dict[str, List[ColumnMigrationSpec]]) -> None:
    """Sincroniza todas las columnas incrementales definidas para motores PostgreSQL."""
    for table_name, columns in migrations.items():
        for spec in columns:
            _add_postgres_column(conn, table_name, spec)
    conn.commit()


def _sync_sqlite_table(conn: Connection, table_name: str, columns: List[ColumnMigrationSpec]) -> None:
    """Inspecciona PRAGMA table_info en SQLite y añade únicamente las columnas faltantes."""
    cursor = conn.execute(text(f"PRAGMA table_info({table_name});"))
    existing_cols = {row[1] for row in cursor.fetchall()}
    if not existing_cols:
        return
    for spec in columns:
        if spec[0] not in existing_cols:
            clause = _format_add_column_clause(spec, if_not_exists=False)
            conn.execute(text(f"ALTER TABLE {table_name} {clause};"))


def _sync_sqlite_schema(conn: Connection, migrations: Dict[str, List[ColumnMigrationSpec]]) -> None:
    """Sincroniza de manera no destructiva las columnas incrementales en motores SQLite."""
    try:
        for table_name, columns in migrations.items():
            _sync_sqlite_table(conn, table_name, columns)
        conn.commit()
    except Exception as col_exc:
        logger.debug("Verificación sqlite: %s", col_exc)


def init_db() -> None:
    """
    Inicializa el esquema de tablas en la base de datos (auto-migración no destructiva).
    Crea todas las tablas declaradas en Base.metadata si no existen y sincroniza columnas agregadas.
    """
    try:
        importlib.import_module("backend.models")
        Base.metadata.create_all(bind=engine)
        with engine.connect() as conn:
            if db_url.startswith("postgresql"):
                _sync_postgres_schema(conn, SCHEMA_MIGRATION_COLUMNS)
            elif db_url.startswith("sqlite"):
                _sync_sqlite_schema(conn, SCHEMA_MIGRATION_COLUMNS)
        logger.info("Auto-migración completada: esquema de tablas sincronizado en la base de datos.")
    except Exception as exc:
        logger.critical(
            "Error al ejecutar la inicialización del esquema de tablas: %s",
            exc,
            exc_info=True
        )
        raise


def seed_initial_data_if_empty() -> None:
    """
    Verifica si las tablas de parámetros y catálogos ya contienen datos en la base de datos.
    Aplica una comprobación estricta de 'Insert-Only-If-Empty'. Si ya existen registros,
    omite completamente el sembrado para proteger las modificaciones y configuraciones del taller.
    """
    from backend.models.parameters import GeneralRates, Material
    from backend.services.parameter_service import ParameterService

    db = SessionLocal()
    try:
        rates_exist = db.query(GeneralRates).first() is not None
        materials_exist = db.query(Material).first() is not None

        if rates_exist or materials_exist:
            logger.info("Parámetros existentes detectados en base de datos: omitiendo carga inicial por defecto.")
            return

        logger.info("Base de datos sin parámetros previos detectada. Iniciando sembrado inicial por defecto...")
        ParameterService.get_or_create_general_rates(db)
        ParameterService.seed_all_catalogs(db)
        logger.info("Sembrado inicial de parámetros y catálogos de taller completado exitosamente.")
    except Exception as exc:
        logger.error("Error durante la verificación/sembrado inicial de datos: %s", exc, exc_info=True)
        db.rollback()
        raise
    finally:
        db.close()
