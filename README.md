# matriz3dlab — Sistema Modular de Cotización y Gestión para Taller 3D

[![Python 3.11](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=flat&logo=docker&logoColor=white)](https://www.docker.com/)
[![TailwindCSS](https://img.shields.io/badge/Tailwind-CSS-38B2AC?style=flat&logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![ReportLab](https://img.shields.io/badge/ReportLab-PDF-E23D28?style=flat)](https://www.reportlab.com/)

**matriz3dlab** es una aplicación web de nivel de producción desarrollada en Python para la fabricación aditiva y taller de impresión 3D (Buin, Chile). Replica fielmente la arquitectura multi-pestaña, flujos de trabajo y fórmulas matemáticas exactas de una planilla Excel avanzada de cotización industrial.

La solución está completamente contenerizada con **Docker** y **Docker Compose**, incluye resolución dinámica de conflictos de puertos (`deploy.ps1` / `deploy.sh`), generación ejecutiva de cotizaciones en **PDF** (ReportLab), persistencia transaccional con **SQLite** (SQLAlchemy) y logging estructurado rotativo diario.

---

## 📑 Tabla de Contenidos

- [Arquitectura de la Solución (Clean Architecture)](#-arquitectura-de-la-solución-clean-architecture)
- [Estructura de las 4 Pestañas (Flujo Excel)](#-estructura-de-las-4-pestañas-flujo-excel)
- [Motor Matemático de Cotización (11 Fórmulas)](#-motor-matemático-de-cotización-11-fórmulas)
- [Catálogos y Semilla Inicial de Parámetros](#-catálogos-y-semilla-inicial-de-parámetros)
- [Manejo de Moneda CLP y Redondeo](#-manejo-de-moneda-clp-y-redondeo)
- [Generación y Descarga de PDF Formal](#-generación-y-descarga-de-pdf-formal)
- [Despliegue con Docker y Resolución de Conflictos de Puerto](#-despliegue-con-docker-y-resolución-de-conflictos-de-puerto)
  - [En Windows (PowerShell)](#en-windows-powershell)
  - [En Linux / macOS (Bash)](#en-linux--macos-bash)
  - [Arranque manual con Docker Compose](#arranque-manual-con-docker-compose)
- [Ejecución en Entorno Local (Sin Docker)](#-ejecución-en-entorno-local-sin-docker)
- [Ejecución de Pruebas Unitarias y de Integración](#-ejecución-de-pruebas-unitarias-y-de-integración)
- [Variables de Entorno](#-variables-de-entorno)
- [Sistema de Logs y Auditoría](#-sistema-de-logs-y-auditoría)
- [Documentación Interactiva de la API](#-documentación-interactiva-de-la-api)

---

## 🏛 Arquitectura de la Solución (Clean Architecture)

El proyecto sigue estrictamente el principio de responsabilidad única (SRP), separación en capas desacopladas y tipado estático riguroso:

```
Cotiza3d/
├── backend/
│   ├── models/                # Capa ORM / Persistencia (SQLAlchemy 2.0)
│   │   ├── parameters.py      # Entidades de constantes, materiales y catálogos
│   │   ├── quote.py           # Entidades Cotizacion, CotizacionItem y CotizacionHardware
│   │   └── expense.py         # Entidad GastoCotizacion para auditoría de rentabilidad
│   ├── schemas/               # Capa de Transferencia y Validación (Pydantic V2)
│   │   ├── parameters.py      # DTOs para tarifas y catálogos
│   │   ├── quote.py           # DTOs de cálculo, creación, estado y respuestas
│   │   └── expense.py         # DTOs para gastos reales y rentabilidad
│   ├── services/              # Capa de Lógica de Negocio Pura (SOLID)
│   │   ├── calculator.py      # QuotingEngine: 11 fórmulas exactas del taller
│   │   ├── parameter_service.py # Operaciones y CRUD de tarifas y catálogos
│   │   ├── seed_service.py    # Sembrado inicial 'Insert-Only-If-Empty'
│   │   ├── quote_service.py   # Correlativos, creación y actualización de cotizaciones
│   │   ├── quote_analytics_service.py # Embudo pipeline, rentabilidad y exportación CSV
│   │   ├── pdf_generator.py   # Renderizado de PDF ejecutivo con ReportLab
│   │   └── pdf_styles.py      # Paleta institucional y estilos tipográficos de PDF
│   ├── routers/               # Capa de Presentación / Controladores
│   │   ├── web.py             # Enrutador Web compuesto (monta web_views)
│   │   ├── web_views/         # Controladores modulares por pestaña
│   │   │   ├── cotizador.py   # Pestaña 1: Cálculo dinámico y HTMX parcial
│   │   │   ├── cotizacion.py  # Pestaña 2: Presentación comercial al cliente
│   │   │   ├── historial.py   # Pestaña 3: Registro, pipeline y gastos
│   │   │   ├── parametros.py  # Pestaña 4: Configuración y catálogos
│   │   │   ├── helpers.py     # Deserialización y parsing de formularios
│   │   │   └── templates.py   # Configuración de Jinja2Templates y filtros
│   │   ├── quotes_api.py      # Endpoints REST para cotizaciones
│   │   ├── expenses_api.py    # Endpoints REST para gastos y rentabilidad
│   │   └── parameters_api.py  # Endpoints REST para catálogos y tarifas
│   ├── config.py              # Pydantic BaseSettings (.env centralizado sin secretos hardcodeados)
│   ├── database.py            # Motor de conexión y SessionLocal
│   ├── logger.py              # Loguru / Logging estructurado con rotación diaria
│   └── main.py                # Entrada FastAPI, ciclo de vida (lifespan) y middlewares
├── templates/                 # Plantillas HTML (Jinja2 + TailwindCSS)
│   ├── base.html              # Barra de navegación multi-pestaña tipo Excel
│   ├── cotizador.html         # Pestaña 1: Cálculo técnico dinámico y dropzone CAD
│   ├── cotizacion.html        # Pestaña 2: Presentación comercial al cliente
│   ├── historial.html         # Pestaña 3: Registro y base de datos con filtros
│   ├── parametros.html        # Pestaña 4: Configuración y catálogos de taller
│   └── partials/
│       └── calculation_summary.html # Tarjeta reactiva HTMX de desglose en CLP
├── static/                    # Activos frontend
│   ├── css/styles.css         # Personalización de temas claro/oscuro y badges
│   ├── js/app.js              # Interacción del cliente y formateo numérico
│   └── img/logo.svg           # Isotipo oficial de matriz3dlab
├── tests/                     # Suite completa de pruebas con Pytest
│   ├── test_calculator.py     # Pruebas unitarias de las 11 fórmulas y descuentos
│   └── test_api.py            # Pruebas de integración de endpoints REST, HTMX y SSR
├── data/                      # Base de datos persistente matriz3dlab.db (Docker Volume)
├── logs/                      # Archivos de registro diario matriz3dlab.log
├── exports/                   # Almacén de archivos PDF generados
├── Dockerfile                 # Construcción multi-stage optimizada y no-root
├── docker-compose.yml         # Orquestación de contenedores y volúmenes
├── deploy.ps1                 # Script de despliegue Windows con auto-detección de puerto
├── deploy.sh                  # Script de despliegue Unix con auto-detección de puerto
├── requirements.txt           # Dependencias de producción
└── requirements-dev.txt       # Dependencias para desarrollo y pruebas
```

---

## 📑 Estructura de las 4 Pestañas (Flujo Excel)

El encabezado de la aplicación presenta una barra de navegación con tabs persistentes que replica la estructura del archivo Excel original enriquecida con capacidades de gestión empresarial:

1. **`1. Cotizador` (`/` o `/cotizador`)**:
   - Hoja de cálculo técnico multi-pieza para taller.
   - Permite agregar dinámicamente múltiples piezas (`+ Agregar Pieza`) con diferentes materiales, pesos, tiempos y acabados en una sola cotización.
   - **Edición y Carga de Borradores**: Si se invoca con `?edit_id={id}`, precarga la cotización histórica existente en el formulario. Al guardar, ejecuta un `UPDATE` preservando el folio correlativo original y recalculando todos los costos.
   - Panel lateral reactivo en tiempo real (vía HTMX) con desglose en CLP sin recargar la página.
   - Botón *"Guardar y Emitir Cotización"* o *"Guardar como Borrador"*.

2. **`2. Cotización` (`/cotizacion/{id}`)**:
   - Vista ejecutiva formal para el cliente final.
   - Oculta las variables internas de costo de taller (desgaste, mermas de producción).
   - Muestra tabla con el desglose de cada pieza cotizada, subtotales netos, servicios globales (CAD, despacho, urgencia) y total final CLP.
   - **Datos Bancarios Dinámicos**: Consulta el banco, tipo de cuenta, número, titular y RUT directamente desde los parámetros en base de datos.
   - Botón de descarga directa de PDF comercial.

3. **`3. Historial / Registro` (`/historial`)**:
   - **Panel de Flujo / Pipeline Comercial**: Tarjetas de métricas agrupadas por estado (`Borrador`, `Emitida`, `Aprobada`, `Rechazada`, `Entregada`) con cantidades y montos acumulados ($ CLP), además de la barra de efectividad de conversión.
   - **Tabla General**: Registro paginado y filtrable con carga ansiosa relacional (`joinedload`).
   - **Acciones Rápidas**: `Cargar / Editar`, `Auditar Gastos / Rentabilidad`, `Ver Presentación`, `PDF` y `Eliminar`.
   - **Auditoría de Gastos Reales y Rentabilidad Neta (Post-Entrega)**: En la fila expandible de cada cotización, permite consultar el total cobrado, costo teórico de producción, suma de gastos reales adicionales, ganancia neta ($ CLP) y margen efectivo (%). Incluye formulario para registrar y eliminar gastos imputados.

4. **`4. Parámetros` (`/parametros`)**:
   - Panel de control de tarifas horarias, merma, márgenes y datos de empresa.
   - **Gestión de Datos Bancarios**: Configuración de banco, tipo de cuenta, número, titular, RUT y correo de confirmación de pagos.
   - **CRUD Completo de Catálogos Maestros**: Permite editar valores existentes, eliminar y crear nuevos registros en:
     * *Catálogo de Materiales* (Nombre, $/kg, Factor de dificultad).
     * *Tipos de Servicio* (Nombre, Impresión 3D, Diseño CAD).
     * *Opciones de Post-Proceso* (Nombre, $/pieza).
     * *Urgencias y Plazos* (Nombre, % Recargo, Plazo estimado).
     * *Métodos de Entrega* (Nombre, Costo de embalaje).
     * *Escala de Descuento por Volumen* (Desde, Hasta, % Descuento).

---

## 🧪 Guía de Verificación Manual (Manual Testing Guide)

> [!IMPORTANT]
> Siguiendo las directivas de operación, **no se deben ejecutar suites automatizadas de pruebas ni navegadores headless**. Toda validación funcional debe realizarse manualmente por el operador a través de la interfaz web o mediante herramientas de consulta HTTP.

### Paso 1: Verificación de Carga y Edición de Cotizaciones
1. Acceda a `http://localhost:8001/historial`.
2. En cualquier fila con estado `Borrador` o `Emitida`, presione el botón de edición con ícono de lápiz (**Cargar / Editar**).
3. Verifique que el sistema redirige a `/cotizador?edit_id={id}` y muestra la alerta superior `"Modo Edición: Folio COT-..."`.
4. Modifique los gramos de una pieza, agregue una pieza nueva o ajuste el nombre del cliente.
5. Presione **"Guardar Cambios en Cotización"**.
6. Compruebe que la cotización mantiene su número correlativo original y que todos los subtotales se actualizaron en la base de datos.

### Paso 2: Verificación de Métricas del Embudo y Cambio de Estado
1. En `http://localhost:8001/historial`, observe las tarjetas superiores del **Resumen de Flujo**:
   - Verifique que la suma de cotizaciones y montos coincida con los registros en tabla.
   - Compruebe la barra de efectividad de cierre.
2. En la columna **Estado** de cualquier fila, cambie el selector (por ejemplo, de `Emitida` a `Aprobada` o `Entregada`).
3. Confirme que la actualización se ejecuta limpiamente sin error 500 y que los contadores del pipeline reflejan el cambio.

### Paso 3: Verificación de Gastos Reales y Rentabilidad Neta
1. En `http://localhost:8001/historial`, haga clic en el ícono de moneda/ojo (**Auditar Gastos Reales y Rentabilidad Neta**) para expandir la fila de una cotización entregada o aprobada.
2. Observe el panel con:
   - *Total Neto Cobrado*
   - *Costo Teórico Prod.*
   - *Gastos Reales Extras*
   - *Ganancia Real Neta*
   - *Margen Real Efectivo (%)*
3. Complete el formulario "+ Imputar Gasto Real Adicional a esta Orden" (ej: Insumos adicionales, "Tornillo M3 para ensamble", $2.500 CLP).
4. Presione **"+ Registrar"** y compruebe que el gasto se añade a la tabla, recalculando instantáneamente la ganancia real neta y el margen efectivo.

### Paso 4: Verificación de Datos Bancarios y PDF
1. Diríjase a `http://localhost:8001/parametros`.
2. En la sección **2. Información del Taller y Pagos Bancarios**, actualice los campos estructurados del banco (ej. Banco, Cuenta, Titular).
3. Presione **"Guardar Parámetros de Taller"**.
4. Diríjase a `http://localhost:8001/cotizacion/{id}` y compruebe que la ficha inferior de transferencia bancaria muestra los nuevos valores dinámicos.
5. Haga clic en **"Descargar PDF"** y confirme que el documento generado en ReportLab incluye los datos bancarios actualizados en lugar de textos fijos.

### Paso 5: Verificación de CRUD en Catálogos Maestros
1. En `http://localhost:8001/parametros`, baje a la sección de **Catálogo de Materiales**.
2. En la fila de un material, edite su precio o factor y presione el botón **✓** (guardar).
3. Añada un nuevo material usando el formulario inferior (ej: `PETG-ESD`, $32.000/kg, Factor 1.25) y presione **"+ Agregar"**.
4. Vuelva a `http://localhost:8001/cotizador` y confirme que el nuevo material aparece disponible en el selector de piezas.
   - Vista comercial ejecutiva lista para presentar al cliente final.
   - **Oculta los costos internos del taller** (no expone la depreciación de máquina, merma cruda, costo de energía ni porcentaje de margen bruto).
   - Muestra Folio correlativo (`COT-YYYY-MM-XXXX`), fecha de emisión, fecha de vencimiento (calculada según días de validez), plazo estimado, desglose unitario y totales con/sin IVA.
   - Incluye datos bancarios del taller (Banco de Chile / Cuenta Corriente) para transferencias directas.
   - Botón directo para **"Descargar PDF"** formal y botón para duplicar datos al cotizador.

3. **`3. Historial / Registro` (`/historial`)**:
   - Base de datos centralizada de todas las cotizaciones emitidas.
   - Búsqueda en tiempo real por Cliente, WhatsApp, Ciudad o Correlativo.
   - Filtros combinados por Estado (`Emitida`, `Aprobada`, `Rechazada`, `Entregada`) y rango de fechas (Desde / Hasta).
   - Acciones por fila: ver vista comercial, descargar PDF y actualización interactiva de estado.
   - Botón de **"Exportar a Excel / CSV"** que genera un archivo estructurado con codificación UTF-8 compatible con Microsoft Excel.

4. **`4. Parámetros` (`/parametros`)**:
   - Panel de control de tarifas horarias y constantes operacionales (evita el "hardcoding").
   - Permite ajustar: Tarifa hora máquina, Tarifa hora CAD, Margen sobre producción, Merma de filamento, Costo fijo, Tasa IVA y Días de validez.
   - Visualización y edición de los catálogos de Materiales, Servicios, Post-Procesos, Urgencias y Descuentos por volumen.

---

## 🧮 Motor Matemático de Cotización (11 Fórmulas)

El motor (`backend/services/calculator.py`) ejecuta rigurosamente las 11 fórmulas del taller:

1. **Costo de Material por Pieza**:
   $$\text{Costo Material} = \left(\frac{\text{Gramos}}{1000} \times \text{Precio Kg} \times (1 + \text{Merma \%})\right) \times \text{Factor Dificultad}$$
   *(Si el servicio no incluye impresión 3D, el costo de material es $0)*.

2. **Costo de Máquina por Pieza**:
   $$\text{Costo Máquina} = \text{Horas Impresión} \times \text{Tarifa Hora Máquina}$$
   *(Si el servicio no incluye impresión 3D, el costo de máquina es $0)*.

3. **Costo de Producción Base por Pieza**:
   $$\text{Costo Producción Base} = \text{Costo Material} + \text{Costo Máquina}$$

4. **Precio Base de Impresión Unitario (con Margen)**:
   $$\text{Precio Impresión Unitario} = \frac{\text{Costo Producción Base}}{1 - \text{Margen Producción \%}}$$

5. **Subtotal de Impresión Base**:
   $$\text{Subtotal Impresión Base} = \text{Precio Impresión Unitario} \times \text{Cantidad}$$

6. **Descuento por Volumen**:
   $$\text{Monto Descuento} = \text{Subtotal Impresión Base} \times \text{Descuento \%}$$
   $$\text{Subtotal Impresión Neto} = \text{Subtotal Impresión Base} - \text{Monto Descuento}$$

7. **Costo de Servicios Adicionales**:
   $$\text{Costo CAD} = \text{Horas CAD} \times \text{Tarifa Hora CAD}$$
   $$\text{Costo Post-Proceso Total} = \text{Costo Unitario Post-Proceso} \times \text{Cantidad}$$
   $$\text{Subtotal Servicios} = \text{Costo CAD} + \text{Costo Post-Proceso Total}$$

8. **Recargo por Urgencia**:
   $$\text{Subtotal Operacional} = \text{Subtotal Impresión Neto} + \text{Subtotal Servicios}$$
   $$\text{Recargo Urgencia CLP} = \text{Subtotal Operacional} \times \text{Recargo Urgencia \%}$$

9. **Total Neto**:
   $$\text{Total Neto} = \text{Subtotal Operacional} + \text{Recargo Urgencia CLP} + \text{Costo Embalaje} + \text{Ajuste Manual}$$

10. **Impuesto al Valor Agregado (IVA)**:
    - Si la opción es *"Con IVA"*: $\text{IVA CLP} = \text{Total Neto} \times \text{Tasa IVA \%}$ (19%)
    - Si la opción es *"Sin IVA"*: $\text{IVA CLP} = 0$

11. **Total Final de la Cotización**:
    $$\text{Total Final} = \text{Total Neto} + \text{IVA CLP}$$

---

## 📦 Catálogos y Semilla Inicial de Parámetros

Al iniciar la aplicación por primera vez, el sistema siembra automáticamente en la base de datos SQLite los valores por defecto del taller:

### 1. Tarifas Generales
| Parámetro | Valor Inicial | Descripción |
| :--- | :--- | :--- |
| **Tarifa Hora Máquina** | $1.000 CLP/h | Desgaste, consumo eléctrico y amortización |
| **Tarifa Hora CAD** | $6.000 CLP/h | Modelado, prototipado y escaneo 3D |
| **Margen sobre Producción** | 30% | Margen neto aplicado al costo de taller |
| **Merma de Material** | 10% | Purga, soportes y pérdidas de extrusión |
| **Costo Fijo de Pedido** | $0 CLP | Preparación base de cama de impresión |
| **Margen Mínimo Aceptable**| 15% | Alerta de resguardo financiero |
| **Tasa IVA** | 19% | Impuesto al valor agregado (Chile) |
| **Validez Cotización** | 7 días | Plazo comercial de vigencia |

### 2. Catálogo de Materiales
| Material | Costo / Kg | Factor Dificultad | Descripción |
| :--- | :--- | :--- | :--- |
| **No estoy seguro (asesoría)** | $17.000 CLP | 1.00 | Diagnóstico por técnico del taller |
| **PLA+** | $15.000 CLP | 1.00 | Estándar para prototipos rápidos |
| **PETG** | $17.000 CLP | 1.00 | Resistencia mecánica y térmica |
| **PETG-CF / Fibra de carbono**| $35.000 CLP | 1.20 | Uso estructural de alta rigidez |
| **TPU flexible** | $22.000 CLP | 1.30 | Impresión lenta de elastómeros |
| **Nylon** | $30.000 CLP | 1.30 | Resistencia a fatiga e impacto |

### 3. Tipos de Servicio
- `Solo impresión 3D`: Requiere fabricación aditiva (material + máquina).
- `Diseño CAD + impresión 3D`: Combina ingeniería inversa/CAD y manufactura.
- `Solo diseño 3D / digitalización CAD`: Exclusivo ingeniería (material=$0, máquina=$0).

### 4. Post-Procesos
- `Ninguno`: $0 CLP
- `Lijado básico`: $1.500 CLP por pieza
- `Lijado + imprimación`: $3.500 CLP por pieza
- `Pintura completa`: $6.000 CLP por pieza

### 5. Opciones de Urgencia y Plazos
- `Normal`: Recargo 0% | Plazo: *"3 a 5 días hábiles"*
- `Urgente`: Recargo 30% | Plazo: *"Por confirmar (evaluación express)"*
- `Solo cotizando`: Recargo 0% | Plazo: *"Según evaluación de factibilidad"*

### 6. Métodos de Entrega
- `Retiro en taller (Buin)`: $0 CLP
- `Envío por pagar (Starken / Chilexpress / Blue Express)`: $1.500 CLP (insumos de embalaje)

### 7. Escala de Descuento por Cantidad
- 1 a 4 piezas: **0%**
- 5 a 9 piezas: **5%**
- 10 a 24 piezas: **10%**
- 25 a 49 piezas: **15%**
- 50+ piezas: **20%**

---

## 💰 Manejo de Moneda CLP y Redondeo

De acuerdo con el estándar financiero de Chile (CLP):
- **No se utilizan centavos/decimales** en precios comerciales finales ni subtotales.
- Todas las fórmulas intermedias redondean de forma limpia utilizando `int(round(valor))`.
- La visualización en interfaz web y PDFs se formatea mediante puntos separadores de miles: `$15.000`, `$1.500`, `$120.000`.

---

## 📄 Generación y Descarga de PDF Formal

El módulo `backend/services/pdf_generator.py` genera un documento PDF profesional con **ReportLab**:
- **Encabezado Ejecutivo**: Logotipo de matriz3dlab, correlativo (`COT-YYYY-MM-XXXX`), fecha de emisión y fecha de expiración.
- **Datos del Cliente**: Nombre, WhatsApp / Instagram, correo electrónico y comuna.
- **Tabla Pormenorizada de Ítems**: Detalla cantidad, descripción del servicio, material, acabado y valor total.
- **Resumen Financiero**: Subtotal Neto, IVA (19% si aplica) y Total General en CLP.
- **Condiciones y Plazos**: Plazo de entrega acordado y vigencia comercial.
- **Datos de Transferencia Bancaria**:
  - Banco: **Banco de Chile**
  - Tipo de Cuenta: **Cuenta Corriente**
  - N° de Cuenta: **123-45678-90**
  - Titular: **matriz3dlab SpA**
  - RUT: **77.123.456-7**
  - Correo para comprobante: **contacto@matriz3dlab.cl**

> [!NOTE]
> La generación se procesa en memoria mediante `io.BytesIO` y se transmite en streaming HTTP, evitando conflictos de permisos de disco en contenedores Docker o carpetas compartidas. Adicionalmente, se guarda una copia de respaldo en la carpeta `./exports/`.

---

## 🐳 Despliegue Multi-Contenedor (Docker + PostgreSQL 16 Alpine)

La infraestructura opera como un stack desacoplado de dos servicios orquestados mediante **Docker Compose**:
1. **`db` (PostgreSQL 16 Alpine)**:
   - Contenedor aislado de base de datos relacional.
   - Volumen nombrado persistente `matriz3dlab_postgres_data`.
   - Healthcheck nativo (`pg_isready -U matriz_admin -d matriz3dlab_db`).
   - Puerto expuesto mapeado dinámicamente (`DB_PORT`, por defecto `5432`).
2. **`app` (FastAPI / Uvicorn)**:
   - Contenedor de backend sin privilegios root (`appuser:appgroup`).
   - Depende del servicio `db` mediante condición `service_healthy`.
   - Script de entrada `docker-entrypoint.sh`:
     1. Espera conectividad con la base de datos realizando sondeos progresivos.
     2. Ejecuta auto-migración de esquema (`init_db()` sincronizando `Base.metadata.create_all`).
     3. Verifica si las tablas críticas (`Tarifas Generales` o `Materiales`) están vacías; si lo están, ejecuta el sembrado automático inicial con todos los valores del libro Excel.
     4. Inicia el servidor de producción Uvicorn.
   - Volúmenes montados para logs (`./logs:/app/logs`) y exportaciones PDF (`./exports:/app/exports`).

### Detección Dinámica de Conflictos Multi-Puerto (App + DB)

Los scripts de despliegue (`deploy.ps1` y `deploy.sh`) comprueban la disponibilidad de **ambos puertos** en la máquina host antes de levantar los contenedores:
* Puerto de aplicación (`APP_PORT`, predeterminado `8000`).
* Puerto de base de datos (`DB_PORT`, predeterminado `5432`).

Si alguno de los dos puertos se encuentra en uso por otro proceso del sistema, el script busca y reasigna automáticamente el siguiente puerto libre disponible (o consulta interactivamente al usuario) y sincroniza el archivo `.env`.

#### En Windows (PowerShell)

```powershell
# Despliegue interactivo (asiste en la elección de puertos si hay colisiones)
.\deploy.ps1

# Despliegue desatendido (auto-asigna los siguientes puertos libres sin pausas)
.\deploy.ps1 -AutoPort

# Especificar puertos explícitos
.\deploy.ps1 -AppPort 8001 -DbPort 5433
```

#### En Linux / macOS (Bash)

```bash
chmod +x deploy.sh

# Modo interactivo
./deploy.sh

# Modo desatendido automático
./deploy.sh --auto-port

# Especificar puertos explícitos
./deploy.sh --app-port 8001 --db-port 5433
```

# Modo no interactivo con selección automática de puerto libre
./deploy.sh --auto-port

# Especificar puerto explícito
./deploy.sh --port 8005
```

### Arranque manual con Docker Compose

Si prefiere arrancar directamente con Docker:

```bash
# 1. Copiar variables de entorno
cp .env.example .env

# 2. Levantar los contenedores en segundo plano
docker compose up -d --build

# 3. Comprobar estado de los servicios
docker compose ps

# 4. Ver logs en tiempo real
docker compose logs -f matriz3dlab
```

Una vez levantado, abra su navegador web en:
- **Aplicación Web**: [http://localhost:8000](http://localhost:8000) (o el puerto detectado).
- **Acceso en Red Local (Taller / Móvil)**: `http://<IP-DEL-HOST>:8000` (disponible para smartphones, tablets y notebooks en la misma red Wi-Fi).

---

## 💻 Ejecución en Entorno Local (Sin Docker)

Si desea ejecutar el backend directamente en su máquina con Python 3.11+:

```bash
# 1. Crear y activar entorno virtual
python -m venv venv

# En Windows:
.\venv\Scripts\activate
# En Linux/macOS:
source venv/bin/activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Configurar archivo de variables
cp .env.example .env

# 4. Iniciar servidor de desarrollo con recarga automática
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

---

## 🧪 Ejecución de Pruebas Unitarias y de Integración

La suite de pruebas contiene 9 casos de prueba exhaustivos que validan:
- Fórmulas matemáticas y redondeo entero en CLP.
- Escalas de descuento por cantidad (0%, 5%, 10%, 15%, 20%).
- Casos especiales (servicios de solo diseño CAD sin impresión).
- CRUD de parámetros y catálogos.
- Creación de cotizaciones y ciclo de correlativos secuenciales.
- Transición de estados de cotización (`Emitida` $\rightarrow$ `Aprobada`).
- Descarga y cabeceras binarias de PDF.
- Exportación del archivo CSV para hojas de cálculo.
- Renderizado de las 4 vistas web (Cotizador, Cotización, Historial, Parámetros).

Para ejecutar las pruebas en un contenedor aislado:

```bash
docker run --rm -v "${PWD}:/app" -w /app python:3.11-slim bash -c "pip install -q -r requirements-dev.txt && pytest tests/ -v"
```

---

## ⚙️ Variables de Entorno

El archivo `.env` permite configurar el comportamiento de la aplicación:

| Variable | Descripción | Valor Predeterminado |
| :--- | :--- | :--- |
| `APP_PORT` | Puerto TCP en el que escucha la aplicación | `8000` |
| `APP_HOST` | Interfaz de red de enlace (`0.0.0.0` para Docker / LAN) | `0.0.0.0` |
| `APP_ENV` | Entorno de ejecución (`production` / `development`) | `production` |
| `DATABASE_URL` | Cadena de conexión SQLAlchemy (SQLite persistente) | `sqlite:////app/data/matriz3dlab.db` |
| `LOG_LEVEL` | Nivel mínimo de logging (`DEBUG`, `INFO`, `WARNING`, `ERROR`) | `INFO` |
| `LOG_PATH` | Ruta del archivo de registro rotativo | `/app/logs/matriz3dlab.log` |
| `PDF_EXPORT_PATH` | Carpeta de persistencia de archivos PDF generados | `/app/exports` |

---

## 📝 Sistema de Logs y Auditoría

La aplicación cuenta con un logger estructurado configurado en `backend/logger.py`:
- Emite logs con timestamps legibles en consola estándar (`stdout`).
- Registra eventos en un archivo persistente con rotación diaria automática a la medianoche (`TimedRotatingFileHandler`), conservando un historial de hasta 30 días en `./logs/matriz3dlab.log`.
- Se audita cada solicitud HTTP (método, ruta, IP de origen y código de respuesta), creación de cotizaciones con su correlativo asignado, descargas de PDF y cambios de estado.

---

## 📖 Documentación Interactiva de la API

La aplicación expone automáticamente la documentación de todos los endpoints REST:
- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Redoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **Endpoint de Monitoreo (Healthcheck)**: [http://localhost:8000/health](http://localhost:8000/health)

---

Desarrollado para **matriz3dlab** — Buin, Región Metropolitana, Chile.
Fabricación Aditiva, Escaneo 3D e Ingeniería de Prototipos.

