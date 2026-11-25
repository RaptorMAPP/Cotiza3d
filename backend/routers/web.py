"""
Enrutador de Vistas Web (Frontend SSR con Jinja2 y componentes reactivos HTMX) para matriz3dlab.
Orquesta de forma modular el flujo de trabajo de 4 pestañas idéntico al libro Excel de taller:
1. Cotizador (cotizador_router)
2. Cotización (cotizacion_router)
3. Historial / Registro (historial_router)
4. Parámetros (parametros_router)
"""

from fastapi import APIRouter
from backend.routers.web_views.cotizador import cotizador_router
from backend.routers.web_views.cotizacion import cotizacion_router
from backend.routers.web_views.historial import historial_router
from backend.routers.web_views.parametros import parametros_router

web_router = APIRouter(include_in_schema=False)

# Montar los sub-enrutadores modulares de cada pestaña
web_router.include_router(cotizador_router)
web_router.include_router(cotizacion_router)
web_router.include_router(historial_router)
web_router.include_router(parametros_router)
