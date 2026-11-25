"""
Capa de Persistencia y Conexión de Base de Datos para matriz3dlab.
Configura el motor SQLAlchemy con soporte robusto para PostgreSQL y SQLite,
manejo exhaustivo de errores de conexión con diagnósticos detallados,
registro en archivos de log y consola, y ciclo transaccional.
"""

from typing import Generator
import time
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from backend.config import settings
from backend.logger import logger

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


def test_db_connection(max_retries: int = 15, retry_delay: float = 2.0) -> bool:
    """
    Comprueba activamente la conectividad con el servidor de base de datos.
    Reintenta hasta 'max_retries' veces y registra diagnósticos completos en log y stdout.
    """
    attempt = 1
    logger.info("Comprobando conectividad con base de datos: %s", db_url.split("@")[-1] if "@" in db_url else db_url)
    while attempt <= max_retries:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Conexión con base de datos verificada con éxito (Intento %d/%d).", attempt, max_retries)
            return True
        except (OperationalError, SQLAlchemyError, Exception) as exc:
            logger.warning(
                "Fallo al conectar con la base de datos [Intento %d/%d]: %s",
                attempt,
                max_retries,
                exc
            )
            if attempt == max_retries:
                logger.critical(
                    "No se pudo establecer conexión con la base de datos tras %d intentos consecutivos.\n"
                    "Detalle de la conexión: %s\n"
                    "Error: %s",
                    max_retries,
                    db_url,
                    exc,
                    exc_info=True
                )
                return False
            time.sleep(retry_delay)
            attempt += 1
    return False


def init_db() -> None:
    """
    Inicializa el esquema de tablas en la base de datos (auto-migración).
    Crea todas las tablas declaradas en Base.metadata si no existen y sincroniza columnas agregadas.
    """
    try:
        from backend.models import parameters, quote  # noqa: F401
        Base.metadata.create_all(bind=engine)

        # Migraciones idempotentes para columnas estructuradas de bancos y nuevos módulos
        with engine.connect() as conn:
            new_columns = [
                ("banco", "VARCHAR(100)", "'Banco de Chile'"),
                ("tipo_cuenta", "VARCHAR(100)", "'Cuenta Corriente'"),
                ("numero_cuenta", "VARCHAR(100)", "'123-45678-00'"),
                ("titular_cuenta", "VARCHAR(150)", "'matriz3dlab SpA'"),
                ("rut_titular", "VARCHAR(30)", "'76.987.654-3'"),
                ("correo_pagos", "VARCHAR(150)", "'pagos@matriz3dlab.cl'")
            ]

            if db_url.startswith("postgresql"):
                for col_name, col_type, default_val in new_columns:
                    try:
                        conn.execute(text(
                            f"ALTER TABLE general_rates ADD COLUMN IF NOT EXISTS {col_name} {col_type} DEFAULT {default_val};"
                        ))
                    except Exception as col_exc:
                        logger.debug("Verificación de columna general_rates.%s: %s", col_name, col_exc)
                try:
                    conn.execute(text(
                        "ALTER TABLE cotizaciones ADD COLUMN IF NOT EXISTS subtotal_hardware_neto FLOAT DEFAULT 0.0;"
                    ))
                    conn.execute(text(
                        "ALTER TABLE cotizaciones ADD COLUMN IF NOT EXISTS horas_diseno_cad_reales FLOAT;"
                    ))
                    conn.execute(text(
                        "ALTER TABLE cotizaciones ADD COLUMN IF NOT EXISTS costo_envio_embalaje_real_clp INTEGER;"
                    ))
                    conn.execute(text(
                        "ALTER TABLE cotizacion_items ADD COLUMN IF NOT EXISTS gramos_reales_totales FLOAT;"
                    ))
                    conn.execute(text(
                        "ALTER TABLE cotizacion_items ADD COLUMN IF NOT EXISTS horas_impresion_reales_totales FLOAT;"
                    ))
                except Exception as col_exc:
                    logger.debug("Verificación de columnas de cierre real: %s", col_exc)
                conn.commit()
            elif db_url.startswith("sqlite"):
                try:
                    cursor = conn.execute(text("PRAGMA table_info(general_rates);"))
                    existing_cols = {row[1] for row in cursor.fetchall()}
                    for col_name, col_type, default_val in new_columns:
                        if col_name not in existing_cols:
                            conn.execute(text(f"ALTER TABLE general_rates ADD COLUMN {col_name} {col_type} DEFAULT {default_val};"))
                    
                    cursor_cot = conn.execute(text("PRAGMA table_info(cotizaciones);"))
                    existing_cot_cols = {row[1] for row in cursor_cot.fetchall()}
                    if "subtotal_hardware_neto" not in existing_cot_cols and len(existing_cot_cols) > 0:
                        conn.execute(text("ALTER TABLE cotizaciones ADD COLUMN subtotal_hardware_neto FLOAT DEFAULT 0.0;"))
                    if "horas_diseno_cad_reales" not in existing_cot_cols and len(existing_cot_cols) > 0:
                        conn.execute(text("ALTER TABLE cotizaciones ADD COLUMN horas_diseno_cad_reales FLOAT;"))
                    if "costo_envio_embalaje_real_clp" not in existing_cot_cols and len(existing_cot_cols) > 0:
                        conn.execute(text("ALTER TABLE cotizaciones ADD COLUMN costo_envio_embalaje_real_clp INTEGER;"))

                    cursor_items = conn.execute(text("PRAGMA table_info(cotizacion_items);"))
                    existing_items_cols = {row[1] for row in cursor_items.fetchall()}
                    if "gramos_reales_totales" not in existing_items_cols and len(existing_items_cols) > 0:
                        conn.execute(text("ALTER TABLE cotizacion_items ADD COLUMN gramos_reales_totales FLOAT;"))
                    if "horas_impresion_reales_totales" not in existing_items_cols and len(existing_items_cols) > 0:
                        conn.execute(text("ALTER TABLE cotizacion_items ADD COLUMN horas_impresion_reales_totales FLOAT;"))

                    conn.commit()
                except Exception as col_exc:
                    logger.debug("Verificación sqlite: %s", col_exc)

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
