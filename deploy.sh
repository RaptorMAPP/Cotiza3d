#!/usr/bin/env bash
# ==============================================================================
# Script de despliegue automatizado para Cotiza3D (Linux / macOS)
# Detección multi-puerto (App + PostgreSQL) y resolución dinámica de colisiones
# ==============================================================================

set -euo pipefail

CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${CYAN}==========================================================${NC}"
echo -e "${CYAN}   Cotiza3D - Despliegue Multi-Contenedor (App + DB)      ${NC}"
echo -e "${CYAN}==========================================================${NC}"

TARGET_APP_PORT=0
TARGET_DB_PORT=0
AUTO_PORT=false

while [[ $# -gt 0 ]]; do
  case $1 in
    -p|--port|--app-port)
      TARGET_APP_PORT="$2"
      shift 2
      ;;
    --db-port)
      TARGET_DB_PORT="$2"
      shift 2
      ;;
    --auto-port)
      AUTO_PORT=true
      shift
      ;;
    *)
      echo -e "${RED}[ERROR] Parámetro no reconocido: $1${NC}"
      echo "Uso: ./deploy.sh [--app-port <puerto>] [--db-port <puerto>] [--auto-port]"
      exit 1
      ;;
  esac
done

ENV_FILE=".env"
EXAMPLE_ENV=".env.example"

# 1. Asegurar archivo .env
if [[ ! -f "$ENV_FILE" ]]; then
  if [[ -f "$EXAMPLE_ENV" ]]; then
    echo -e "${YELLOW}[INFO] Creando .env a partir de .env.example...${NC}"
    cp "$EXAMPLE_ENV" "$ENV_FILE"
  else
    echo -e "${YELLOW}[WARN] Creando .env base...${NC}"
    cat <<EOF > "$ENV_FILE"
APP_NAME=Cotiza3D
APP_ENV=production
APP_HOST=0.0.0.0
APP_PORT=8001
DB_PORT=5433
POSTGRES_DB=cotiza3d_db
POSTGRES_USER=cotiza3d_user
POSTGRES_PASSWORD=cotiza3d_secret
DATABASE_URL=postgresql://cotiza3d_user:cotiza3d_secret@db:5432/cotiza3d_db
LOGS_DIR=./logs
EXPORTS_DIR=./exports
UPLOADS_DIR=./uploads
LOG_LEVEL=INFO
EOF
  fi
fi

# 2. Cargar puertos por defecto desde .env si no se pasaron como argumentos
if [[ "$TARGET_APP_PORT" -le 0 ]]; then
  if grep -q "^APP_PORT=" "$ENV_FILE"; then
    TARGET_APP_PORT=$(grep "^APP_PORT=" "$ENV_FILE" | cut -d '=' -f2 | tr -d ' "')
  else
    TARGET_APP_PORT=8000
  fi
fi

if [[ "$TARGET_DB_PORT" -le 0 ]]; then
  if grep -q "^DB_PORT=" "$ENV_FILE"; then
    TARGET_DB_PORT=$(grep "^DB_PORT=" "$ENV_FILE" | cut -d '=' -f2 | tr -d ' "')
  else
    TARGET_DB_PORT=5432
  fi
fi

is_port_in_use() {
  local check_port=$1
  if command -v python3 &>/dev/null; then
    python3 -c "import socket; s = socket.socket(socket.AF_INET, socket.SOCK_STREAM); s.settimeout(1); res = s.connect_ex(('127.0.0.1', $check_port)); s.close(); exit(0 if res == 0 else 1)"
    return $?
  elif command -v ss &>/dev/null; then
    ss -tuln | grep -q ":$check_port "
    return $?
  elif command -v lsof &>/dev/null; then
    lsof -i :"$check_port" &>/dev/null
    return $?
  elif command -v netstat &>/dev/null; then
    netstat -tuln | grep -q ":$check_port "
    return $?
  else
    return 1
  fi
}

find_next_free_port() {
  local port=$1
  local excluded=${2:-0}
  while is_port_in_use "$port" || [[ "$port" -eq "$excluded" ]]; do
    port=$((port + 1))
    if [[ $port -gt 65535 ]]; then
      echo -e "${RED}[ERROR] No se encontraron puertos libres en el rango TCP válido.${NC}" >&2
      exit 1
    fi
  done
  echo "$port"
}

