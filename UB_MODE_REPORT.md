# Auditoría Arquitectónica y de Calidad UB-Mode — `Cotiza3d`

> **Modo de Auditoría:** Estricto Read-Only (`ub-mode` + `core-engineering` + `legacy-and-wip` + `verification-workflow`). Ningún archivo fuente ha sido modificado ni se han ejecutado comandos en el entorno.

---

## 1. Resumen Ejecutivo y Clean Code Score

**Clean Code Score:** **`6.4 / 10`** — **Veredicto:** *Requiere refactorización focalizada*

`Cotiza3d` (`matriz3dlab`) presenta la base arquitectónica más madura del lote auditado: separa enrutadores REST/Web, esquemas Pydantic v2, servicios de negocio (`QuotingEngine`, `QuoteService`, `QuoteAnalyticsService`) y modelos SQLAlchemy 2, respaldados por una suite real de pruebas orientadas al comportamiento (`tests/`). Sin embargo, incumple los umbrales deterministas de `ub-mode` por tres causas estructurales: **(1)** `58` funciones superan `CRAP >= 10` (incluyendo controladores de formulario con `CC = 40` y un motor JavaScript inline de `345` líneas con `CC = 38`), **(2)** duplicación estructural `0.85–1.00` en el CRUD de catálogos y **duplicación trans-lenguaje divergente** de las fórmulas financieras entre Python y JavaScript, y **(3)** condiciones de carrera / falta de atomicidad en la emisión de folios correlativos y artefactos operativos (`data/matriz3dlab.db`, `logs/`, `exports/*.pdf`, `.env`) presentes en el árbol de trabajo.

| Dimensión | Evaluación | Detalle Cuantitativo |
| :--- | :--- | :--- |
| **Clean Code Score** | **`6.4 / 10`** | Arquitectura sólida penalizada por hotspots de complejidad y divergencia DRY cliente/servidor |
| **Veredicto** | **Requiere refactorización focalizada** | Base funcional y testeada; requiere poda de complejidad y unificación de fuente de verdad |
| **Stack detectado** | Python 3 + FastAPI + SQLAlchemy 2 + Pydantic v2 + Jinja2/HTMX + Tailwind/JS + ReportLab | Persistencia dual SQLite / PostgreSQL containerizada con Docker |
| **LOC analizadas** | `8,789` LOC | `42` archivos de código (`246` funciones analizadas; `81` archivos totales) |
| **Cumplimiento `CRAP < 10`** | **Incumple (`58` hotspots)** | `58` funciones con `CRAP_0 >= 10`; `25` funciones críticas con `CC >= 10` (`CRAP_50` entre `22.5` y `240.0`) |
| **Estado `DRY < 0.8`** | **Incumple (`20` pares AST + motor JS duplicado)** | Similitud hasta `1.00` en `ParameterService` y `0.97` en `parametros.py`; motor CLP duplicado en `cotizador.html` |
| **Disciplina de Fronteras** | **Parcial / Buena base con fugas puntuales** | Acoplamiento circular `Cotizacion.reconciliation -> QuoteAnalyticsService`, SQL DDL manual en `init_db` y `except: pass` |
| **Idempotencia** | **Parcial** | `init_db`, `seed` y `PUT` idempotentes; `generate_next_correlative` hace `commit` anticipado y `POST` carece de deduplicación |
| **Calidad de Tests** | **Buena (`3` suites / `868` LOC)** | Tests de comportamiento real sobre `QuotingEngine`, API REST/HTMX/PDF y reconciliación; sin cobertura de JS ni concurrencia |

---

## 2. Hotspots `CRAP < 10` y Complejidad (`ub-mode` + `core-engineering`)

Con `CRAP(m) = CC^2 * (1 - cov)^3 + CC`, cualquier función sin cobertura (`cov = 0`) con `CC >= 3` alcanza `CRAP >= 12`, e incluso con una cobertura del `50%` toda función con `CC >= 8` supera `CRAP >= 16`. En `Cotiza3d` existen **`58` funciones sobre el umbral**, concentradas en el parseo defensivo de formularios, el motor de telemetría JS embebido y la auto-migración SQL.

### Top Hotspots Verificados en Código Fuente

