# ==========================================
# Multi-stage Dockerfile para Cotiza3D
# ==========================================

# Etapa 1: Builder
FROM python:3.11-slim AS builder

WORKDIR /build

# Dependencias requeridas para compilar módulos si aplica
RUN apt-get update && apt-get install --no-install-recommends -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# Etapa 2: Imagen Final Runtime
FROM python:3.11-slim AS runner

WORKDIR /app

# Variables de entorno de Python
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_ENV=production \
    APP_PORT=8001 \
    APP_HOST=0.0.0.0

# Librerías mínimas de runtime (curl para healthcheck, libpq5 para PostgreSQL)
RUN apt-get update && apt-get install --no-install-recommends -y \
    curl \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Copiar dependencias de Python instaladas desde la etapa de construcción
COPY --from=builder /install /usr/local

# Crear usuario y grupo sin privilegios root
RUN groupadd -r appgroup && useradd -r -g appgroup -u 1000 appuser

# Crear carpetas requeridas para persistencia de datos, logs, exportaciones PDF y logos
RUN mkdir -p /app/data /app/logs /app/exports /app/uploads && \
    chown -R appuser:appgroup /app && \
    chmod -R 775 /app/data /app/logs /app/exports /app/uploads

# Copiar código fuente, diccionarios i18n, plantillas, estáticos y script de inicio
COPY --chown=appuser:appgroup backend /app/backend
COPY --chown=appuser:appgroup locales /app/locales
COPY --chown=appuser:appgroup static /app/static
COPY --chown=appuser:appgroup templates /app/templates
COPY --chown=appuser:appgroup .env.example /app/.env.example
COPY --chown=appuser:appgroup docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh

# Cambiar al usuario no privilegiado
USER appuser

# Exponer el puerto predeterminado (8001 sin colisiones)
EXPOSE 8001

# Healthcheck interno del contenedor
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:${APP_PORT:-8001}/health || exit 1

ENTRYPOINT ["/app/docker-entrypoint.sh"]

# Comando de arranque del servidor ASGI Uvicorn
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${APP_PORT:-8001} --workers 1"]
