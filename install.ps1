<#
.SYNOPSIS
  Instalador y actualizador local de un clic para Cotiza3D (Windows PowerShell).
  Repositorio Oficial: https://github.com/RaptorMAPP/Cotiza3d

.DESCRIPTION
  - Verifica Docker y Docker Compose v2.
  - Comprueba conflictos de puertos en APP_PORT (8001) y DB_PORT (5433) y solicita alternativa si están ocupados.
  - Crea las carpetas persistentes ./logs, ./exports y ./uploads.
  - Descarga el docker-compose.yml de producción desde https://github.com/RaptorMAPP/Cotiza3d e imagen ghcr.io/raptormapp/cotiza3d.
  - Soporta el modificador -Update (o --update) para actualizar con `docker compose pull` y `docker compose up -d`.

.EXAMPLE
  .\install.ps1
  .\install.ps1 -Update
  .\install.ps1 -AutoPort
#>

[CmdletBinding()]
param(
    [switch]$Update,
    [switch]$AutoPort,
    [int]$AppPort = 0,
    [int]$DbPort = 0,
    [string]$Repo = $(if ($env:COTIZA3D_REPO) { $env:COTIZA3D_REPO } else { "RaptorMAPP/Cotiza3d" }),
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemainingArgs
)

$ErrorActionPreference = "Stop"

if ($RemainingArgs -contains "--update" -or $RemainingArgs -contains "-u") {
    $Update = $true
}
if ($RemainingArgs -contains "--auto-port" -or $RemainingArgs -contains "-y") {
    $AutoPort = $true
}

$RepoLower = $Repo.ToLowerInvariant()

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Cotiza3D - Instalador Open-Source Auto-Alojado (Docker)   " -ForegroundColor Cyan
Write-Host "  Powered by Matriz DII | github.com/$Repo" -ForegroundColor DarkCyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Verificar Docker y Docker Compose
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] Docker Desktop no está instalado. Descárguelo desde https://www.docker.com/products/docker-desktop/" -ForegroundColor Red
    exit 1
}

try {
    $null = docker compose version 2>$null
    if ($LASTEXITCODE -ne 0) { throw "Compose plugin missing" }
} catch {
    Write-Host "[ERROR] El plugin 'docker compose' v2 no está disponible." -ForegroundColor Red
    exit 1
}

try {
    $null = docker info 2>$null
    if ($LASTEXITCODE -ne 0) { throw "Daemon stopped" }
} catch {
    Write-Host "[ERROR] Docker Desktop no está en ejecución. Inícielo e intente nuevamente." -ForegroundColor Red
    exit 1
}

# 2. Crear carpetas locales de persistencia
foreach ($dir in @("logs", "exports", "uploads")) {
    if (-not (Test-Path $dir)) {
        $null = New-Item -ItemType Directory -Path $dir -Force
    }
}

