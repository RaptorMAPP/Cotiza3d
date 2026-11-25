"""
Paquete modular de vistas Web para matriz3dlab.
Agrupa los sub-enrutadores de las 4 pestañas del sistema:
1. Cotizador (cotizador_router)
2. Cotización Comercial (cotizacion_router)
3. Historial / Registro (historial_router)
4. Parámetros de Taller (parametros_router)
"""

from backend.routers.web_views.cotizador import cotizador_router
from backend.routers.web_views.cotizacion import cotizacion_router
from backend.routers.web_views.historial import historial_router
from backend.routers.web_views.parametros import parametros_router

__all__ = [
    "cotizador_router",
    "cotizacion_router",
    "historial_router",
    "parametros_router"
]
