<#
.SYNOPSIS
  Script de despliegue automatizado para Cotiza3D con detección multi-puerto (Windows PowerShell).

.DESCRIPTION
  Verifica la disponibilidad tanto del puerto de la aplicación (8000) como del puerto de la base de datos PostgreSQL (5432).
  Si detecta colisión en cualquiera de los dos, busca el siguiente puerto libre secuencialmente o consulta al operador.
  Actualiza el archivo .env con APP_PORT y DB_PORT y levanta el stack multi-contenedor con docker compose.

.PARAMETER AppPort
  Puerto deseado para la aplicación web (por defecto 8000).

.PARAMETER DbPort
  Puerto deseado para la base de datos PostgreSQL (por defecto 5432).

.PARAMETER AutoPort
  Si se activa, asigna automáticamente los puertos libres sin pausas interactivas.

.EXAMPLE
  .\deploy.ps1
  .\deploy.ps1 -AutoPort
  .\deploy.ps1 -AppPort 8080 -DbPort 5433
#>

[CmdletBinding()]
param(
    [int]$AppPort = 0,
    [int]$DbPort = 0,
    [switch]$AutoPort
)

$ErrorActionPreference = "Stop"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "   Cotiza3D - Despliegue Multi-Contenedor (App + DB)      " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Asegurar existencia de archivo .env
$envFile = ".env"
$exampleEnvFile = ".env.example"

if (-not (Test-Path $envFile)) {
    if (Test-Path $exampleEnvFile) {
        Write-Host "[INFO] Creando .env a partir de .env.example..." -ForegroundColor Yellow
        Copy-Item $exampleEnvFile $envFile
    } else {
        Write-Host "[WARN] Creando .env base..." -ForegroundColor Yellow
        $baseConfig = @"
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
"@
        Set-Content -Path $envFile -Value $baseConfig -Encoding UTF8
    }
}

# 2. Leer puertos actuales desde .env o parámetros
$targetAppPort = $AppPort
$targetDbPort = $DbPort

$envContent = Get-Content $envFile
if ($targetAppPort -le 0) {
    $line = $envContent | Where-Object { $_ -match "^APP_PORT\s*=\s*(\d+)" }
    $targetAppPort = if ($line) { [int]$Matches[1] } else { 8000 }
}
if ($targetDbPort -le 0) {
    $line = $envContent | Where-Object { $_ -match "^DB_PORT\s*=\s*(\d+)" }
    $targetDbPort = if ($line) { [int]$Matches[1] } else { 5432 }
}

function Test-PortInUse([int]$checkPort) {
    try {
        $conn = Get-NetTCPConnection -LocalPort $checkPort -ErrorAction SilentlyContinue
        return ($null -ne $conn)
    } catch {
        try {
            $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Any, $checkPort)
            $listener.Start()
            $listener.Stop()
            return $false
        } catch {
            return $true
        }
    }
}

function Find-NextAvailablePort([int]$startPort, [int[]]$excludedPorts = @()) {
    $candidate = $startPort
    while ((Test-PortInUse $candidate) -or ($excludedPorts -contains $candidate)) {
        $candidate++
        if ($candidate -gt 65535) {
            throw "No se encontraron puertos disponibles en el rango TCP válido."
        }
    }
    return $candidate
}

# 3. Validar disponibilidad del puerto de la Aplicación
if (Test-PortInUse $targetAppPort) {
    Write-Host "[ALERTA] El puerto de aplicación $targetAppPort está ocupado." -ForegroundColor Yellow
    $freeAppPort = Find-NextAvailablePort ($targetAppPort + 1)

    if ($AutoPort) {
        Write-Host "[AUTO] Reasignando puerto de aplicación a: $freeAppPort" -ForegroundColor Green
        $targetAppPort = $freeAppPort
    } else {
        Write-Host "El puerto $freeAppPort está disponible para la aplicación." -ForegroundColor Cyan
        $choice = Read-Host "Presione [ENTER] para usar $freeAppPort o ingrese otro puerto"
        if ([string]::IsNullOrWhiteSpace($choice)) {
            $targetAppPort = $freeAppPort
        } else {
            $custom = [int]$choice
            if (Test-PortInUse $custom) {
                Write-Host "[ERROR] El puerto $custom también está ocupado. Abortando." -ForegroundColor Red
                exit 1
            }
            $targetAppPort = $custom
        }
    }
}