| Archivo | Función | Líneas | Longitud (`<= 40`) | `CC` | Anidamiento (`<= 2`) | `CRAP` (`cov=0%` / `cov=50%`) | Causa Raíz Verificada |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| [cotizador.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/cotizador.py#L232-L305) | `save_quote_form` | `232-305` | **74** | **40** | 1 | **1640 / 240.0** | Mezcla extracción/coerción manual de más de 15 claves duales (`es`/`en` con cadenas `or`), validación HTTP, construcción de DTOs y bifurcación crear/actualizar en el controlador. |
| [cotizador.html](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/templates/cotizador.html#L859-L1203) | `recalcularTelemetria` | `859-1203` | **345** | **38** | **3** | **1482 / 218.5** | Función monolítica client-side que combina lectura DOM, cálculo completo de piezas/hardware/CAD/urgencia/IVA y renderizado de plantillas HTML mediante interpolación de strings. |
| [database.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/database.py#L94-L176) | `init_db` | `94-176` | **83** | **23** | **7** | **552 / 89.1** | Auto-migración artesanal bifurcada por dialecto (`postgresql` vs `sqlite`) con múltiples bloques `try/except`, inspección `PRAGMA table_info` y `ALTER TABLE` imperativos anidados. |
| [cotizador.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/cotizador.py#L178-L228) | `partial_calculate` | `178-228` | **51** | **23** | 1 | **552 / 89.1** | Repite exactamente la cadena de coerción `or` / `try-float` de `save_quote_form` sobre `request.form()` antes de invocar `QuoteService.calculate_from_input`. |
| [cotizador.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/cotizador.py#L30-L174) | `cotizador_view` | `30-174` | **145** | **22** | **3** | **506 / 82.5** | Carga 6 catálogos, construye estado por defecto, hidrata edición/duplicación (`edit_id`/`from_id`), ejecuta cálculo inicial y arma un diccionario de contexto de 19 claves. |
| [calculator.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/calculator.py#L176-L282) | `QuotingEngine.compute_order` | `176-282` | **107** | **18** | 2 | **342 / 58.5** | Resuelve fallbacks de catálogo, itera piezas y hardware, agrega totales físicos y calcula CAD, urgencia, embalaje e IVA en un solo método de 107 líneas (aunque bien cubierto en `test_calculator.py`). |
| [historial.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/historial.py#L122-L194) | `save_quote_actuals_web` | `122-194` | **73** | **17** | **3** | **306 / 53.1** | Deserialización manual campo por campo de `request.form()` con 4 bloques `try/except ValueError: pass` para consumos reales de orden e ítems dinámicos. |
| [quote_analytics_service.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/quote_analytics_service.py#L61-L82) | `_calculate_estimated_costs` | `61-82` | 22 | **16** | 0 | **272 / 48.0** | Uso intensivo de operadores coalescentes `or` sobre atributos anulables (`it.costo_material_unitario or 0.0`, `it.cantidad or 1`) que inflan las ramas ciclomáticas. |
| [quote_analytics_service.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/quote_analytics_service.py#L132-L192) | `calculate_reconciliation` | `132-192` | **61** | **15** | 0 | **240 / 43.1** | Ensamblado de conciliación presupuestado vs. real y construcción de diccionario plano de 26 llaves sin Value Object tipado. |
| [historial.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/historial.py#L64-L107) | `update_quote_status_web` | `64-107` | **44** | **15** | **3** | **240 / 43.1** | Endpoint híbrido que negocia manualmente `application/json` vs `Form` y bifurca respuestas `JSONResponse` vs `RedirectResponse` en cada rama de éxito/error. |
| [helpers.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/helpers.py#L76-L143) | `_parse_items_multilist` / `_parse_items_json` / `_parse_items_fallback` | `76-143` | 17-24 | **13-14** | 1 | **182-210 / 34-38** | Coerción defensiva con operadores ternarios repetidos por cada atributo al soportar tres formatos distintos de payload HTML. |
| [cotizador.html](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/templates/cotizador.html#L1321-L1401) | `processModelFiles` / `renderHardware` | `720-799`, `1321-1401` | **80-81** | **12** | **2-3** | **156 / 30.0** | Lógica heurística de estimación de gramos/horas por tamaño de archivo 3D mezclada con construcción imperativa de HTML en el template. |
| [parameter_service.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/parameter_service.py#L25-L82) | `get_or_create_general_rates` | `25-82` | **58** | **11** | 2 | **132 / 26.1** | Inicialización de fila singleton combinada con parcheo campo a campo de columnas bancarias nulas en cada lectura. |
| [calculator.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/calculator.py#L31-L57) | `get_quantity_discount_percent` | `31-57` | 27 | **10** | **4** | **110 / 22.5** | Bucle anidado sobre tramos de BD seguido de escalera `if/elif` hardcodeada de respaldo. |

### Módulos que Exceden el Límite Modular (`250–300` líneas, `core-engineering`)

Once archivos de producción (más dos de pruebas) superan el umbral modular:
- [cotizador.html](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/templates/cotizador.html#L1-L1412) (`1,412` LOC — contiene ~750 líneas de JavaScript inline que deberían residir en módulos bajo `static/js/`)
- [historial.html](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/templates/historial.html#L1-L826) (`826` LOC)
- [quote_service.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/quote_service.py#L1-L479) (`479` LOC)
- [quote.py (models)](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/models/quote.py#L1-L391) (`391` LOC — sobrecargado con 20+ `@property` de compatibilidad y analítica)
- [quote.py (schemas)](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/schemas/quote.py#L1-L375) (`375` LOC)
- [parameter_service.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/parameter_service.py#L1-L361) (`361` LOC)
- [pdf_generator.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/pdf_generator.py#L1-L359) (`359` LOC)
- [quote_analytics_service.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/quote_analytics_service.py#L1-L339) (`339` LOC)
- [cotizador.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/cotizador.py#L1-L305) (`305` LOC)
- [calculator.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/calculator.py#L1-L282) (`282` LOC) y [historial.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/historial.py#L1-L259) (`259` LOC).

---

## 3. Duplicación Estructural (`DRY < 0.8`) y Código Muerto

### 3.1 Bloques con Similitud `>= 0.80` y Divergencia Trans-Lenguaje

1. **Clones CRUD de Catálogos en `ParameterService` (Similitud `0.85` a `1.00` — 15 pares cruzados):**
   - [parameter_service.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/parameter_service.py#L127-L342): `save_material` (`L127-L156`), `save_service_type` (`L168-L196`), `save_post_process` (`L208-L229`), `save_urgency_option` (`L241-L269`), `save_delivery_method` (`L281-L302`, **`1.00` idéntico estructuralmente** a `save_post_process`) y `save_quantity_discount` (`L314-L342`), además de sus 6 métodos `delete_*` gemelos.
   - **Extracción cohesiva propuesta:** Definir un helper interno tipado `_upsert_catalog_entity(db: Session, model_cls: Type[T], entity_id: Optional[int], **fields) -> T` y `_delete_catalog_entity(db: Session, model_cls: Type[T], entity_id: int) -> bool` dentro de `ParameterService`, manteniendo las firmas públicas intactas para no romper contratos existentes (`legacy-and-wip`).

2. **Handlers Web de Catálogos en `parametros.py` (Similitud `0.97`):**
   - [parametros.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/parametros.py#L103-L211): `save_material_web` (`L103-L112`), `save_service_web` (`L122-L131`), `save_post_process_web` (`L141-L149`), `save_urgency_web` (`L159-L168`), `save_delivery_web` (`L178-L186`) y `save_discount_web` (`L196-L205`).
   - **Extracción cohesiva propuesta:** Centralizar la respuesta `RedirectResponse` con ancla (`_redirect_saved(anchor: str)`) y validar formularios mediante esquemas Pydantic `Form` dedicados.

3. ** Deserialización de Encabezado de Formulario en `cotizador.py`:**
   - [cotizador.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/cotizador.py#L183-L218) (`partial_calculate`) y [cotizador.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/cotizador.py#L237-L287) (`save_quote_form`) repiten línea por línea la extracción bilingüe (`cliente_nombre`/`client_name`, `horas_diseno_cad`/`cad_design_hours`, etc.).
   - **Extracción cohesiva propuesta:** Extraer `parse_order_header_from_form(form_dict, form) -> OrderCalculationInput` en [helpers.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/helpers.py#L1-L157).

4. **Coerción Numérica en Esquemas (`0.88`):**
   - [quote.py (schemas)](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/schemas/quote.py#L11-L44): `_coerce_float` (`L11-L26`) y `_coerce_int_qty` (`L29-L44`) comparten la misma normalización de comas/strings; `_coerce_int_qty` puede delegar directamente en `max(1, int(_coerce_float(v, default=1.0)))`.

5. **HALLAZGO CRÍTICO — Duplicación Divergente del Motor de Cotización (Python vs. JavaScript):**
   - [calculator.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/calculator.py#L31-L261) (`QuotingEngine`) está reimplementado manualmente en JavaScript dentro de [cotizador.html](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/templates/cotizador.html#L851-L978) (`getQuantityDiscountPercent` + `recalcularTelemetria`), produciendo **discrepancias financieras reales** entre la vista previa en vivo (`0ms`) y el precio persistido/PDF:
     - **Tramo del 15% de descuento:** En JS (`cotizador.html:853`) se aplica desde `qty >= 20`, mientras que en Python (`calculator.py:51`) el tramo oficial es `quantity >= 25` (además, JS ignora la tabla `QuantityDiscount` configurable en `/parametros`!).
     - **Fallbacks distintos:** JS usa `margen_produccion: 40` (`L866`) y costo PLA+ `16000` (`L906`), frente a `30.0` y `15000.0` en backend (`calculator.py:205`, `parameter_service.py:34`).
     - **Servicio sin impresión (`Solo diseño 3D`):** En Python (`calculator.py:84-95`), cuando `includes_printing` es `False`, material y máquina valen `0`; en JS (`cotizador.html:909-915`), `serviceSpec.includes_printing` **se ignora** y cobra igualmente filamento y máquina.

### 3.2 Candidatos a Código Muerto y Artefactos Basura en Workspace

- **Alias bilingües redundantes (~90 líneas):** En [models/quote.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/models/quote.py#L28-L85) se declaran `synonym(...)` de SQLAlchemy (`client_name`, `status`, `net_total`, `final_total`, etc.) y luego en las líneas `208-267` **se sobrescriben esos mismos nombres con `@property`**, anulando los `synonym` declarados arriba.
- **Artefactos de ejecución presentes en el directorio del proyecto:** A pesar de estar listados en [.gitignore](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/.gitignore#L1-L38), persisten en el workspace archivos de estado local que deben limpiarse o mantenerse fuera del control de versiones:
  - Base de datos local: `data/matriz3dlab.db`
  - secretos de entorno: `.env`
  - 16 archivos rotados de log: `logs/matriz3dlab.log` y `logs/matriz3dlab.log.2026-11-05` .. `2026-11-24`
  - PDFs generados de prueba: `exports/COT-2026-11-1001.pdf`, `1003.pdf`, `1004.pdf`.

---

## 4. Disciplina de Fronteras de Dominio (`Transport -> Domain -> Persistence`), Tipado e Idempotencia

### 4.1 Separación de Capas (`Transport -> Domain -> Persistence`)
- **Fortaleza:** `QuotingEngine` ([calculator.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/calculator.py#L27-L282)) es puro y determinista (no abre sesiones DB ni conoce HTTP).
- **Violaciones detectadas:**
  1. **Dependencia circular Modelo -> Servicio:** `Cotizacion.reconciliation` ([models/quote.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/models/quote.py#L202-L205)) importa e invoca `QuoteAnalyticsService.calculate_reconciliation(self)` desde la capa de entidad ORM.
  2. **Persistencia dispersa sin Repositorio:** `QuoteService` y `ParameterService` mezclan reglas de dominio con `db.query(...)`, `db.commit()` y `joinedload(...)`, y [main.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/main.py#L78-L94) ejecuta `SELECT 1` directamente contra `engine` en el endpoint `/health`.
  3. **Migraciones imperativas en arranque:** [database.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/database.py#L104-L168) ejecuta `ALTER TABLE` manuales con interpolación `f-string` sobre una tupla estática, duplicando además el propósito de `migrations/002_add_actual_reconciliation_columns.sql`.

### 4.2 Manejo de Errores, Observabilidad y Tipado Estático
- **Logging estructurado excelente:** No hay `print()` huérfanos; todos los módulos backend usan `backend.logger`.
- **Excepciones silenciadas (`core-engineering`):**
  - [historial.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/web_views/historial.py#L78-L85) (`L78`, `L84`, `L140`, `L149`, `L162`, `L170`): 6 bloques `except ...: pass` que ocultan payloads JSON/Form corruptos o números malformados convirtiéndolos silenciosamente en `""` o `None`.
  - [quote_service.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/quote_service.py#L356-L364) (`L356`, `L363`): `except ValueError: pass` ignora filtros `date_from`/`date_to` inválidos devolviendo resultados sin filtrar en lugar de reportar `400 Bad Request`.
  - [quotes_api.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/routers/quotes_api.py#L49-L54) (`L53`, `L142`, `L194`, `L230`): filtración de `str(exc)` crudo hacia el cliente externo en errores `500`, contraviniendo la sanitización de mensajes externos.
- **Tipado estático:** Faltan anotaciones de retorno/parámetros completas en todos los controladores de `web_views/` (`cotizador.py`, `historial.py`, `parametros.py`, `cotizacion.py`), `main.py` (`log_requests`, `health_check`) y validadores `mode="before"` en `schemas/quote.py`.

### 4.3 Evaluación Explícita de Idempotencia
- **Operaciones Idempotentes:** `init_db()` (`ADD COLUMN IF NOT EXISTS` / chequeo `PRAGMA`), `seed_initial_data_if_empty()` (*Insert-Only-If-Empty*), `PUT /api/parameters`, `PUT /api/quotes/{id}` (reemplaza hijos en transacción) y `PUT /api/quotes/{id}/actuals`.
- **Brechas Críticas de Idempotencia y Estado Compartido:**
  1. **Condición de carrera y commit prematuro en `generate_next_correlative`** ([quote_service.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/backend/services/quote_service.py#L96-L119)): lee `rates.folio_actual` sin `with_for_update()` y ejecuta `db.commit()` en la línea `117` **antes** de insertar `Cotizacion` en `create_quote` (`L263`). Si dos peticiones llegan en paralelo pueden colisionar en la restricción `UNIQUE(correlativo)`, y si el guardado de ítems falla, el folio ya quedó consumido permanentemente.
  2. **Doble envío en endpoints `POST`:** `POST /cotizaciones/guardar` (en creación), `POST /api/quotes` y `POST /historial/{id}/gastos` carecen de `Idempotency-Key` o token de formulario único; un doble clic o reintento de red duplica cotizaciones o gastos imputados.

---

## 5. Calidad de Tests (Comportamiento vs. Implementación)

`Cotiza3d` cuenta con **3 archivos de pruebas (`868` LOC, `30` funciones de test)** bien diseñados bajo principios `ub-mode`:
- [test_calculator.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/tests/test_calculator.py#L1-L285): Verifica contratos matemáticos exactos en CLP por ítem, agregación multi-pieza con urgencia + IVA, escalas de descuento (`1..100` unidades) y exclusión de costos de impresión cuando `includes_printing=False`. Cero mocks frágiles.
- [test_api.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/tests/test_api.py#L1-L481): Pruebas de integración extremo a extremo con `TestClient` y SQLite `:memory:` aislado (`StaticPool`), cubriendo `/health`, catálogos, `/api/quotes/calculate`, ciclo de vida de cotización, generación real de bytes `%PDF`, exportación CSV, vistas HTML de las 4 pestañas, HTMX `/partials/calculate`, bordes `400` y conciliación post-producción.
- [test_helpers.py](file:///c:/Users/Jano/PycharmProjects/PythonProject/VirtualEnv/Cotiza3d/tests/test_helpers.py#L1-L102): Verifica resiliencia ante JSON corrupto, listas paralelas `FormData` y fallback legacy.

**Brechas de cobertura observable:**
1. **Mutación compartida en fixture `session`:** En `test_api.py:42`, `setup_test_database` tiene `scope="session"`, acoplando el orden de ejecución entre tests que crean cotizaciones y consultan métricas globales del pipeline.
2. **Sin verificación de paridad Python <-> JS:** Ningún test detectó que `cotizador.html` calcula descuentos del 15% a las 20 unidades ni que ignora `includes_printing`.
3. **Casos borde faltantes:** Concurrencia/rollback en `generate_next_correlative`, fechas inválidas en `list_quotes` y cálculo de hardware con `aplicar_margen=False` en `test_calculator.py`.

---

## 6. Plan Priorizado de Unidades de Pulido `ub-mode` + Verificación Manual

### Unidad 1: Eliminar divergencia financiera Cliente/Servidor y adelgazar `cotizador.html`
- **Archivos acotados (3):**
  1. `templates/cotizador.html`
  2. `static/js/cotizador_telemetry.js` *(nuevo módulo extraído)*
  3. `tests/test_calculator.py`
- **Cambio de raíz:** Extraer los ~700 LOC de JS inline de `cotizador.html` a un módulo estático dedicado, inyectar `window.CATALOG_DISCOUNTS` desde el servidor, corregir `getQuantityDiscountPercent` para usar los tramos reales de BD (y fallback `>= 25`), respetar `serviceSpec.includes_printing` en JS, alinear fallbacks (`margen: 30`, `PLA+: 15000`) y separar el cálculo puro JS del renderizado DOM para bajar `CC` de `38` a `< 6`. Añadir tests de hardware con/sin margen en `test_calculator.py`.
- **Riesgo de compatibilidad (`legacy-and-wip`):** Bajo si se mantienen los aliases globales `window.recalcularTelemetria`, `window.addNewPartRow`, etc. usados por atributos `onclick`/`oninput` existentes.
- **Conventional Commit sugerido:** `fix(cotizador): unify client-side telemetry math with QuotingEngine rules`

### Unidad 2: Descomponer `cotizador.py` (`CC=40 -> <8`) y unificar parsing de formularios
- **Archivos acotados (3):**
  1. `backend/routers/web_views/helpers.py`
  2. `backend/routers/web_views/cotizador.py`
  3. `tests/test_helpers.py`
- **Cambio de raíz:** Extraer `parse_order_form(form_dict, form) -> OrderCalculationInput` en `helpers.py` utilizando los validadores de `OrderCalculationInput` en lugar de cadenas manuales de `or`/`try-except`, reutilizándolo tanto en `partial_calculate` como en `save_quote_form`, y extraer un helper `_build_cotizador_context(...)` para reducir `cotizador_view` a `< 35` líneas.
- **Riesgo de compatibilidad (`legacy-and-wip`):** Bajo; preserva rutas, nombres de campos legacy (`client_name`, `part_description`) y códigos HTTP `303`/`400`.
- **Conventional Commit sugerido:** `refactor(web): extract shared form parser to reduce cotizador CC below 8`

### Unidad 3: Eliminar duplicación CRUD (`DRY 1.00 -> <0.50`) en `ParameterService` y `parametros.py`
- **Archivos acotados (3):**
  1. `backend/services/parameter_service.py`
  2. `backend/routers/web_views/parametros.py`
  3. `tests/test_api.py`
- **Cambio de raíz:** Introducir `_upsert_catalog_item` y `_delete_catalog_item` genéricos dentro de `ParameterService` conservando intactas las firmas públicas `save_*` / `delete_*`, simplificar `get_or_create_general_rates` iterando un diccionario de defaults bancarios (`CC=11 -> 4`), y añadir anotaciones de tipos + helper `_redirect_parametros(anchor)` en `parametros.py`.
- **Riesgo de compatibilidad (`legacy-and-wip`):** Mínimo; contratos públicos de `ParameterService` y endpoints `/parametros/*` permanecen idénticos.
- **Conventional Commit sugerido:** `refactor(parameters): deduplicate catalog CRUD operations and add type hints`

### Unidad 4: Atomicidad/Idempotencia en folios, inversión de dependencia ORM y limpieza de `except: pass`
- **Archivos acotados (3):**
  1. `backend/services/quote_service.py`
  2. `backend/models/quote.py`
  3. `backend/routers/web_views/historial.py`
- **Cambio de raíz:** Hacer que `generate_next_correlative` actualice `rates.folio_actual` dentro de la **misma transacción** `db.flush()` de `create_quote` (con bloqueo de fila en PostgreSQL y reintento controlado ante `IntegrityError`), eliminar los `synonym` eclipsados por `@property` y desacoplar `Cotizacion.reconciliation` de `QuoteAnalyticsService`, y reemplazar los `except: pass` silenciosos en `historial.py` y `quote_service.py` por validación explícita con `logger.warning` y sanitización de errores HTTP `500`.
- **Riesgo de compatibilidad (`legacy-and-wip`):** Medio en plantillas Jinja2 que accedan a `quote.reconciliation` (pasar el objeto conciliado explícitamente desde la vista o mantener un adaptador delgado documentado mientras se migran las plantillas).
- **Conventional Commit sugerido:** `fix(quotes): make correlative generation transactional and remove silent excepts`

### Comandos Exactos de Verificación Manual (`verification-workflow`)
Ejecutar manualmente desde `c:\Users\Jano\PycharmProjects\PythonProject\VirtualEnv\Cotiza3d`:

```powershell
# 1. Verificación estática de sintaxis y tipado
python -m compileall backend tests
mypy backend --ignore-missing-imports

# 2. Linter y auditoría de complejidad ciclomática / código muerto
ruff check backend tests
radon cc backend -s -n C

# 3. Suite de pruebas de comportamiento y cobertura (meta CRAP < 10)
pytest tests/ -v --tb=short --cov=backend --cov-report=term-missing

# 4. Higiene de artefactos locales ignorados en Git (revisión no destructiva)
git status --ignored
```
