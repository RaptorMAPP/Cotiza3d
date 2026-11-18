"""
Punto de Entrada Principal de la Aplicación FastAPI para matriz3dlab.
Orquesta middlewares, ciclo de vida (lifespan), archivos estáticos y enrutadores.
"""

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse

from backend.config import settings
from backend.logger import logger
from backend.database import init_db, test_db_connection, seed_initial_data_if_empty, SessionLocal
from backend.services.parameter_service import ParameterService
from backend.routers.web import web_router
from backend.routers.quotes_api import api_router
from backend.routers.parameters_api import parameters_api


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manejo del ciclo de vida del servidor web."""
    logger.info("==================================================")
    logger.info("Iniciando servicio matriz3dlab en modo: %s", settings.APP_ENV)
    logger.info("Configuración de Base de Datos: %s", settings.get_database_url().split("@")[-1] if "@" in settings.get_database_url() else settings.get_database_url())
    logger.info("Puerto configurado: %d", settings.APP_PORT)
    logger.info("==================================================")

    # 1. Verificar conectividad y auto-migración
    try:
        if not test_db_connection(max_retries=10, retry_delay=1.5):
            raise RuntimeError("Fallo de conexión persistente con la base de datos.")
        init_db()
        seed_initial_data_if_empty()
        logger.info("Verificación y preparación de base de datos completada exitosamente.")
    except Exception as exc:
        logger.critical("Fallo al inicializar la base de datos: %s", exc, exc_info=True)
        raise

    yield

    logger.info("Apagando servicio matriz3dlab de manera ordenada.")


app = FastAPI(
    title="matriz3dlab - Sistema de Cotización y Taller 3D",
    description="Aplicación web multi-pestaña inspirada en libro Excel de taller 3D con ReportLab, SQLite y Docker.",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Archivos estáticos
base_dir = Path(__file__).resolve().parent.parent
static_dir = base_dir / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Middleware de auditoría para solicitudes HTTP."""
    client_ip = request.client.host if request.client else "unknown"
    logger.debug("HTTP IN: %s %s desde %s", request.method, request.url.path, client_ip)
    try:
        response = await call_next(request)
        return response
    except Exception as exc:
        logger.error("Excepción no controlada en %s %s: %s", request.method, request.url.path, exc, exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"detail": "Error interno del servidor. Por favor consulte los registros del sistema."}
        )


@app.get("/health", tags=["Monitoreo"], summary="Verificación de estado de salud del servicio")
def health_check():
    """Endpoint de monitoreo para Docker y balanceadores."""
    db_status = "connected"
    try:
        from sqlalchemy import text
        from backend.database import engine
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"unhealthy: {str(exc)}"

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": db_status
    }


# Registrar Enrutadores
app.include_router(web_router)
app.include_router(api_router)
app.include_router(parameters_api)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG
    )