# 4. Validar disponibilidad del puerto de PostgreSQL
if (Test-PortInUse $targetDbPort) {
    Write-Host "[ALERTA] El puerto de base de datos $targetDbPort está ocupado." -ForegroundColor Yellow
    $freeDbPort = Find-NextAvailablePort ($targetDbPort + 1) @($targetAppPort)

    if ($AutoPort) {
        Write-Host "[AUTO] Reasignando puerto de base de datos a: $freeDbPort" -ForegroundColor Green
        $targetDbPort = $freeDbPort
    } else {
        Write-Host "El puerto $freeDbPort está disponible para PostgreSQL." -ForegroundColor Cyan
        $choice = Read-Host "Presione [ENTER] para usar $freeDbPort o ingrese otro puerto"
        if ([string]::IsNullOrWhiteSpace($choice)) {
            $targetDbPort = $freeDbPort
        } else {
            $custom = [int]$choice
            if ((Test-PortInUse $custom) -or ($custom -eq $targetAppPort)) {
                Write-Host "[ERROR] El puerto $custom no está disponible. Abortando." -ForegroundColor Red
                exit 1
            }
            $targetDbPort = $custom
        }
    }
}

# 5. Escribir puertos actualizados en .env
$envLines = Get-Content $envFile
$newLines = @()
$hasApp = $false
$hasDb = $false

foreach ($l in $envLines) {
    if ($l -match "^APP_PORT\s*=") {
        $newLines += "APP_PORT=$targetAppPort"
        $hasApp = $true
    } elseif ($l -match "^DB_PORT\s*=") {
        $newLines += "DB_PORT=$targetDbPort"
        $hasDb = $true
    } else {
        $newLines += $l
    }
}
if (-not $hasApp) { $newLines += "APP_PORT=$targetAppPort" }
if (-not $hasDb) { $newLines += "DB_PORT=$targetDbPort" }

$newLines | Set-Content -Path $envFile -Encoding UTF8
Write-Host "[OK] Archivo .env configurado: APP_PORT=$targetAppPort | DB_PORT=$targetDbPort" -ForegroundColor Green

# 6. Asegurar directorios persistentes con permisos abiertos
$folders = @("logs", "exports")
foreach ($f in $folders) {
    if (-not (Test-Path $f)) {
        New-Item -ItemType Directory -Path $f | Out-Null
    }
    try {
        & icacls $f /grant "Everyone:(OI)(CI)F" /T /Q 2>$null | Out-Null
    } catch {}
}

# 7. Detener contenedores anteriores si existieran y levantar nuevo stack
Write-Host "[DOCKER] Construyendo e iniciando servicios (db + app)..." -ForegroundColor Cyan
docker compose up -d --build

if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Falló el despliegue con Docker Compose." -ForegroundColor Red
    exit $LASTEXITCODE
}

# 8. Resumen de Despliegue
Write-Host ""
Write-Host "==========================================================" -ForegroundColor Green
Write-Host "   ¡Stack Cotiza3D desplegado exitosamente!               " -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
Write-Host " > Aplicación Web:         http://localhost:$targetAppPort" -ForegroundColor White
Write-Host " > Documentación Swagger:  http://localhost:$targetAppPort/docs" -ForegroundColor White
Write-Host " > Base de Datos (Host):   localhost:$targetDbPort (PostgreSQL 16 Alpine)" -ForegroundColor White
Write-Host " > Base de Datos (Interna):db:5432 (cotiza3d_db)" -ForegroundColor Gray
Write-Host " > Estado de Salud:        http://localhost:$targetAppPort/health" -ForegroundColor White
Write-Host " > Volúmenes:              postgres_data (BD), ./logs, ./exports" -ForegroundColor Gray
Write-Host "==========================================================" -ForegroundColor Green
