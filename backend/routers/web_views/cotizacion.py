"""
Pestaña 2: Controlador Web para la Vista Formal de Cotización (Cliente Final).
"""

from typing import Optional
from fastapi import APIRouter, Request, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.quote import Cotizacion
from backend.services.parameter_service import ParameterService
from backend.services.quote_service import QuoteService
from backend.routers.web_views.templates import templates

cotizacion_router = APIRouter()


@cotizacion_router.get("/cotizacion", response_class=HTMLResponse)
def cotizacion_latest(db: Session = Depends(get_db)):
    """Si no se especifica ID, muestra la cotización más reciente o redirige al Cotizador."""
    latest = db.query(Cotizacion).order_by(Cotizacion.id.desc()).first()
    if latest:
        return RedirectResponse(url=f"/cotizacion/{latest.id}", status_code=status.HTTP_303_SEE_OTHER)
    return RedirectResponse(url="/cotizador", status_code=status.HTTP_303_SEE_OTHER)


@cotizacion_router.get("/cotizacion/{quote_id}", response_class=HTMLResponse)
def cotizacion_view(
    request: Request,
    quote_id: int,
    success: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Pestaña 2: Presentación comercial formal multi-pieza formateada para el cliente final."""
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        raise HTTPException(status_code=404, detail="Cotización no encontrada")

    rates = ParameterService.get_or_create_general_rates(db)

    return templates.TemplateResponse(
        request=request,
        name="cotizacion.html",
        context={
            "quote": quote,
            "rates": rates,
            "success": success == "1",
            "active_tab": "cotizacion",
            "page_title": f"Cotización {quote.correlative} - matriz3dlab"
        }
    )
