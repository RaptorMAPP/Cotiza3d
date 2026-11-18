"""
Enrutador REST API para operaciones con cotizaciones multi-pieza en matriz3dlab.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.quote import (
    OrderCalculationInput,
    OrderCalculationBreakdown,
    CotizacionCreate,
    CotizacionStatusUpdate,
    CotizacionResponse,
    GastoCotizacionCreate,
    GastoCotizacionResponse,
    RentabilidadResponse
)
from backend.services.quote_service import QuoteService
from backend.services.pdf_generator import PDFQuoteGenerator
from backend.logger import logger

api_router = APIRouter(prefix="/api/quotes", tags=["Cotizaciones API"])


@api_router.post(
    "/calculate",
    response_model=OrderCalculationBreakdown,
    summary="Cálculo dinámico en tiempo real del desglose de cotización multi-pieza en CLP"
)
def calculate_quote(payload: OrderCalculationInput, db: Session = Depends(get_db)) -> OrderCalculationBreakdown:
    try:
        return QuoteService.calculate_from_input(db, payload)
    except Exception as exc:
        logger.error("Error al calcular desglose: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error en los parámetros de cálculo: {str(exc)}"
        )


@api_router.post(
    "",
    response_model=CotizacionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear y emitir una nueva cotización formal multi-pieza con correlativo automático"
)
def create_quote(payload: CotizacionCreate, db: Session = Depends(get_db)) -> CotizacionResponse:
    try:
        return QuoteService.create_quote(db, payload)
    except Exception as exc:
        logger.error("Error al persistir cotización: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"No se pudo guardar la cotización: {str(exc)}"
        )


@api_router.get(
    "",
    response_model=List[CotizacionResponse],
    summary="Listar historial de cotizaciones con filtros"
)
def list_quotes(
    search: Optional[str] = Query(None, description="Búsqueda por cliente, WhatsApp, ciudad o folio"),
    status: Optional[str] = Query(None, description="Filtrar por estado"),
    date_from: Optional[str] = Query(None, description="Fecha desde (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="Fecha hasta (YYYY-MM-DD)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db)
) -> List[CotizacionResponse]:
    return QuoteService.list_quotes(
        db,
        search=search,
        status=status,
        date_from=date_from,
        date_to=date_to,
        skip=skip,
        limit=limit
    )


@api_router.get(
    "/export/csv",
    summary="Exportar historial de cotizaciones a archivo CSV delimitado para Excel"
)
def export_csv(
    search: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    csv_content = QuoteService.export_csv(
        db,
        search=search,
        status=status,
        date_from=date_from,
        date_to=date_to
    )
    filename = f"cotizaciones_matriz3dlab_{datetime_now_str()}.csv"
    return Response(
        content=csv_content.encode("utf-8-sig"),  # BOM para apertura directa en Excel
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@api_router.get(
    "/{quote_id}",
    response_model=CotizacionResponse,
    summary="Obtener cotización completa por ID con todas sus piezas"
)
def get_quote(quote_id: int, db: Session = Depends(get_db)) -> CotizacionResponse:
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cotización #{quote_id} no encontrada."
        )
    return quote


@api_router.put(
    "/{quote_id}",
    response_model=CotizacionResponse,
    summary="Actualizar una cotización existente preservando su correlativo"
)
def update_quote(
    quote_id: int,
    payload: CotizacionCreate,
    db: Session = Depends(get_db)
) -> CotizacionResponse:
    try:
        updated = QuoteService.update_quote(db, quote_id, payload)
        return updated
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err))
    except Exception as exc:
        logger.error("Error al actualizar cotización #%d: %s", quote_id, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"No se pudo actualizar la cotización: {str(exc)}"
        )


@api_router.delete(
    "/{quote_id}",
    summary="Eliminar una cotización y sus piezas asociadas"
)
def delete_quote(quote_id: int, db: Session = Depends(get_db)):
    deleted = QuoteService.delete_quote(db, quote_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cotización #{quote_id} no encontrada."
        )
    return {"success": True, "message": f"Cotización #{quote_id} eliminada exitosamente."}


@api_router.patch(
    "/{quote_id}/status",
    response_model=CotizacionResponse,
    summary="Actualizar estado de una cotización (Emitida, Aprobada, Rechazada, Entregada)"
)
@api_router.patch(
    "/{quote_id}/estado",
    response_model=CotizacionResponse,
    summary="Actualizar estado de una cotización (alias en español)"
)
@api_router.post(
    "/{quote_id}/estado",
    response_model=CotizacionResponse,
    summary="Actualizar estado de una cotización (alias POST en español)"
)
def update_quote_status(
    quote_id: int,
    payload: CotizacionStatusUpdate,
    db: Session = Depends(get_db)
) -> CotizacionResponse:
    try:
        updated = QuoteService.update_status(db, quote_id, payload.estado)
        if not updated:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Cotización #{quote_id} no encontrada."
            )
        return updated
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except Exception as exc:
        logger.error("Error al actualizar estado en API: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno al actualizar estado: {str(exc)}"
        )


# ==================== GASTOS REALES Y RENTABILIDAD ====================

@api_router.get(
    "/metrics/pipeline",
    summary="Resumen del flujo/embudo de cotizaciones y métricas de conversión"
)
def get_pipeline_metrics(db: Session = Depends(get_db)):
    return QuoteService.get_pipeline_metrics(db)


@api_router.get(
    "/{quote_id}/rentabilidad",
    response_model=RentabilidadResponse,
    summary="Auditoría de rentabilidad real vs costo presupuestado"
)
def get_quote_profitability(quote_id: int, db: Session = Depends(get_db)) -> RentabilidadResponse:
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Cotización #{quote_id} no encontrada.")

    return RentabilidadResponse(
        cotizacion_id=quote.id,
        correlativo=quote.correlativo,
        cliente_nombre=quote.cliente_nombre,
        estado=quote.estado,
        total_cobrado_neto=int(round(quote.total_neto or 0)),
        total_cobrado_final=int(round(quote.total_final or 0)),
        costo_teorico_produccion=quote.costo_teorico_produccion,
        total_gastos_reales=quote.total_gastos_reales,
        ganancia_real_neta=quote.ganancia_real_neta,
        margen_real_efectivo=quote.margen_real_efectivo,
        gastos=[GastoCotizacionResponse.model_validate(g) for g in (quote.gastos or [])]
    )


@api_router.post(
    "/{quote_id}/gastos",
    response_model=GastoCotizacionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un gasto real post-entrega"
)
def add_quote_expense(
    quote_id: int,
    payload: GastoCotizacionCreate,
    db: Session = Depends(get_db)
) -> GastoCotizacionResponse:
    try:
        gasto = QuoteService.add_gasto(
            db=db,
            quote_id=quote_id,
            categoria=payload.categoria,
            descripcion=payload.descripcion,
            monto=payload.monto,
            fecha=payload.fecha
        )
        return GastoCotizacionResponse.model_validate(gasto)
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err))
    except Exception as exc:
        logger.error("Error al registrar gasto: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"No se pudo registrar el gasto: {str(exc)}"
        )


@api_router.delete(
    "/{quote_id}/gastos/{gasto_id}",
    summary="Eliminar un gasto real imputado"
)
def delete_quote_expense(
    quote_id: int,
    gasto_id: int,
    db: Session = Depends(get_db)
):
    deleted = QuoteService.delete_gasto(db, quote_id, gasto_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gasto no encontrado.")
    return {"success": True, "message": f"Gasto #{gasto_id} eliminado exitosamente."}


@api_router.get(
    "/{quote_id}/pdf",
    summary="Generar y descargar documento PDF comercial de la cotización multi-pieza"
)
def download_quote_pdf(quote_id: int, db: Session = Depends(get_db)):
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cotización #{quote_id} no encontrada."
        )

    try:
        pdf_bytes = PDFQuoteGenerator.generate_pdf_bytes(quote)
        filename = f"{quote.correlative}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "Content-Length": str(len(pdf_bytes))
            }
        )
    except Exception as exc:
        logger.error("Error al generar PDF de cotización %s: %s", quote.correlative, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al compilar documento PDF: {str(exc)}"
        )


def datetime_now_str() -> str:
    from datetime import datetime
    return datetime.now().strftime("%Y%m%d_%H%M%S")
