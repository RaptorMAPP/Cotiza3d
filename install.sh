#!/usr/bin/env bash
# ==============================================================================
# Cotiza3D - Instalador & Actualizador Local Auto-Alojado (Linux / macOS)
# Repositorio Oficial: https://github.com/RaptorMAPP/Cotiza3d
# Uso:
#   Instalación inicial:  ./install.sh
#   Actualización rápida: ./install.sh --update
#   No interactivo:       ./install.sh --auto-port
# ==============================================================================

set -euo pipefail

REPO="${COTIZA3D_REPO:-RaptorMAPP/Cotiza3d}"
REPO_LOWER="$(echo "$REPO" | tr '[:upper:]' '[:lower:]')"
UPDATE_MODE=false
AUTO_PORT=false
CLI_APP_PORT=""
CLI_DB_PORT=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --update|-u)
      UPDATE_MODE=true
      shift
      ;;
    --auto-port|-y)
      AUTO_PORT=true
      shift
      ;;
    --app-port)
      CLI_APP_PORT="${2:-}"
      shift 2
      ;;
    --db-port)
      CLI_DB_PORT="${2:-}"
      shift 2
      ;;
    --repo)
      REPO="${2:-$REPO}"
      REPO_LOWER="$(echo "$REPO" | tr '[:upper:]' '[:lower:]')"
      shift 2
      ;;
    *)
      echo "[WARN] Opción desconocida ignorada: $1"
      shift
      ;;
  esac
done

echo "============================================================"
echo "  Cotiza3D - Instalador Open-Source Auto-Alojado (Docker)"
echo "  Powered by Matriz DII | github.com/${REPO}"
echo "============================================================"

# 1. Verificar disponibilidad de Docker y Docker Compose
if ! command -v docker >/dev/null 2>&1; then
  echo "[ERROR] Docker no está instalado. Instálelo desde https://docs.docker.com/get-docker/"
  exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "[ERROR] El plugin 'docker compose' v2 no está disponible."
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "[ERROR] El demonio de Docker no está en ejecución o su usuario carece de permisos."
  exit 1
fi

# 2. Crear carpetas locales de persistencia
mkdir -p ./logs ./exports ./uploads
chmod 775 ./logs ./exports ./uploads 2>/dev/null || true

generate_compose_fallback() {
  cat <<EOF > docker-compose.yml
services:
  db:
    image: postgres:16-alpine
    container_name: cotiza3d_db
    restart: unless-stopped
    environment:
      POSTGRES_DB: \${POSTGRES_DB:-cotiza3d_db}
      POSTGRES_USER: \${POSTGRES_USER:-cotiza3d_user}
      POSTGRES_PASSWORD: \${POSTGRES_PASSWORD:-changeme_strong_postgres_password}
    ports:
      - "\${DB_PORT:-5433}:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    networks:
      - cotiza3d_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \$\${POSTGRES_USER:-cotiza3d_user} -d \$\${POSTGRES_DB:-cotiza3d_db}"]
      interval: 5s
      timeout: 5s
      retries: 10
      start_period: 5s

  app:
    image: ghcr.io/${REPO_LOWER}:latest
    container_name: cotiza3d_app
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "\${APP_PORT:-8001}:\${APP_PORT:-8001}"
    env_file:
      - .env
    environment:
      - APP_PORT=\${APP_PORT:-8001}
      - APP_HOST=0.0.0.0
      - DATABASE_URL=postgresql://\${POSTGRES_USER:-cotiza3d_user}:\${POSTGRES_PASSWORD:-changeme_strong_postgres_password}@db:5432/\${POSTGRES_DB:-cotiza3d_db}
    volumes:
      - ./logs:/app/logs
      - ./exports:/app/exports
      - ./uploads:/app/uploads
    networks:
      - cotiza3d_net
    healthcheck:
      test: ["CMD-SHELL", "curl -f http://localhost:\$\${APP_PORT:-8001}/health || exit 1"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 15s

networks:
  cotiza3d_net:
    driver: bridge
    name: cotiza3d_network

volumes:
  postgres_data:
    name: \${POSTGRES_VOLUME_NAME:-cotiza3d_postgres_data}
EOF
}

ensure_compose_file() {
  if [[ -f "docker-compose.yml" ]]; then
    return 0
  fi
  RELEASE_URL="https://github.com/${REPO}/releases/latest/download/docker-compose.yml"
  echo "[INFO] Descargando docker-compose.yml de producción desde ${RELEASE_URL}..."
  if command -v curl >/dev/null 2>&1 && curl -fsSL "$RELEASE_URL" -o docker-compose.yml; then
    echo "[OK] docker-compose.yml descargado correctamente."
  elif command -v wget >/dev/null 2>&1 && wget -qO docker-compose.yml "$RELEASE_URL"; then
    echo "[OK] docker-compose.yml descargado correctamente."
  else
    echo "[WARN] No se pudo descargar desde GitHub Releases; generando plantilla GHCR (${REPO_LOWER}) local..."
    generate_compose_fallback
  fi
}

# Detectar volumen PostgreSQL preexistente para migraciones sin pérdida de datos
detect_volume_name() {
  if docker volume inspect cotiza3d_postgres_data >/dev/null 2>&1; then
    echo "cotiza3d_postgres_data"
  elif docker volume inspect matriz3dlab_postgres_data >/dev/null 2>&1; then
    echo "matriz3dlab_postgres_data"
  else
    echo "cotiza3d_postgres_data"
  fi
}

# 3. Modo Actualización Rápida (--update)
if [[ "$UPDATE_MODE" == "true" ]]; then
  ensure_compose_file
  echo "[INFO] Descargando últimas imágenes desde ghcr.io/${REPO_LOWER} (docker compose pull)..."
  docker compose pull
  echo "[INFO] Reiniciando servicios sin pérdida de datos (docker compose up -d)..."
  docker compose up -d
  echo "[OK] Actualización de Cotiza3D completada exitosamente."
  exit 0
fi

# 4. Generar archivo .env seguro si no existe
random_hex() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 24
  else
    LC_ALL=C tr -dc 'a-zA-Z0-9' </dev/urandom | head -c 36 || echo "local_secret_$(date +%s)"
  fi
}

