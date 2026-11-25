---
name: stack-rules
description: Stack-specific conventions, constraints, and best practices for Python 3.11, FastAPI, SQLAlchemy 2, Pydantic v2, Jinja2, HTMX, ReportLab, and PostgreSQL in matriz3dlab.
---
### Python 3.11 & Typing Rules
- Enforce full type annotations across all functions (`int`, `float`, `str`, `List[...]`, `Optional[...]`, `Dict[...]`).
- Never pass untyped raw dictionaries across service boundaries; use Pydantic models.
- Keep all UI labels, code comments, log messages, and error descriptions strictly in Spanish.

### FastAPI & Architecture Rules
- Separate presentation concerns: Jinja2 SSR and HTMX partials live in `backend/routers/web.py`; JSON REST endpoints live in `backend/routers/*_api.py`.
- Always inject database sessions via `Depends(get_db)`. Never instantiate ad-hoc `SessionLocal()` inside route handlers.
- Handle expected domain errors with `HTTPException(status_code=4xx, detail="...")` and log unexpected exceptions with `logger.error(..., exc_info=True)`.

### SQLAlchemy 2.0 & Persistence Rules
- Model relationships must specify `cascade="all, delete-orphan"` and explicit `lazy="joined"` where eager-loading is needed.
- Never invoke `Base.metadata.drop_all()`. Use non-destructive, idempotent column syncs (`ALTER TABLE ... ADD COLUMN IF NOT EXISTS`) in `backend/database.py`.
- Enforce "Insert-Only-If-Empty" on catalogs: always check `.first()` or `.count() == 0` before inserting default seed records.

### Financial Math & Rounding Rules
- All monetary operations must use Chilean Pesos (CLP) rounded to clean integers (`int(round(...))`). Never store floating-point cents.
- Encapsulate all mathematical logic inside `QuotingEngine` (`backend/services/calculator.py`). Do not calculate prices in route handlers.

### Commercial Privacy & PDF Rules
- Strictly hide internal production metrics (filament grams, machine printing hours, machine hourly rate, material waste %) from client views (`templates/cotizacion.html`) and PDF exports (`backend/services/pdf_generator.py`).
- Hardware and CAD services must appear only as commercial line items (`Precio Unitario Neto` and `Subtotal Neto`), concealing internal unit cost and markup.

### HTMX & Template Rules
- In HTMX forms, use standard debounce triggers (`hx-trigger="input delay:200ms from:input, change from:select, recalculate from:body"`).
- Format all displayed currencies in Jinja2 templates via `|format_clp`.