# 3. Validar puerto de aplicación
if is_port_in_use "$TARGET_APP_PORT"; then
  echo -e "${YELLOW}[ALERTA] El puerto de aplicación $TARGET_APP_PORT está ocupado.${NC}"
  FREE_APP=$(find_next_free_port $((TARGET_APP_PORT + 1)))

  if [ "$AUTO_PORT" = true ]; then
    echo -e "${GREEN}[AUTO] Asignando puerto libre de aplicación: $FREE_APP${NC}"
    TARGET_APP_PORT=$FREE_APP
  else
    echo -e "${CYAN}El puerto $FREE_APP está disponible.${NC}"
    read -r -p "Presione [ENTER] para usar $FREE_APP o ingrese otro puerto: " USER_INPUT
    if [[ -z "$USER_INPUT" ]]; then
      TARGET_APP_PORT=$FREE_APP
    else
      if is_port_in_use "$USER_INPUT"; then
        echo -e "${RED}[ERROR] El puerto $USER_INPUT también está ocupado.${NC}"
        exit 1
      fi
      TARGET_APP_PORT=$USER_INPUT
    fi
  fi
fi

# 4. Validar puerto de base de datos
if is_port_in_use "$TARGET_DB_PORT"; then
  echo -e "${YELLOW}[ALERTA] El puerto de base de datos $TARGET_DB_PORT está ocupado.${NC}"
  FREE_DB=$(find_next_free_port $((TARGET_DB_PORT + 1)) "$TARGET_APP_PORT")

  if [ "$AUTO_PORT" = true ]; then
    echo -e "${GREEN}[AUTO] Asignando puerto libre de base de datos: $FREE_DB${NC}"
    TARGET_DB_PORT=$FREE_DB
  else
    echo -e "${CYAN}El puerto $FREE_DB está disponible.${NC}"
    read -r -p "Presione [ENTER] para usar $FREE_DB o ingrese otro puerto: " USER_INPUT
    if [[ -z "$USER_INPUT" ]]; then
      TARGET_DB_PORT=$FREE_DB
    else
      if is_port_in_use "$USER_INPUT" || [[ "$USER_INPUT" -eq "$TARGET_APP_PORT" ]]; then
        echo -e "${RED}[ERROR] El puerto $USER_INPUT no está disponible.${NC}"
        exit 1
      fi
      TARGET_DB_PORT=$USER_INPUT
    fi
  fi
fi

# 5. Actualizar archivo .env
set_env_val() {
  local key=$1
  local val=$2
  if grep -q "^${key}=" "$ENV_FILE"; then
    sed -i.bak "s/^${key}=.*/${key}=${val}/" "$ENV_FILE" && rm -f "${ENV_FILE}.bak"
  else
    echo "${key}=${val}" >> "$ENV_FILE"
  fi
}

set_env_val "APP_PORT" "$TARGET_APP_PORT"
set_env_val "DB_PORT" "$TARGET_DB_PORT"

echo -e "${GREEN}[OK] Archivo .env configurado: APP_PORT=$TARGET_APP_PORT | DB_PORT=$TARGET_DB_PORT${NC}"

# 6. Crear carpetas de logs y exportaciones con permisos abiertos
mkdir -p logs exports
chmod -R 777 logs exports 2>/dev/null || true

# 7. Construir e iniciar contenedores
echo -e "${CYAN}[DOCKER] Construyendo e iniciando servicios con Docker Compose...${NC}"
docker compose up -d --build

# 8. Resumen
echo ""
echo -e "${GREEN}==========================================================${NC}"
echo -e "${GREEN}   ¡Stack Cotiza3D desplegado exitosamente!               ${NC}"
echo -e "${GREEN}==========================================================${NC}"
echo -e " > Aplicación Web:         http://localhost:$TARGET_APP_PORT"
echo -e " > Documentación Swagger:  http://localhost:$TARGET_APP_PORT/docs"
echo -e " > Base de Datos (Host):   localhost:$TARGET_DB_PORT (PostgreSQL 16 Alpine)"
echo -e " > Base de Datos (Interna):db:5432 (cotiza3d_db)"
echo -e " > Estado de Salud:        http://localhost:$TARGET_APP_PORT/health"
echo -e " > Volúmenes:              postgres_data (BD), ./logs, ./exports"
echo -e "${GREEN}==========================================================${NC}"