function Write-ProductionComposeFallback {
    $composeTemplate = @"
services:
  db:
    image: postgres:16-alpine
    container_name: cotiza3d_db
    restart: unless-stopped
    environment:
      POSTGRES_DB: `${POSTGRES_DB:-cotiza3d_db}
      POSTGRES_USER: `${POSTGRES_USER:-cotiza3d_user}
      POSTGRES_PASSWORD: `${POSTGRES_PASSWORD:-changeme_strong_postgres_password}
    ports:
      - "`${DB_PORT:-5433}:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    networks:
      - cotiza3d_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U `$`${POSTGRES_USER:-cotiza3d_user} -d `$`${POSTGRES_DB:-cotiza3d_db}"]
      interval: 5s
      timeout: 5s
      retries: 10
      start_period: 5s

  app:
    image: ghcr.io/${RepoLower}:latest
    container_name: cotiza3d_app
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "`${APP_PORT:-8001}:`${APP_PORT:-8001}"
    env_file:
      - .env
    environment:
      - APP_PORT=`${APP_PORT:-8001}
      - APP_HOST=0.0.0.0
      - DATABASE_URL=postgresql://`${POSTGRES_USER:-cotiza3d_user}:`${POSTGRES_PASSWORD:-changeme_strong_postgres_password}@db:5432/`${POSTGRES_DB:-cotiza3d_db}
    volumes:
      - ./logs:/app/logs
      - ./exports:/app/exports
      - ./uploads:/app/uploads
    networks:
      - cotiza3d_net
    healthcheck:
      test: ["CMD-SHELL", "curl -f http://localhost:`$`${APP_PORT:-8001}/health || exit 1"]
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
    name: `${POSTGRES_VOLUME_NAME:-cotiza3d_postgres_data}
"@
    Set-Content -Path "docker-compose.yml" -Value $composeTemplate -Encoding UTF8
}

function Ensure-ComposeFile {
    if (Test-Path "docker-compose.yml") {
        return
    }
    $releaseUrl = "https://github.com/$Repo/releases/latest/download/docker-compose.yml"
    Write-Host "[INFO] Descargando docker-compose.yml desde $releaseUrl..." -ForegroundColor Yellow
    try {
        Invoke-WebRequest -Uri $releaseUrl -OutFile "docker-compose.yml" -UseBasicParsing -TimeoutSec 15
        Write-Host "[OK] docker-compose.yml descargado correctamente." -ForegroundColor Green
    } catch {
        Write-Host "[WARN] No se pudo descargar desde GitHub Releases; generando plantilla GHCR ($RepoLower) local..." -ForegroundColor Yellow
        Write-ProductionComposeFallback
    }
}

function Resolve-VolumeName {
    $null = docker volume inspect cotiza3d_postgres_data 2>$null
    if ($LASTEXITCODE -eq 0) { return "cotiza3d_postgres_data" }
    $null = docker volume inspect matriz3dlab_postgres_data 2>$null
    if ($LASTEXITCODE -eq 0) { return "matriz3dlab_postgres_data" }
    return "cotiza3d_postgres_data"
}

# 3. Modo Actualización Rápida (-Update / --update)
if ($Update) {
    Ensure-ComposeFile
    Write-Host "[INFO] Descargando últimas imágenes desde ghcr.io/$RepoLower (docker compose pull)..." -ForegroundColor Cyan
    docker compose pull
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "[INFO] Reiniciando servicios sin pérdida de datos (docker compose up -d)..." -ForegroundColor Cyan
    docker compose up -d
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "[OK] Actualización de Cotiza3D completada exitosamente." -ForegroundColor Green
    exit 0
}

# 4. Generar archivo .env seguro si no existe
function New-RandomToken {
    return ([guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")).Substring(0, 40)
}

if (-not (Test-Path ".env")) {
    Write-Host "[INFO] Generando archivo .env local con credenciales aleatorias..." -ForegroundColor Yellow
    $dbPass = New-RandomToken
    $secKey = New-RandomToken
    $volName = Resolve-VolumeName
    $envTemplate = @"
APP_NAME=Cotiza3D
APP_ENV=production
APP_HOST=0.0.0.0
APP_PORT=8001
DEBUG=false
LOG_LEVEL=INFO
SECRET_KEY=$secKey
DB_PORT=5433
POSTGRES_DB=cotiza3d_db
POSTGRES_USER=cotiza3d_user
POSTGRES_PASSWORD=$dbPass
POSTGRES_VOLUME_NAME=$volName
DATABASE_URL=postgresql://cotiza3d_user:$dbPass@db:5432/cotiza3d_db
LOGS_DIR=./logs
EXPORTS_DIR=./exports
UPLOADS_DIR=./uploads
CURRENCY_CODE=CLP
CURRENCY_SYMBOL=$
DEFAULT_IVA_PERCENT=19.0
DEFAULT_QUOTE_VALIDITY_DAYS=7
"@
    Set-Content -Path ".env" -Value $envTemplate -Encoding UTF8
}

# 5. Verificación de Conflictos de Puertos
function Test-PortBusy([int]$Port) {
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if ($conn) { return $true }
    } catch {}
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $Port)
        $listener.Start()
        $listener.Stop()
        return $false
    } catch {
        return $true
    }
}

function Get-NextFreePort([int]$StartPort) {
    $candidate = $StartPort
    while (Test-PortBusy $candidate) {
        $candidate++
    }
    return $candidate
}

function Resolve-ServicePort([string]$Label, [int]$CurrentPort, [int]$OverridePort) {
    $target = if ($OverridePort -gt 0) { $OverridePort } else { $CurrentPort }
    if (-not (Test-PortBusy $target)) {
        return $target
    }
    if ($AutoPort) {
        $free = Get-NextFreePort ($target + 1)
        Write-Host "[WARN] Puerto $target ($Label) ocupado. Reasignando automáticamente a $free." -ForegroundColor Yellow
        return $free
    }
    while (Test-PortBusy $target) {
        $suggested = Get-NextFreePort ($target + 1)
        $inputVal = Read-Host "[ATENCIÓN] El puerto $target ($Label) está ocupado. Ingrese otro puerto [$suggested]"
        if ([string]::IsNullOrWhiteSpace($inputVal)) {
            $target = $suggested
        } elseif ($inputVal -match '^\d+$') {
            $target = [int]$inputVal
        }
    }
    return $target
}

$envLines = Get-Content ".env"
$currentAppPort = 8001
$currentDbPort = 5433
foreach ($line in $envLines) {
    if ($line -match '^APP_PORT=(\d+)') { $currentAppPort = [int]$Matches[1] }
    if ($line -match '^DB_PORT=(\d+)') { $currentDbPort = [int]$Matches[1] }
}

$finalAppPort = Resolve-ServicePort "Aplicación Web" $currentAppPort $AppPort
$finalDbPort = Resolve-ServicePort "PostgreSQL Host" $currentDbPort $DbPort

function Set-EnvVariable([string]$Key, [string]$Value) {
    $content = Get-Content ".env"
    $updated = $false
    $out = foreach ($line in $content) {
        if ($line -match "^$Key=") {
            $updated = $true
            "$Key=$Value"
        } else {
            $line
        }
    }
    if (-not $updated) { $out += "$Key=$Value" }
    Set-Content -Path ".env" -Value $out -Encoding UTF8
}

Set-EnvVariable "APP_PORT" "$finalAppPort"
Set-EnvVariable "DB_PORT" "$finalDbPort"

# 6. Asegurar docker-compose.yml y levantar servicios
Ensure-ComposeFile

Write-Host "[INFO] Levantando servicios de Cotiza3D con Docker Compose..." -ForegroundColor Cyan
docker compose up -d
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host "  Cotiza3D está activo y ejecutándose en segundo plano" -ForegroundColor Green
Write-Host "  -> Acceso Local (Wizard Inicial): http://localhost:$finalAppPort" -ForegroundColor White
Write-Host "  -> Para actualizar en el futuro:  .\install.ps1 -Update" -ForegroundColor White
Write-Host "  -> Powered by Matriz DII" -ForegroundColor DarkGray
Write-Host "============================================================" -ForegroundColor Green
