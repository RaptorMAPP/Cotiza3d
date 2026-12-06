---
name: project-context
description: Architecture, directory mapping, conventions, and exact operational commands for the Cotiza3D 3D printing workshop quotation platform.
---
### System Purpose
Web application for "Cotiza3D" (`https://github.com/RaptorMAPP/Cotiza3d`, Powered by Matriz DII), an open-source self-hosted 3D printing and CAD engineering workshop quotation platform. Handles multi-item quotation engineering, volume discounts, hardware/fasteners billing, geometric STL/3MF estimation, ES/EN i18n, real-time HTMX breakdown, and client-facing ReportLab PDF generation.

### Tech Stack
- **Runtime & Framework:** Python 3.11 (`python:3.11-slim`), FastAPI (`>=0.110.0`), Uvicorn (`>=0.28.0`), Jinja2 (`>=3.1.3`), HTMX.
- **Data & ORM:** PostgreSQL 16 Alpine (`psycopg2-binary>=2.9.9`), SQLite (`:memory:` / local file fallback), SQLAlchemy (`>=2.0.28`).
- **Validation & Settings:** Pydantic v2 (`>=2.6.4`), `pydantic-settings` (`>=2.2.1`).
- **Document Generation:** ReportLab (`>=4.1.0`) with custom Canvas page numbering.
- **Testing & Tooling:** Pytest (`>=8.0.0`), HTTPX (`>=0.27.0`), Docker Multi-stage, Docker Compose v2.

### Architecture & Key Paths
- `backend/main.py`: ASGI entrypoint, lifespan startup (auto-migration & check-seed), middleware, static and router mounts.
- `backend/config.py`: Centralized Pydantic `BaseSettings` reading `.env` (ports, credentials, currency, validity days).
- `backend/database.py`: SQLAlchemy engine, `SessionLocal`, connection retry loop, `init_db()` idempotent column migrations.
- `backend/models/`: ORM entities (`parameters.py`: GeneralRates, Material, ServiceType, PostProcess, UrgencyOption, DeliveryMethod, QuantityDiscount; `quote.py`: Cotizacion, CotizacionItem, CotizacionHardware, GastoCotizacion).
- `backend/schemas/`: Pydantic validation and serialization models (`parameters.py`, `quote.py`).
- `backend/services/`: Pure business logic (`calculator.py`: `QuotingEngine`, `parameter_service.py`: catalog CRUD, `quote_service.py`: sequential `COT-YYYY-MM-XXX` correlatives & order workflows, `pdf_generator.py`: PDF invoices).
- `backend/routers/`: HTTP controllers (`web.py`: SSR views and HTMX partial endpoints; `quotes_api.py`, `parameters_api.py`: REST API).
- `templates/`: Jinja2 UI templates (`cotizador.html`, `cotizacion.html`, `historial.html`, `parametros.html`, `partials/calculation_summary.html`).
- `static/`: Static assets (`css/styles.css`, `js/app.js`, `img/logo.svg`).
- `tests/`: Integration & unit test suites (`test_calculator.py`, `test_api.py`).
- `deploy.ps1` / `deploy.sh`: Port collision detection (8000/5432) and automated docker compose deployment.

### Detected Conventions
- **Language:** All UI labels, flash messages, logs, comments, and schemas are strictly Spanish.
- **Currency & Rounding:** Chilean Pesos (CLP), formatted as `$X.XXX` without decimals (`int(round(...))`).
- **Commercial Boundary:** Technical metrics (grams, machine hours, waste %, base costs, profit margins) are strictly hidden from client HTML (`cotizacion.html`) and PDF exports.
- **Correlative Sequencing:** Strict sequential format `COT-YYYY-MM-XXX` managed atomically via `GeneralRates.folio_actual`.
- **Non-Destructive Seeding:** "Insert-Only-If-Empty" check prevents overwriting live workshop rates on container reboot.

### Exact Operational Commands
- Start dev server: `uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload`
- Deploy stack: `docker compose up -d --build` (or `.\deploy.ps1 -AutoPort` / `./deploy.sh --auto-port`)
- Stop stack: `docker compose down`
- Container logs: `docker compose logs -f app`
- Run test suite: `pytest -v` (or `pytest tests/test_calculator.py tests/test_api.py -v`)
- Healthcheck: `curl -f http://localhost:8000/health`

### Current State & Critical Paths
- `backend/database.py`: Contains sensitive auto-migration logic; never introduce destructive `drop_all` or unconditional seeding.
- `backend/services/pdf_generator.py`: High layout sensitivity (ReportLab Pt/cm tables, flowables, page breaks); avoid regression in print styling.
- Operator owns container lifecycle and test execution; do not run docker restart/down or test runners without user consent.
