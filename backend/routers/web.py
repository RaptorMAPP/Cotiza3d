"""
Enrutador de Vistas Web (Frontend SSR con Jinja2 y componentes reactivos HTMX) para Cotiza3D.
Orquesta de forma modular el flujo de trabajo de 4 pestañas idéntico al libro Excel de taller:
1. Cotizador (cotizador_router)
2. Cotización (cotizacion_router)
3. Historial / Registro (historial_router)
4. Parámetros (parametros_router)
"""

from fastapi import APIRouter, Depends
from backend.routers.web_views.cotizador import cotizador_router
from backend.routers.web_views.cotizacion import cotizacion_router
from backend.routers.web_views.historial import historial_router
from backend.routers.web_views.parametros import parametros_router
from backend.routers.web_views.setup import setup_router, guard_and_attach_context

web_router = APIRouter(include_in_schema=False)

# Rutas públicas de instalación inicial y acceso local
web_router.include_router(setup_router)

# Pestañas operativas protegidas por resguardo de onboarding y sesión opcional
protected_deps = [Depends(guard_and_attach_context)]
web_router.include_router(cotizador_router, dependencies=protected_deps)
web_router.include_router(cotizacion_router, dependencies=protected_deps)
web_router.include_router(historial_router, dependencies=protected_deps)
web_router.include_router(parametros_router, dependencies=protected_deps)
