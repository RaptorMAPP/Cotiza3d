# Cotiza3D — Plataforma Open-Source Auto-Alojada de Cotización y Gestión para Talleres 3D

[![Python 3.11](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16_Alpine-336791?style=flat&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![GHCR](https://img.shields.io/badge/GHCR-raptormapp%2Fcotiza3d-2496ED?style=flat&logo=docker&logoColor=white)](https://github.com/RaptorMAPP/Cotiza3d/pkgs/container/cotiza3d)
[![Bilingual](https://img.shields.io/badge/i18n-ES_%7C_EN-10B981?style=flat)](#english-documentation)
[![Powered by Matriz DII](https://img.shields.io/badge/Powered_by-Matriz_DII-0F172A?style=flat)](#créditos-y-atribución)

> 🇪🇸 **Documentación en Español** (predeterminado) | 🇬🇧 **[Jump to English Documentation](#english-documentation)**

**Cotiza3D** ([github.com/RaptorMAPP/Cotiza3d](https://github.com/RaptorMAPP/Cotiza3d)) es una plataforma web open-source y auto-alojada (*self-hosted*) diseñada para talleres de fabricación aditiva, impresión 3D FDM e ingeniería CAD. Combina un motor matemático exacto de costos multi-pieza (material, merma, factor de dificultad, amortización horaria, post-proceso, ferretería/hardware, urgencia, embalaje e impuestos) con generación de presupuestos PDF corporativos limpios para el cliente final, análisis geométrico de archivos `.STL` / `.3MF`, embudo comercial compacto y conciliación de rentabilidad neta post-entrega.

---

## ✨ Características Principales

1. **Asistente de Bienvenida (`/setup`) y Perfil Corporativo Personalizable**:
   - En la primera instalación limpia, guía al operador para configurar el Nombre del Taller/Marca (por defecto `"Cotiza3D"`, 100% personalizable), Administrador, Correo, Contraseña Local opcional (hash `bcrypt`), Logotipo Corporativo (`./uploads/logo.png`), Moneda Predeterminada (`CLP`, `USD`, `MXN`, `EUR`), Idioma (`ES` / `EN`) y Factor de Relleno STL (`0.35`).
   - **Resguardo de Migración No Destructiva**: Si la base de datos PostgreSQL ya contiene cotizaciones previas o un nombre de taller personalizado, **Cotiza3D** conserva intactos todos los registros históricos sin sobrescribir la configuración guardada.
   - Editable en cualquier momento desde la pestaña **Parámetros**.
2. **Soporte Multi-Idioma Instantáneo (`ES | EN`) y Multi-Moneda**:
   - Selector `ES | EN` en la barra superior (persistido en cookie `app_lang` y `localStorage`) que traduce pestañas, etiquetas, estados y telemetría reactiva sin recargar ni perder el estado del formulario activo.
   - Presupuestos formales en **PDF (ReportLab)** generados dinámicamente en Español o Inglés con únicamente el nombre y logotipo configurados por el taller del usuario.
3. **Analizador Geométrico Real de Archivos `.STL` y `.3MF`**:
   - Calcula el volumen real de malla cerrada ($\text{cm}^3$) mediante tetraedros con signo (soporta STL Binario, STL ASCII y paquetes `.3MF`).
   - Estima gramos aplicando la densidad específica del polímero (`PLA+` $1.24$, `PETG` $1.27$, `PETG-CF` $1.30$, `TPU` $1.21$, `Nylon` $1.14\text{ g/cm}^3$) multiplicada por un **Factor de Relleno/Perímetros** ajustable (por defecto `0.35`, equivalente a ~15–20% infill + paredes).
4. **Historial Compacto con Embudo Horizontal y Panel Deslizable (*Slide-Over*)**:
   - Barra superior de embudo (`Borrador`, `Emitida`, `Aprobada`, `Rechazada`, `Entregada`) con conteo y monto acumulado por etapa; clic instantáneo para filtrar.
   - Buscador en vivo + paginación compacta (15 filas por página) + *Slide-Over Drawer* lateral con **Pestaña 1** (*Detalle de Partidas & PDF*) y **Pestaña 2** (*Cierre Real & Rentabilidad Neta* con conciliación de gramos/horas reales y gastos extras).
5. **Despliegue de Un Clic y CI/CD con GitHub Container Registry (`ghcr.io/raptormapp/cotiza3d`)**:
   - Publicación automática multi-arquitectura (`linux/amd64`, `linux/arm64`) al publicar etiquetas `v*`.
   - Scripts autónomos `install.sh` y `install.ps1` con verificación de puertos y actualización en caliente (`--update`).

---

## 🚀 Instalación de Un Comando (Auto-Alojado con Docker)

No necesita clonar el código fuente ni instalar Python localmente. Solo requiere **Docker** y **Docker Compose v2**.

### Linux / macOS (`install.sh`)

```bash
mkdir -p cotiza3d && cd cotiza3d
curl -fsSL https://github.com/RaptorMAPP/Cotiza3d/releases/latest/download/install.sh -o install.sh
chmod +x install.sh
./install.sh
```

### Windows PowerShell (`install.ps1`)

```powershell
New-Item -ItemType Directory -Force -Path .\cotiza3d | Out-Null; Set-Location .\cotiza3d
Invoke-WebRequest -Uri "https://github.com/RaptorMAPP/Cotiza3d/releases/latest/download/install.ps1" -OutFile "install.ps1"
.\install.ps1
```

¿Qué realiza el instalador automáticamente?
1. Verifica que Docker y `docker compose` estén activos.
2. Comprueba que los puertos `APP_PORT` (`8001`) y `DB_PORT` (`5433`) estén libres; si detecta colisión, solicita un puerto alternativo (o asigna uno libre con `--auto-port` / `-AutoPort`).
3. Crea los directorios persistentes `./logs`, `./exports` y `./uploads`, autodetecta volúmenes PostgreSQL preexistentes y genera un archivo `.env` con credenciales aleatorias seguras.
4. Descarga el `docker-compose.yml` de producción desde `https://github.com/RaptorMAPP/Cotiza3d` (imagen `ghcr.io/raptormapp/cotiza3d:latest`) e inicia los servicios con `docker compose up -d`.
5. Al abrir `http://localhost:8001`, presenta automáticamente el asistente inicial `/setup`.

---

## 🔄 Actualizaciones Sin Pérdida de Datos (`--update`)

Sus cotizaciones viven en el volumen persistente de PostgreSQL (`cotiza3d_postgres_data`, o su volumen heredado si actualiza una instalación previa mediante `POSTGRES_VOLUME_NAME`) y su logotipo/PDFs en `./uploads` y `./exports`. Para actualizar a la última versión publicada en GitHub Releases:

```bash
# Linux / macOS
./install.sh --update
```

```powershell
# Windows PowerShell
.\install.ps1 -Update
# (también acepta: .\install.ps1 --update)
```

---

## 📐 Flujo de Estimación STL vs. Laminador (OrcaSlicer / PrusaSlicer)

El módulo `backend/services/stl_analyzer.py` proporciona una **estimación geométrica rápida** ideal para cotizar al instante cuando el cliente envía un modelo 3D:

$$\text{Peso Estimado (g)} = \text{Volumen Malla (cm}^3\text{)} \times \text{Densidad Material (g/cm}^3\text{)} \times \text{Factor Relleno/Paredes}$$

> [!TIP]
> **Recomendación Operativa de Taller**: La geometría pura de un archivo STL no incluye árboles de soporte, balsas (*brims*), purgas multicolores ni desaceleraciones por voladizos. Por ello, cada fila generada desde un STL muestra el aviso preventivo:
> *"Estimación geométrica referencial — validar gramos y horas exactas en su laminador (OrcaSlicer / PrusaSlicer)"*.
> Antes de cerrar órdenes de serie o piezas complejas, lamine la pieza en **OrcaSlicer** o **PrusaSlicer** y transcriba los gramos y horas exactos en la fila correspondiente (todos los campos numéricos aceptan decimales libres).

---

## 🌐 Acceso en Red Local (LAN del Taller)

Por defecto el contenedor escucha en `0.0.0.0:${APP_PORT}`, permitiendo usar **Cotiza3D** desde tablets, teléfonos o estaciones secundarias conectadas a la misma red Wi-Fi/Ethernet del taller:

1. Identifique la IP local del equipo anfitrión (`ipconfig` en Windows o `ip a` en Linux/macOS, ej. `192.168.1.50`).
2. Abra en cualquier dispositivo de la red local: `http://192.168.1.50:8001`.
3. Si habilitó el bloqueo con contraseña local en `/setup` o **Parámetros**, cada dispositivo solicitará inicio de sesión en `/login` mediante cookie firmada `HttpOnly`.

---

## ⚙️ Variables de Entorno (`.env`)

| Variable | Descripción | Valor Base |
| :--- | :--- | :--- |
| `APP_NAME` | Identificador de servicio | `Cotiza3D` |
| `APP_PORT` | Puerto HTTP expuesto en el host | `8001` |
| `DB_PORT` | Puerto PostgreSQL expuesto en el host | `5433` |
| `POSTGRES_DB` | Nombre de la base de datos relacional | `cotiza3d_db` |
| `POSTGRES_USER` | Usuario de PostgreSQL | `cotiza3d_user` |
| `POSTGRES_PASSWORD` | Contraseña de PostgreSQL | *(auto-generada)* |
| `POSTGRES_VOLUME_NAME` | Nombre del volumen Docker persistente | `cotiza3d_postgres_data` |
| `SECRET_KEY` | Llave HMAC para sesiones locales | *(auto-generada)* |
| `LOGS_DIR` | Carpeta de registros rotativos diarios (`cotiza3d.log`) | `./logs` |
| `EXPORTS_DIR` | Carpeta de respaldo de cotizaciones PDF | `./exports` |
| `UPLOADS_DIR` | Carpeta de activos y logotipo corporativo | `./uploads` |
| `CURRENCY_CODE` | Código ISO inicial (`CLP`, `USD`, `MXN`, `EUR`) | `CLP` |
| `DEFAULT_IVA_PERCENT` | Porcentaje de impuesto predeterminado | `19.0` |

---

## 🏛 Créditos y Atribución

**Cotiza3D** es desarrollado y mantenido como software libre para la comunidad de fabricación digital.

- **Repositorio Oficial**: [https://github.com/RaptorMAPP/Cotiza3d](https://github.com/RaptorMAPP/Cotiza3d)
- **Ingeniería y Arquitectura**: **Powered by Matriz DII**

---
---

<a id="english-documentation"></a>

# 🇬🇧 English Documentation — Cotiza3D Self-Hosted 3D Printing Quoter

**Cotiza3D** ([github.com/RaptorMAPP/Cotiza3d](https://github.com/RaptorMAPP/Cotiza3d)) is an open-source, self-hosted quotation, costing, and production reconciliation web platform built for 3D printing workshops and additive manufacturing bureaus. Powered by **FastAPI**, **PostgreSQL 16**, **HTMX**, and **ReportLab**, it delivers real-time multi-part BOM telemetry, clean white-label client PDF proposals, geometric STL/3MF mass estimation, and post-delivery profit tracking.

---

## ✨ Key Capabilities

- **First-Run Onboarding Wizard (`/setup`)**: Configure your Workshop/Brand Name (`"Cotiza3D"` default placeholder, 100% customizable), Admin credentials, optional local password lock (`bcrypt` hashed), custom brand logo (`./uploads/logo.png`), default currency (`CLP`, `USD`, `MXN`, `EUR`), default language (`ES` / `EN`), and STL infill estimation factor (`0.35`). Existing PostgreSQL databases with historical quotes automatically bypass `/setup` and preserve all saved records and branding.
- **Instant Bilingual UI & Clean Client PDFs (`ES | EN`)**: Switch between Spanish and English directly from the top navigation bar without losing unsaved form inputs. Formal client PDF quotes render in the active language featuring strictly your configured Workshop Name and Logo.
- **True Geometric `.STL` & `.3MF` Mesh Analyzer**: Parses binary/ASCII STL and `.3MF` triangle meshes to compute exact closed-mesh volume ($\text{cm}^3$), applying material-specific density (`PLA+`, `PETG`, `PETG-CF`, `TPU`, `Nylon`) and a configurable **Infill/Shell Factor** (default `0.35`).
- **Compact Pipeline Funnel & Slide-Over History**: Single-screen sales funnel (`Draft`, `Issued`, `Approved`, `Rejected`, `Delivered`) with instant search, 15-row pagination, and a two-tab Slide-Over Drawer for line-item inspection, PDF export, and real filament/machine-hour profit reconciliation.

---

## 🚀 One-Command Local Installation

Requires **Docker** and **Docker Compose v2**. No Python setup or source clone needed.

### Linux / macOS

```bash
mkdir -p cotiza3d && cd cotiza3d
curl -fsSL https://github.com/RaptorMAPP/Cotiza3d/releases/latest/download/install.sh -o install.sh
chmod +x install.sh
./install.sh
```

### Windows PowerShell

```powershell
New-Item -ItemType Directory -Force -Path .\cotiza3d | Out-Null; Set-Location .\cotiza3d
Invoke-WebRequest -Uri "https://github.com/RaptorMAPP/Cotiza3d/releases/latest/download/install.ps1" -OutFile "install.ps1"
.\install.ps1
```

The installer checks Docker availability, verifies ports `8001` (`APP_PORT`) and `5433` (`DB_PORT`) and prompts if busy, creates `./logs`, `./exports`, and `./uploads`, generates secure `.env` secrets, downloads the production `docker-compose.yml` pulling from `ghcr.io/raptormapp/cotiza3d:latest`, and starts the stack in the background. Open `http://localhost:8001` to complete `/setup`.

---

## 🔄 Seamless Upgrades (`--update`)

Update to the latest container image from `ghcr.io/raptormapp/cotiza3d` at any time while keeping your PostgreSQL database, uploaded logo, and exported PDFs intact:

```bash
# Linux / macOS
./install.sh --update
```

```powershell
# Windows PowerShell
.\install.ps1 -Update
```

---

## 📐 STL Estimation & Slicer Verification Workflow

When dropping `.stl` or `.3mf` files into the Quoter, **Cotiza3D** computes mesh volume ($\text{cm}^3$) $\times$ polymer density $\times$ infill/shell factor (`0.35` default) to populate part weight and reference machine hours immediately.

Because raw triangle meshes do not encode support trees, brims, multi-color purge towers, or overhang slowdowns, every auto-estimated part displays a built-in reminder to validate final production grams and print hours in **OrcaSlicer** or **PrusaSlicer** before locking high-volume production quotes.

---

## 🌐 Local Network (LAN) Workshop Access

Because the web container binds to `0.0.0.0`, any phone, tablet, or PC on your workshop LAN can access **Cotiza3D** at `http://<HOST-LAN-IP>:8001`. Enable the optional local password lock under `/setup` or **Parameters** (`Parámetros`) if your workshop Wi-Fi is shared with guests.

---

## 🏛 Credits & Corporate Attribution

- **Official Repository**: [https://github.com/RaptorMAPP/Cotiza3d](https://github.com/RaptorMAPP/Cotiza3d)
- **Engineering & Architecture**: **Powered by Matriz DII**
