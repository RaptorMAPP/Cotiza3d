"""
Pestaña 1: Controlador Web para Cotizador Multi-Pieza y recálculo reactivo HTMX.
"""

import json
from typing import Any, Dict, List, Optional, Tuple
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
from backend.routers.web_views.helpers import (
    extract_order_header_from_form,
    parse_items_from_form_data,
    parse_hardware_from_form_data
)

cotizador_router = APIRouter()


def _load_catalog_bundle(db: Session) -> Dict[str, Any]:
    """Carga las tarifas y catálogos operacionales necesarios para el cotizador."""
    return {
        "rates": ParameterService.get_or_create_general_rates(db),
        "materials": ParameterService.list_materials(db, active_only=True),
        "services": ParameterService.list_service_types(db),
        "post_procs": ParameterService.list_post_processes(db),
        "urgencies": ParameterService.list_urgency_options(db),
        "deliveries": ParameterService.list_delivery_methods(db),
    }


def _resolve_default_material(materials: List[Any]) -> str:
    """Determina el material inicial sugerido según el catálogo activo."""
    if len(materials) > 1:
        return materials[1].name
    return materials[0].name if materials else "PLA+"


def _build_default_quote_state(catalogs: Dict[str, Any]) -> Dict[str, Any]:
    """Construye el estado inicial por defecto de cabecera, piezas y metadatos de edición."""
    services = catalogs["services"]
    urgencies = catalogs["urgencies"]
    deliveries = catalogs["deliveries"]
    post_procs = catalogs["post_procs"]
    header = {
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
        "notas": "",
    }
    items = [{
        "nombre_pieza": "Prototipo Impreso en 3D",
        "material": _resolve_default_material(catalogs["materials"]),
        "gramos_por_pieza": 50.0,
        "horas_impresion_por_pieza": 2.5,
        "cantidad": 1,
        "post_proceso": post_procs[0].name if post_procs else "Ninguno",
    }]
    return {
        "header": header,
        "items": items,
        "hardware": [],
        "is_editing": False,
        "editing_id": None,
        "editing_correlative": "",
        "editing_status": "Emitida",
    }


