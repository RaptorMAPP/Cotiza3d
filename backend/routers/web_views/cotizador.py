"""
Pestaña 1: Controlador Web para Cotizador Multi-Pieza y recálculo reactivo HTMX.
"""

import json
from typing import Optional
from fastapi import APIRouter, Request, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.services.parameter_service import ParameterService
from backend.services.quote_service import QuoteService
from backend.schemas.quote import (
    OrderCalculationInput,
    ItemCalculationInput,
    HardwareCalculationInput,
    CotizacionCreate,
    CotizacionItemCreate,
    CotizacionHardwareCreate
)
from backend.routers.web_views.templates import templates
from backend.routers.web_views.helpers import parse_items_from_form_data, parse_hardware_from_form_data

cotizador_router = APIRouter()


@cotizador_router.get("/", response_class=HTMLResponse)
@cotizador_router.get("/cotizador", response_class=HTMLResponse)
def cotizador_view(
    request: Request,
    from_id: Optional[int] = None,
    edit_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """
    Pestaña 1: Hoja de cálculo técnico multi-pieza y motor de cotización en tiempo real.
    Permite crear cotizaciones nuevas, duplicar anteriores (from_id) o editar/actualizar
    cotizaciones existentes en borrador o emitidas (edit_id).
    """
    rates = ParameterService.get_or_create_general_rates(db)
    materials = ParameterService.list_materials(db, active_only=True)
    services = ParameterService.list_service_types(db)
    post_procs = ParameterService.list_post_processes(db)
    urgencies = ParameterService.list_urgency_options(db)
    deliveries = ParameterService.list_delivery_methods(db)

    # Valores iniciales por defecto de la orden
    initial_header = {
        "cliente_nombre": "",
        "cliente_contacto": "",
        "cliente_email": "",
        "cliente_ciudad": "Buin",
        "servicio_tipo": services[0].name if services else "Solo impresión 3D",
        "horas_diseno_cad": 0.0,
        "urgencia": urgencies[0].name if urgencies else "Normal",
        "metodo_entrega": deliveries[0].name if deliveries else "Retiro en taller (Buin)",
        "ajuste_manual": 0.0,
        "aplica_iva": "Sin IVA",
        "notas": ""
    }

    initial_items = [
        {
            "nombre_pieza": "Prototipo Impreso en 3D",
            "material": materials[1].name if len(materials) > 1 else (materials[0].name if materials else "PLA+"),
            "gramos_por_pieza": 50.0,
            "horas_impresion_por_pieza": 2.5,
            "cantidad": 1,
            "post_proceso": post_procs[0].name if post_procs else "Ninguno"
        }
    ]

    initial_hardware = []

    is_editing = False
    editing_id = None
    editing_correlative = ""
    editing_status = "Emitida"

    # Si se solicitó editar o duplicar una cotización existente
    target_id = edit_id or from_id
    if target_id:
        existing = QuoteService.get_by_id(db, target_id)
        if existing:
            if edit_id:
                is_editing = True
                editing_id = existing.id
                editing_correlative = existing.correlative
                editing_status = existing.estado

            initial_header.update({
                "cliente_nombre": existing.cliente_nombre,
                "cliente_contacto": existing.cliente_contacto or "",
                "cliente_email": existing.cliente_email or "",
                "cliente_ciudad": existing.cliente_ciudad or "",
                "servicio_tipo": existing.servicio_tipo,
                "horas_diseno_cad": existing.horas_diseno_cad,
                "urgencia": existing.urgencia,
                "metodo_entrega": existing.metodo_entrega,
                "ajuste_manual": existing.ajuste_manual,
                "aplica_iva": existing.aplica_iva,
                "notas": existing.notas or ""
            })
            if existing.items:
                initial_items = [
                    {
                        "nombre_pieza": it.nombre_pieza,
                        "material": it.material,
                        "gramos_por_pieza": it.gramos_por_pieza,
                        "horas_impresion_por_pieza": it.horas_impresion_por_pieza,
                        "cantidad": it.cantidad,
                        "post_proceso": it.post_proceso
                    }
                    for it in existing.items
                ]
            if existing.hardware_items:
                initial_hardware = [
                    {
                        "nombre_insumo": hw.nombre_insumo,
                        "cantidad": hw.cantidad,
                        "costo_unitario_clp": hw.costo_unitario_clp,
                        "aplicar_margen": hw.aplicar_margen
                    }
                    for hw in existing.hardware_items
                ]

    # Ejecutar cálculo consolidado inicial
    calc_input = OrderCalculationInput(
        cliente_nombre=initial_header["cliente_nombre"],
        cliente_contacto=initial_header["cliente_contacto"],
        cliente_email=initial_header["cliente_email"],
        cliente_ciudad=initial_header["cliente_ciudad"],
        servicio_tipo=initial_header["servicio_tipo"],
        horas_diseno_cad=initial_header["horas_diseno_cad"],
        urgencia=initial_header["urgencia"],
        metodo_entrega=initial_header["metodo_entrega"],
        ajuste_manual=initial_header["ajuste_manual"],
        aplica_iva=initial_header["aplica_iva"],
        items=[ItemCalculationInput(**it) for it in initial_items],
        hardware_items=[HardwareCalculationInput(**hw) for hw in initial_hardware]
    )
    breakdown = QuoteService.calculate_from_input(db, calc_input)

    page_title = (
        f"Editar Cotización {editing_correlative} - matriz3dlab"
        if is_editing
        else "Cotizador Multi-Pieza 3D - matriz3dlab"
    )

    return templates.TemplateResponse(
        request=request,
        name="cotizador.html",
        context={
            "data": initial_header,
            "initial_items": initial_items,
            "initial_items_json": json.dumps(initial_items),
            "initial_hardware": initial_hardware,
            "initial_hardware_json": json.dumps(initial_hardware),
            "breakdown": breakdown,
            "rates": rates,
            "materials": materials,
            "services": services,
            "post_procs": post_procs,
            "urgencies": urgencies,
            "deliveries": deliveries,
            "is_editing": is_editing,
            "editing_id": editing_id,
            "editing_correlative": editing_correlative,
            "editing_status": editing_status,
            "active_tab": "cotizador",
            "page_title": page_title
        }
    )


@cotizador_router.post("/partials/calculate", response_class=HTMLResponse)
async def partial_calculate(
    request: Request,
    db: Session = Depends(get_db)
):
    """Endpoint reactivo HTMX para recálculo dinámico en tiempo real de órdenes multi-pieza."""
    form = await request.form()
    form_dict = dict(form)

    servicio_tipo = str(form_dict.get("servicio_tipo") or form_dict.get("service_type_name") or "Solo impresión 3D")
    try:
        horas_cad = float(str(form_dict.get("horas_diseno_cad") or form_dict.get("cad_design_hours") or "0").replace(",", "."))
    except (ValueError, TypeError):
        horas_cad = 0.0

    urgencia = str(form_dict.get("urgencia") or form_dict.get("urgency_name") or "Normal")
    metodo_entrega = str(form_dict.get("metodo_entrega") or form_dict.get("delivery_method_name") or "Retiro en taller (Buin)")

    try:
        ajuste_manual = float(str(form_dict.get("ajuste_manual") or form_dict.get("manual_adjustment") or "0").replace(",", "."))
    except (ValueError, TypeError):
        ajuste_manual = 0.0

    aplica_iva = str(form_dict.get("aplica_iva") or form_dict.get("iva_option") or "Sin IVA")

    items = parse_items_from_form_data(form_dict, form)
    hardware_items = parse_hardware_from_form_data(form_dict, form)

    calc_in = OrderCalculationInput(
        cliente_nombre=str(form_dict.get("cliente_nombre") or form_dict.get("client_name") or ""),
        cliente_contacto=str(form_dict.get("cliente_contacto") or form_dict.get("instagram_whatsapp") or ""),
        cliente_email=str(form_dict.get("cliente_email") or form_dict.get("client_email") or ""),
        cliente_ciudad=str(form_dict.get("cliente_ciudad") or form_dict.get("client_city") or "Buin"),
        servicio_tipo=servicio_tipo,
        horas_diseno_cad=horas_cad,
        urgencia=urgencia,
        metodo_entrega=metodo_entrega,
        ajuste_manual=ajuste_manual,
        aplica_iva=aplica_iva,
        items=items,
        hardware_items=hardware_items
    )

    breakdown = QuoteService.calculate_from_input(db, calc_in)

    return templates.TemplateResponse(
        request=request,
        name="partials/calculation_summary.html",
        context={
            "breakdown": breakdown
        }
    )


@cotizador_router.post("/cotizaciones/guardar")
async def save_quote_form(
    request: Request,
    db: Session = Depends(get_db)
):
    """Procesa el formulario multi-pieza, asigna correlativo consecutivo y redirige a la Pestaña Cotización."""
    form = await request.form()
    form_dict = dict(form)

    cliente_nombre = str(form_dict.get("cliente_nombre") or form_dict.get("client_name") or "").strip()
    if not cliente_nombre:
        raise HTTPException(status_code=400, detail="El nombre del cliente es obligatorio.")

    cliente_contacto = str(form_dict.get("cliente_contacto") or form_dict.get("instagram_whatsapp") or "").strip() or None
    cliente_email = str(form_dict.get("cliente_email") or form_dict.get("client_email") or "").strip() or None
    cliente_ciudad = str(form_dict.get("cliente_ciudad") or form_dict.get("client_city") or "Buin").strip() or "Buin"

    servicio_tipo = str(form_dict.get("servicio_tipo") or form_dict.get("service_type_name") or "Solo impresión 3D")
    try:
        horas_cad = float(str(form_dict.get("horas_diseno_cad") or form_dict.get("cad_design_hours") or "0").replace(",", "."))
    except (ValueError, TypeError):
        horas_cad = 0.0

    urgencia = str(form_dict.get("urgencia") or form_dict.get("urgency_name") or "Normal")
    metodo_entrega = str(form_dict.get("metodo_entrega") or form_dict.get("delivery_method_name") or "Retiro en taller (Buin)")

    try:
        ajuste_manual = float(str(form_dict.get("ajuste_manual") or form_dict.get("manual_adjustment") or "0").replace(",", "."))
    except (ValueError, TypeError):
        ajuste_manual = 0.0

    aplica_iva = str(form_dict.get("aplica_iva") or form_dict.get("iva_option") or "Sin IVA")
    action = str(form_dict.get("action") or "emitir")
    estado = "Borrador" if action in ("borrador", "previsualizar") else "Emitida"
    notas = str(form_dict.get("notas") or "").strip() or None

    items = parse_items_from_form_data(form_dict, form)
    hardware_items = parse_hardware_from_form_data(form_dict, form)
    if not items:
        raise HTTPException(status_code=400, detail="Debe cotizar al menos una pieza en la orden.")

    quote_in = CotizacionCreate(
        cliente_nombre=cliente_nombre,
        cliente_contacto=cliente_contacto,
        cliente_email=cliente_email,
        cliente_ciudad=cliente_ciudad,
        servicio_tipo=servicio_tipo,
        horas_diseno_cad=horas_cad,
        urgencia=urgencia,
        metodo_entrega=metodo_entrega,
        ajuste_manual=ajuste_manual,
        aplica_iva=aplica_iva,
        estado=estado,
        notas=notas,
        items=[CotizacionItemCreate(**it.model_dump()) for it in items],
        hardware_items=[CotizacionHardwareCreate(**hw.model_dump()) for hw in hardware_items]
    )

    cotizacion_id_str = form_dict.get("cotizacion_id") or form_dict.get("edit_id")
    cotizacion_id = int(cotizacion_id_str) if (cotizacion_id_str and str(cotizacion_id_str).strip().isdigit()) else None

    if cotizacion_id:
        updated = QuoteService.update_quote(db, cotizacion_id, quote_in)
        preview_param = "&preview=1" if action == "previsualizar" else ""
        return RedirectResponse(
            url=f"/cotizacion/{updated.id}?success=1&updated=1{preview_param}",
            status_code=status.HTTP_303_SEE_OTHER
        )

    created = QuoteService.create_quote(db, quote_in)
    preview_param = "&preview=1" if action == "previsualizar" else ""
    return RedirectResponse(
        url=f"/cotizacion/{created.id}?success=1{preview_param}",
        status_code=status.HTTP_303_SEE_OTHER
    )
