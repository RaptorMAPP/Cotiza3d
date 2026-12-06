"""
Pestaña 3: Controlador Web para Historial de Cotizaciones, Pipeline de Ventas y Gastos Reales.
"""

from typing import Any, Dict, List, Optional, Tuple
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
            "page_title": "Historial y Registro - Cotiza3D"
        }
    )


async def _extract_status_from_request(request: Request) -> Tuple[str, bool]:
    """Extrae el nuevo estado solicitado soportando payloads JSON o formularios HTML."""
    is_json = "application/json" in request.headers.get("content-type", "")
    try:
        payload = await request.json() if is_json else await request.form()
        raw_status = payload.get("estado") if is_json else payload.get("new_status")
        fallback_status = payload.get("new_status") if is_json else payload.get("estado")
        return str(raw_status or fallback_status or ""), is_json
    except Exception as exc:
        logger.debug("No se pudo leer el estado desde la solicitud web: %s", exc)
        return "", is_json


def _status_error_response(is_json: bool, status_code: int, detail: str, error_slug: str) -> Response:
    """Construye la respuesta de error en formato JSON o redirección HTTP según el cliente."""
    if is_json:
        return JSONResponse(status_code=status_code, content={"success": False, "detail": detail})
    return RedirectResponse(url=f"/historial?error={error_slug}", status_code=status.HTTP_303_SEE_OTHER)


@historial_router.post("/historial/{quote_id}/estado")
@historial_router.post("/cotizaciones/{quote_id}/estado")
@historial_router.patch("/cotizaciones/{quote_id}/estado")
async def update_quote_status_web(
    request: Request,
    quote_id: int,
    db: Session = Depends(get_db)
):
    """Actualiza el estado de una cotización desde la interfaz web con soporte dual Form/JSON."""
    new_status, is_json = await _extract_status_from_request(request)
    try:
        updated = QuoteService.update_status(db, quote_id, new_status)
    except ValueError as val_err:
        logger.warning("Intento de cambio a estado no válido (%s) en cotización #%d: %s", new_status, quote_id, val_err)
        return _status_error_response(is_json, 400, str(val_err), "estado_invalido")
    except Exception as exc:
        logger.error("Error al actualizar estado en cotización #%d: %s", quote_id, exc, exc_info=True)
        return _status_error_response(is_json, 500, "Error interno del servidor al actualizar estado", "error_servidor")

    if not updated:
        return _status_error_response(is_json, 404, "Cotización no encontrada", "no_encontrada")
    if is_json:
        return JSONResponse(content={
            "success": True,
            "nuevo_estado": updated.estado,
            "correlativo": updated.correlativo
        })
    return RedirectResponse(url="/historial", status_code=status.HTTP_303_SEE_OTHER)


@historial_router.post("/historial/{quote_id}/eliminar")
def delete_quote_web(
    quote_id: int,
    db: Session = Depends(get_db)
):
    """Elimina una cotización y sus piezas asociadas."""
    QuoteService.delete_quote(db, quote_id)
    return RedirectResponse(url="/historial", status_code=status.HTTP_303_SEE_OTHER)


def _parse_optional_real_float(raw_val: Any) -> Optional[float]:
    """Convierte un campo opcional de consumo real a float no negativo o None si está vacío."""
    if raw_val is None or str(raw_val).strip() == "":
        return None
    try:
        return max(0.0, float(str(raw_val).strip().replace(",", ".")))
    except (ValueError, TypeError) as exc:
        logger.debug("Valor decimal de cierre real inválido (%r): %s", raw_val, exc)
        return None


def _parse_optional_real_int(raw_val: Any) -> Optional[int]:
    """Convierte un campo opcional de costo real en CLP a entero no negativo o None."""
    parsed_float = _parse_optional_real_float(raw_val)
    return int(round(parsed_float)) if parsed_float is not None else None


def _set_item_real_metric(item_data: Dict[str, Any], key: str, raw_val: Any) -> None:
    """Asigna una métrica real por pieza preservando None para vacíos e ignorando formatos inválidos."""
    if raw_val is None or str(raw_val).strip() == "":
        item_data[key] = None
        return
    try:
        item_data[key] = max(0.0, float(str(raw_val).strip().replace(",", ".")))
    except (ValueError, TypeError) as exc:
        logger.debug("Métrica real inválida para %s (%r): %s", key, raw_val, exc)


def _extract_actuals_payload(
    form: Any,
    items: List[Any]
) -> Tuple[Optional[float], Optional[int], List[Dict[str, Any]]]:
    """Extrae y sanea desde el formulario las métricas reales globales y por pieza."""
    horas_cad_reales = _parse_optional_real_float(form.get("horas_diseno_cad_reales"))
    embalaje_real = _parse_optional_real_int(form.get("costo_envio_embalaje_real_clp"))
    items_actuals: List[Dict[str, Any]] = []
    for it in items:
        item_data: Dict[str, Any] = {"item_id": it.id}
        _set_item_real_metric(item_data, "gramos_reales_totales", form.get(f"item_{it.id}_gramos_reales"))
        _set_item_real_metric(item_data, "horas_impresion_reales_totales", form.get(f"item_{it.id}_horas_reales"))
        items_actuals.append(item_data)
    return horas_cad_reales, embalaje_real, items_actuals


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
    horas_cad_reales, embalaje_real, items_actuals = _extract_actuals_payload(form, list(quote.items or []))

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
            "Content-Disposition": "attachment; filename=cotizaciones_cotiza3d.csv"
        }
    )
