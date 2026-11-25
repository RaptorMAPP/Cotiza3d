"""
Pestaña 3: Controlador Web para Historial de Cotizaciones, Pipeline de Ventas y Gastos Reales.
"""

from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, Response
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.services.quote_service import QuoteService
from backend.services.quote_analytics_service import QuoteAnalyticsService
from backend.routers.web_views.templates import templates
from backend.logger import logger

historial_router = APIRouter()


@historial_router.get("/historial", response_class=HTMLResponse)
def historial_view(
    request: Request,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Pestaña 3: Registro y base de datos con filtros combinados, métricas de embudo y gastos."""
    # Soportar parámetro 'status' o 'status_filter'
    query_status = request.query_params.get("status") or status_filter

    quotes = QuoteService.list_quotes(
        db,
        search=search,
        status=query_status,
        date_from=date_from,
        date_to=date_to,
        limit=200
    )

    metrics = QuoteAnalyticsService.get_pipeline_metrics(db)
    statuses = ["Borrador", "Emitida", "Aprobada", "Rechazada", "Entregada"]

    return templates.TemplateResponse(
        request=request,
        name="historial.html",
        context={
            "quotes": quotes,
            "metrics": metrics,
            "search": search or "",
            "status_filter": query_status or "",
            "date_from": date_from or "",
            "date_to": date_to or "",
            "statuses": statuses,
            "active_tab": "historial",
            "page_title": "Historial y Registro - matriz3dlab"
        }
    )


@historial_router.post("/historial/{quote_id}/estado")
@historial_router.post("/cotizaciones/{quote_id}/estado")
@historial_router.patch("/cotizaciones/{quote_id}/estado")
async def update_quote_status_web(
    request: Request,
    quote_id: int,
    db: Session = Depends(get_db)
):
    """Actualiza el estado de una cotización desde la interfaz web con soporte dual Form/JSON."""
    new_status = ""
    content_type = request.headers.get("content-type", "")
    is_json = "application/json" in content_type

    if is_json:
        try:
            body = await request.json()
            new_status = str(body.get("estado") or body.get("new_status") or "")
        except Exception:
            pass
    else:
        try:
            form = await request.form()
            new_status = str(form.get("new_status") or form.get("estado") or "")
        except Exception:
            pass

    try:
        updated = QuoteService.update_status(db, quote_id, new_status)
        if not updated:
            if is_json:
                return JSONResponse(status_code=404, content={"success": False, "detail": "Cotización no encontrada"})
            return RedirectResponse(url="/historial?error=no_encontrada", status_code=status.HTTP_303_SEE_OTHER)

        if is_json:
            return JSONResponse(content={"success": True, "nuevo_estado": updated.estado, "correlativo": updated.correlativo})

        return RedirectResponse(url="/historial", status_code=status.HTTP_303_SEE_OTHER)
    except ValueError as val_err:
        logger.warning("Intento de cambio a estado no válido (%s) en cotización #%d: %s", new_status, quote_id, val_err)
        if is_json:
            return JSONResponse(status_code=400, content={"success": False, "detail": str(val_err)})
        return RedirectResponse(url="/historial?error=estado_invalido", status_code=status.HTTP_303_SEE_OTHER)
    except Exception as exc:
        logger.error("Error al actualizar estado en cotización #%d: %s", quote_id, exc, exc_info=True)
        if is_json:
            return JSONResponse(status_code=500, content={"success": False, "detail": "Error interno del servidor al actualizar estado"})
        return RedirectResponse(url="/historial?error=error_servidor", status_code=status.HTTP_303_SEE_OTHER)


@historial_router.post("/historial/{quote_id}/eliminar")
def delete_quote_web(
    quote_id: int,
    db: Session = Depends(get_db)
):
    """Elimina una cotización y sus piezas asociadas."""
    QuoteService.delete_quote(db, quote_id)
    return RedirectResponse(url="/historial", status_code=status.HTTP_303_SEE_OTHER)


@historial_router.post("/historial/{quote_id}/consumo-real")
@historial_router.post("/cotizaciones/{quote_id}/consumo-real")
async def save_quote_actuals_web(
    request: Request,
    quote_id: int,
    db: Session = Depends(get_db)
):
    """Guarda las métricas de consumo real de producción (gramos, horas de máquina, CAD y embalaje)."""
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        return RedirectResponse(url="/historial?error=no_encontrada", status_code=status.HTTP_303_SEE_OTHER)

    form = await request.form()

    # Horas CAD reales
    horas_cad_raw = form.get("horas_diseno_cad_reales")
    horas_cad_reales: Optional[float] = None
    if horas_cad_raw is not None and str(horas_cad_raw).strip() != "":
        try:
            horas_cad_reales = max(0.0, float(horas_cad_raw))
        except ValueError:
            pass

    # Embalaje / Envíos real
    embalaje_raw = form.get("costo_envio_embalaje_real_clp")
    embalaje_real: Optional[int] = None
    if embalaje_raw is not None and str(embalaje_raw).strip() != "":
        try:
            embalaje_real = max(0, int(round(float(embalaje_raw))))
        except ValueError:
            pass

    # Consumo por ítem
    items_actuals = []
    for it in (quote.items or []):
        g_raw = form.get(f"item_{it.id}_gramos_reales")
        h_raw = form.get(f"item_{it.id}_horas_reales")

        item_data: dict = {"item_id": it.id}
        if g_raw is not None and str(g_raw).strip() != "":
            try:
                item_data["gramos_reales_totales"] = max(0.0, float(g_raw))
            except ValueError:
                pass
        else:
            item_data["gramos_reales_totales"] = None

        if h_raw is not None and str(h_raw).strip() != "":
            try:
                item_data["horas_impresion_reales_totales"] = max(0.0, float(h_raw))
            except ValueError:
                pass
        else:
            item_data["horas_impresion_reales_totales"] = None

        items_actuals.append(item_data)

    try:
        QuoteAnalyticsService.save_actuals(
            db=db,
            quote=quote,
            horas_cad_reales=horas_cad_reales,
            costo_embalaje_real=embalaje_real,
            items_actuals=items_actuals
        )
        return RedirectResponse(
            url=f"/historial?cierre_guardado=1#quote-{quote_id}",
            status_code=status.HTTP_303_SEE_OTHER
        )
    except Exception as exc:
        logger.error("Error al registrar cierre real en cotización #%d: %s", quote_id, exc, exc_info=True)
        return RedirectResponse(
            url=f"/historial?error=cierre_fallido#quote-{quote_id}",
            status_code=status.HTTP_303_SEE_OTHER
        )


@historial_router.post("/historial/{quote_id}/gastos")
def add_quote_expense_web(
    quote_id: int,
    categoria: str = Form("Otros"),
    descripcion: str = Form(...),
    monto: int = Form(...),
    db: Session = Depends(get_db)
):
    """Registra un gasto real post-entrega imputado a una cotización."""
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        return RedirectResponse(url="/historial?error=no_encontrada", status_code=status.HTTP_303_SEE_OTHER)

    try:
        QuoteAnalyticsService.add_gasto(
            db=db,
            quote=quote,
            categoria=categoria,
            descripcion=descripcion,
            monto=monto
        )
        return RedirectResponse(url=f"/historial?gasto_guardado=1#quote-{quote_id}", status_code=status.HTTP_303_SEE_OTHER)
    except Exception as exc:
        logger.error("Error al registrar gasto en cotización #%d: %s", quote_id, exc, exc_info=True)
        return RedirectResponse(url="/historial?error=gasto_fallido", status_code=status.HTTP_303_SEE_OTHER)


@historial_router.post("/historial/{quote_id}/gastos/{gasto_id}/eliminar")
def delete_quote_expense_web(
    quote_id: int,
    gasto_id: int,
    db: Session = Depends(get_db)
):
    """Elimina un gasto imputado a una cotización."""
    QuoteAnalyticsService.delete_gasto(db, quote_id, gasto_id)
    return RedirectResponse(url=f"/historial?gasto_eliminado=1#quote-{quote_id}", status_code=status.HTTP_303_SEE_OTHER)


@historial_router.get("/cotizaciones/export/csv")
def export_quotes_csv_web(
    search: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Exporta el historial filtrado de cotizaciones a formato CSV delimitado por punto y coma."""
    quotes = QuoteService.list_quotes(
        db,
        search=search,
        status=status,
        date_from=date_from,
        date_to=date_to,
        limit=2000
    )
    csv_content = QuoteAnalyticsService.export_csv(quotes)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=cotizaciones_matriz3dlab.csv"
        }
    )
