"""
Enrutador REST API para Gastos Reales y Rentabilidad Post-Entrega en matriz3dlab.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.expense import (
    GastoCotizacionCreate,
    GastoCotizacionResponse,
    RentabilidadResponse,
    CotizacionActualsInput,
    ReconciliationResponse,
    ReconciliationItemDetail
)
from backend.services.quote_service import QuoteService
from backend.services.quote_analytics_service import QuoteAnalyticsService
from backend.logger import logger

expenses_router = APIRouter(prefix="", tags=["Gastos y Rentabilidad API"])


@expenses_router.get(
    "/metrics/pipeline",
    summary="Resumen del flujo/embudo de cotizaciones y métricas de conversión"
)
def get_pipeline_metrics(db: Session = Depends(get_db)):
    """Retorna las métricas agregadas del pipeline por estado comercial."""
    return QuoteAnalyticsService.get_pipeline_metrics(db)


@expenses_router.get(
    "/{quote_id}/rentabilidad",
    response_model=RentabilidadResponse,
    summary="Auditoría de rentabilidad real vs costo presupuestado"
)
def get_quote_profitability(quote_id: int, db: Session = Depends(get_db)) -> RentabilidadResponse:
    """Calcula y audita el margen real obtenido contrastando precio final y gastos incurridos."""
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cotización #{quote_id} no encontrada."
        )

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


@expenses_router.get(
    "/{quote_id}/reconciliation",
    response_model=ReconciliationResponse,
    summary="Auditoría de conciliación de producción: Estimado vs. Real"
)
def get_quote_reconciliation(quote_id: int, db: Session = Depends(get_db)) -> ReconciliationResponse:
    """Calcula la conciliación completa entre recursos presupuestados y consumo real medido."""
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cotización #{quote_id} no encontrada."
        )

    rec = QuoteAnalyticsService.calculate_reconciliation(quote)
    items_pydantic = [ReconciliationItemDetail(**it) for it in rec["items"]]
    gastos_pydantic = [GastoCotizacionResponse.model_validate(g) for g in rec["gastos"]]

    return ReconciliationResponse(
        cotizacion_id=rec["cotizacion_id"],
        correlativo=rec["correlativo"],
        cliente_nombre=rec["cliente_nombre"],
        estado=rec["estado"],
        total_cobrado_neto=rec["total_cobrado_neto"],
        costo_produccion_estimado=rec["costo_produccion_estimado"],
        ganancia_estimada=rec["ganancia_estimada"],
        margen_estimado_pct=rec["margen_estimado_pct"],
        costo_produccion_real=rec["costo_produccion_real"],
        gastos_extras_reales=rec["gastos_extras_reales"],
        costo_total_real=rec["costo_total_real"],
        ganancia_real_liquida=rec["ganancia_real_liquida"],
        margen_real_pct=rec["margen_real_pct"],
        variacion_ganancia=rec["variacion_ganancia"],
        es_ahorro=rec["es_ahorro"],
        costo_cad_estimado=rec["costo_cad_estimado"],
        costo_cad_real=rec["costo_cad_real"],
        ganancia_real_con_cad=rec["ganancia_real_con_cad"],
        ganancia_real_sin_cad=rec["ganancia_real_sin_cad"],
        esta_conciliada=rec["esta_conciliada"],
        items=items_pydantic,
        gastos=gastos_pydantic
    )


@expenses_router.put(
    "/{quote_id}/actuals",
    response_model=ReconciliationResponse,
    summary="Registrar consumo real de producción (piezas, horas CAD y embalaje)"
)
def update_quote_actuals(
    quote_id: int,
    payload: CotizacionActualsInput,
    db: Session = Depends(get_db)
) -> ReconciliationResponse:
    """Registra y actualiza las métricas físicas y operacionales efectivamente consumidas."""
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cotización #{quote_id} no encontrada."
        )

    items_actuals = [it.model_dump() for it in payload.items]
    updated_quote = QuoteAnalyticsService.save_actuals(
        db=db,
        quote=quote,
        horas_cad_reales=payload.horas_diseno_cad_reales,
        costo_embalaje_real=payload.costo_envio_embalaje_real_clp,
        items_actuals=items_actuals
    )

    rec = QuoteAnalyticsService.calculate_reconciliation(updated_quote)
    items_pydantic = [ReconciliationItemDetail(**it) for it in rec["items"]]
    gastos_pydantic = [GastoCotizacionResponse.model_validate(g) for g in rec["gastos"]]

    return ReconciliationResponse(
        cotizacion_id=rec["cotizacion_id"],
        correlativo=rec["correlativo"],
        cliente_nombre=rec["cliente_nombre"],
        estado=rec["estado"],
        total_cobrado_neto=rec["total_cobrado_neto"],
        costo_produccion_estimado=rec["costo_produccion_estimado"],
        ganancia_estimada=rec["ganancia_estimada"],
        margen_estimado_pct=rec["margen_estimado_pct"],
        costo_produccion_real=rec["costo_produccion_real"],
        gastos_extras_reales=rec["gastos_extras_reales"],
        costo_total_real=rec["costo_total_real"],
        ganancia_real_liquida=rec["ganancia_real_liquida"],
        margen_real_pct=rec["margen_real_pct"],
        variacion_ganancia=rec["variacion_ganancia"],
        es_ahorro=rec["es_ahorro"],
        costo_cad_estimado=rec["costo_cad_estimado"],
        costo_cad_real=rec["costo_cad_real"],
        ganancia_real_con_cad=rec["ganancia_real_con_cad"],
        ganancia_real_sin_cad=rec["ganancia_real_sin_cad"],
        esta_conciliada=rec["esta_conciliada"],
        items=items_pydantic,
        gastos=gastos_pydantic
    )


@expenses_router.post(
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
    """Registra un nuevo gasto real imputado a una orden."""
    quote = QuoteService.get_by_id(db, quote_id)
    if not quote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cotización #{quote_id} no encontrada."
        )
    try:
        gasto = QuoteAnalyticsService.add_gasto(
            db=db,
            quote=quote,
            categoria=payload.categoria,
            descripcion=payload.descripcion,
            monto=payload.monto,
            fecha=payload.fecha
        )
        return GastoCotizacionResponse.model_validate(gasto)
    except Exception as exc:
        logger.error("Error al registrar gasto: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"No se pudo registrar el gasto: {str(exc)}"
        )


@expenses_router.delete(
    "/{quote_id}/gastos/{gasto_id}",
    summary="Eliminar un gasto real imputado"
)
def delete_quote_expense(
    quote_id: int,
    gasto_id: int,
    db: Session = Depends(get_db)
):
    """Elimina un gasto registrado previamente."""
    deleted = QuoteAnalyticsService.delete_gasto(db, quote_id, gasto_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gasto no encontrado."
        )
    return {"success": True, "message": f"Gasto #{gasto_id} eliminado exitosamente."}
