"""
Sistema centralizado de auditoría y registro de eventos (Logging) para matriz3dlab.
Implementa rotación diaria persistente en disco y salida enriquecida a consola (stdout).
"""

import logging
import sys
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from backend.config import settings


def setup_logger(name: str = "matriz3dlab") -> logging.Logger:
    """Configura y retorna el logger principal con rotación diaria y salida a stdout."""
    logger = logging.getLogger(name)

    if logger.hasHandlers():
        return logger

    log_level = logging.DEBUG if settings.DEBUG else logging.INFO
    logger.setLevel(log_level)

    formatter = logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)s] [%(name)s:%(funcName)s:%(lineno)d] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 1. Handler para consola (stdout)
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setLevel(log_level)
    stdout_handler.setFormatter(formatter)
    logger.addHandler(stdout_handler)

    # 2. Handler rotativo diario en archivo
    logs_dir = Path(settings.LOGS_DIR)
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file_path = logs_dir / "matriz3dlab.log"

    file_handler = TimedRotatingFileHandler(
        filename=str(log_file_path),
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8"
    )
    file_handler.suffix = "%Y-%m-%d"
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    logger.propagate = False
    return logger


logger = setup_logger("matriz3dlab")

