#!/bin/sh
set -e

echo "=========================================================="
echo "   matriz3dlab - Iniciando contenedor de aplicación..."
echo "=========================================================="

# 1. Esperar disponibilidad de la base de datos, ejecutar auto-migración y sembrado inicial
echo "[DB] Verificando conectividad con el servidor de base de datos..."

python - << 'EOF'
import sys
from backend.logger import logger
from backend.database import test_db_connection, init_db, seed_initial_data_if_empty

logger.info("Verificando conexión con el motor de base de datos desde docker-entrypoint...")
if not test_db_connection(max_retries=30, retry_delay=1.5):
    logger.critical("No se pudo conectar a la base de datos tras 30 intentos. Abortando inicio.")
    sys.exit(1)

logger.info("Ejecutando auto-migración de esquema...")
try:
    init_db()
except Exception as exc:
    logger.critical("Fallo al ejecutar init_db: %s", exc, exc_info=True)
    sys.exit(1)

logger.info("Verificando si se requiere sembrado inicial...")
try:
    seed_initial_data_if_empty()
except Exception as exc:
    logger.critical("Fallo al ejecutar seed_initial_data_if_empty: %s", exc, exc_info=True)
    sys.exit(1)

logger.info("Preparación de base de datos completada exitosamente.")
EOF

echo "[APP] Base de datos sincronizada. Iniciando servidor ASGI Uvicorn en el puerto ${APP_PORT:-8000}..."
exec "$@"