def _serialize_existing_items(existing: Any) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Serializa las piezas e insumos de una cotización existente a diccionarios planos."""
    items = [
        {
            "nombre_pieza": it.nombre_pieza,
            "material": it.material,
            "gramos_por_pieza": it.gramos_por_pieza,
            "horas_impresion_por_pieza": it.horas_impresion_por_pieza,
            "cantidad": it.cantidad,
            "post_proceso": it.post_proceso,
        }
        for it in (existing.items or [])
    ]
    hardware = [
        {
            "nombre_insumo": hw.nombre_insumo,
            "cantidad": hw.cantidad,
            "costo_unitario_clp": hw.costo_unitario_clp,
            "aplicar_margen": hw.aplicar_margen,
        }
        for hw in (existing.hardware_items or [])
    ]
    return items, hardware


def _serialize_existing_header(existing: Any) -> Dict[str, Any]:
    """Serializa la cabecera y modificadores globales de una cotización existente."""
    return {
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
        "notas": existing.notas or "",
    }


def _load_existing_quote_state(
    db: Session,
    edit_id: Optional[int],
    from_id: Optional[int],
    state: Dict[str, Any]
) -> None:
    """Sobrescribe el estado inicial cuando se edita (edit_id) o duplica (from_id) una orden."""
    target_id = edit_id or from_id
    if not target_id:
        return
    existing = QuoteService.get_by_id(db, target_id)
    if not existing:
        return
    if edit_id:
        state.update({
            "is_editing": True,
            "editing_id": existing.id,
            "editing_correlative": existing.correlative,
            "editing_status": existing.estado,
        })
    state["header"].update(_serialize_existing_header(existing))
    items, hardware = _serialize_existing_items(existing)
    if items:
        state["items"] = items
    if hardware:
        state["hardware"] = hardware


def _build_order_calc_from_header(
    header: Dict[str, Any],
    items: List[ItemCalculationInput],
    hardware_items: List[HardwareCalculationInput]
) -> OrderCalculationInput:
    """Construye la entrada de cálculo consolidado a partir del diccionario de cabecera."""
    calc_fields = {k: v for k, v in header.items() if k != "notas"}
    return OrderCalculationInput(**calc_fields, items=items, hardware_items=hardware_items)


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
    Permite crear cotizaciones nuevas, duplicar anteriores (from_id) o editar existentes (edit_id).
    """
    catalogs = _load_catalog_bundle(db)
    state = _build_default_quote_state(catalogs)
    _load_existing_quote_state(db, edit_id, from_id, state)

    calc_input = _build_order_calc_from_header(
        state["header"],
        [ItemCalculationInput(**it) for it in state["items"]],
        [HardwareCalculationInput(**hw) for hw in state["hardware"]]
    )
    breakdown = QuoteService.calculate_from_input(db, calc_input)
    page_title = (
        f"Editar Cotización {state['editing_correlative']} - Cotiza3D"
        if state["is_editing"]
        else "Cotizador Multi-Pieza 3D - Cotiza3D"
    )

    return templates.TemplateResponse(
        request=request,
        name="cotizador.html",
        context={
            "data": state["header"],
            "initial_items": state["items"],
            "initial_items_json": json.dumps(state["items"]),
            "initial_hardware": state["hardware"],
            "initial_hardware_json": json.dumps(state["hardware"]),
            "breakdown": breakdown,
            **catalogs,
            "is_editing": state["is_editing"],
            "editing_id": state["editing_id"],
            "editing_correlative": state["editing_correlative"],
            "editing_status": state["editing_status"],
            "active_tab": "cotizador",
            "page_title": page_title,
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
    header = extract_order_header_from_form(form_dict)
    items = parse_items_from_form_data(form_dict, form)
    hardware_items = parse_hardware_from_form_data(form_dict, form)

    calc_in = _build_order_calc_from_header(header, items, hardware_items)
    breakdown = QuoteService.calculate_from_input(db, calc_in)

    return templates.TemplateResponse(
        request=request,
        name="partials/calculation_summary.html",
        context={"breakdown": breakdown}
    )


def _resolve_edit_quote_id(form_dict: Dict[str, Any]) -> Optional[int]:
    """Obtiene el ID numérico de edición desde el formulario si fue proporcionado."""
    raw_id = form_dict.get("cotizacion_id") or form_dict.get("edit_id")
    if raw_id and str(raw_id).strip().isdigit():
        return int(str(raw_id).strip())
    return None


def _build_quote_create_payload(
    header: Dict[str, Any],
    estado: str,
    items: List[ItemCalculationInput],
    hardware_items: List[HardwareCalculationInput]
) -> CotizacionCreate:
    """Construye el contrato validado de creación/actualización de cotización."""
    return CotizacionCreate(
        cliente_nombre=header["cliente_nombre"],
        cliente_contacto=header["cliente_contacto"] or None,
        cliente_email=header["cliente_email"] or None,
        cliente_ciudad=header["cliente_ciudad"],
        servicio_tipo=header["servicio_tipo"],
        horas_diseno_cad=header["horas_diseno_cad"],
        urgencia=header["urgencia"],
        metodo_entrega=header["metodo_entrega"],
        ajuste_manual=header["ajuste_manual"],
        aplica_iva=header["aplica_iva"],
        estado=estado,
        notas=header["notas"] or None,
        items=[CotizacionItemCreate(**it.model_dump()) for it in items],
        hardware_items=[CotizacionHardwareCreate(**hw.model_dump()) for hw in hardware_items]
    )


@cotizador_router.post("/cotizaciones/guardar")
async def save_quote_form(
    request: Request,
    db: Session = Depends(get_db)
):
    """Procesa el formulario multi-pieza, asigna correlativo consecutivo y redirige a la Pestaña Cotización."""
    form = await request.form()
    form_dict = dict(form)
    header = extract_order_header_from_form(form_dict)
    if not header["cliente_nombre"]:
        raise HTTPException(status_code=400, detail="El nombre del cliente es obligatorio.")

    items = parse_items_from_form_data(form_dict, form)
    if not items:
        raise HTTPException(status_code=400, detail="Debe cotizar al menos una pieza en la orden.")
    hardware_items = parse_hardware_from_form_data(form_dict, form)

    action = str(form_dict.get("action") or "emitir")
    estado = "Borrador" if action in ("borrador", "previsualizar") else "Emitida"
    quote_in = _build_quote_create_payload(header, estado, items, hardware_items)
    preview_param = "&preview=1" if action == "previsualizar" else ""

    cotizacion_id = _resolve_edit_quote_id(form_dict)
    if cotizacion_id:
        updated = QuoteService.update_quote(db, cotizacion_id, quote_in)
        return RedirectResponse(
            url=f"/cotizacion/{updated.id}?success=1&updated=1{preview_param}",
            status_code=status.HTTP_303_SEE_OTHER
        )

    created = QuoteService.create_quote(db, quote_in)
    return RedirectResponse(
        url=f"/cotizacion/{created.id}?success=1{preview_param}",
        status_code=status.HTTP_303_SEE_OTHER
    )