if [[ ! -f ".env" ]]; then
  echo "[INFO] Generando archivo .env local con credenciales aleatorias..."
  DB_PASS="$(random_hex)"
  SEC_KEY="$(random_hex)"
  VOL_NAME="$(detect_volume_name)"
  cat <<EOF > .env
APP_NAME=Cotiza3D
APP_ENV=production
APP_HOST=0.0.0.0
APP_PORT=8001
DEBUG=false
LOG_LEVEL=INFO
SECRET_KEY=${SEC_KEY}
DB_PORT=5433
POSTGRES_DB=cotiza3d_db
POSTGRES_USER=cotiza3d_user
POSTGRES_PASSWORD=${DB_PASS}
POSTGRES_VOLUME_NAME=${VOL_NAME}
DATABASE_URL=postgresql://cotiza3d_user:${DB_PASS}@db:5432/cotiza3d_db
LOGS_DIR=./logs
EXPORTS_DIR=./exports
UPLOADS_DIR=./uploads
CURRENCY_CODE=CLP
CURRENCY_SYMBOL=\$
DEFAULT_IVA_PERCENT=19.0
DEFAULT_QUOTE_VALIDITY_DAYS=7
EOF
fi

# 5. Verificación de Conflictos de Puertos (APP_PORT y DB_PORT)
is_port_busy() {
  local port="$1"
  if command -v ss >/dev/null 2>&1; then
    ss -tuln 2>/dev/null | grep -qE "[:.]${port}[[:space:]]" && return 0
  elif command -v lsof >/dev/null 2>&1; then
    lsof -iTCP:"$port" -sTCP:LISTEN -Pn >/dev/null 2>&1 && return 0
  elif command -v nc >/dev/null 2>&1; then
    nc -z 127.0.0.1 "$port" >/dev/null 2>&1 && return 0
  fi
  return 1
}

find_next_free_port() {
  local candidate="$1"
  while is_port_busy "$candidate"; do
    candidate=$((candidate + 1))
  done
  echo "$candidate"
}

resolve_port() {
  local label="$1"
  local current="$2"
  local override="$3"
  local target="${override:-$current}"

  if ! is_port_busy "$target"; then
    echo "$target"
    return 0
  fi

  local suggested
  suggested="$(find_next_free_port $((target + 1)))"
  if [[ "$AUTO_PORT" == "true" ]] || [[ ! -r /dev/tty ]]; then
    echo "[WARN] Puerto ${target} (${label}) ocupado. Reasignando automáticamente a ${suggested}." >&2
    echo "$suggested"
    return 0
  fi

  while is_port_busy "$target"; do
    suggested="$(find_next_free_port $((target + 1)))"
    printf "[ATENCIÓN] El puerto %s (%s) está en uso. Ingrese otro puerto [%s]: " "$target" "$label" "$suggested" >/dev/tty
    read -r user_input </dev/tty || user_input=""
    target="${user_input:-$suggested}"
  done
  echo "$target"
}

CURRENT_APP_PORT="$(grep -E '^APP_PORT=' .env | cut -d'=' -f2 | tr -d '[:space:]' || echo "8001")"
CURRENT_DB_PORT="$(grep -E '^DB_PORT=' .env | cut -d'=' -f2 | tr -d '[:space:]' || echo "5433")"

FINAL_APP_PORT="$(resolve_port "Aplicación Web" "${CURRENT_APP_PORT:-8001}" "$CLI_APP_PORT")"
FINAL_DB_PORT="$(resolve_port "PostgreSQL Host" "${CURRENT_DB_PORT:-5433}" "$CLI_DB_PORT")"

update_env_key() {
  local key="$1"
  local val="$2"
  if grep -qE "^${key}=" .env; then
    sed -i.bak "s|^${key}=.*|${key}=${val}|" .env && rm -f .env.bak
  else
    echo "${key}=${val}" >> .env
  fi
}

update_env_key "APP_PORT" "$FINAL_APP_PORT"
update_env_key "DB_PORT" "$FINAL_DB_PORT"

# 6. Asegurar docker-compose.yml y levantar stack
ensure_compose_file

echo "[INFO] Iniciando contenedores de Cotiza3D con Docker Compose..."
docker compose up -d

echo ""
echo "============================================================"
echo "  Cotiza3D está activo y ejecutándose en segundo plano"
echo "  -> Acceso Local (Wizard Inicial): http://localhost:${FINAL_APP_PORT}"
echo "  -> Para actualizar en el futuro:  ./install.sh --update"
echo "  -> Powered by Matriz DII"
echo "============================================================"
