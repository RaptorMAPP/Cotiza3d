"""
Enrutador de Vistas Web (Frontend SSR con Jinja2 y componentes reactivos HTMX) para matriz3dlab.
Implementa el flujo de trabajo de 4 pestañas idéntico al libro Excel de taller:
1. Cotizador (Cálculo multi-pieza técnico y desglose en tiempo real)
2. Cotización (Presentación formal para el cliente final con desglose multi-línea)
3. Historial / Registro (Base de datos de cotizaciones, detalle expandible y exportación CSV)
4. Parámetros (Gestión de tarifas, materiales, servicios y descuentos)
"""

import json
from typing import Optional, List, Dict, Any
from pathlib import Path
from datetime import timedelta
from fastapi import APIRouter, Request, Depends, Form, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.models.quote import Cotizacion
from backend.services.parameter_service import ParameterService
from backend.services.quote_service import QuoteService
from backend.services.calculator import QuotingEngine
from backend.services.pdf_generator import format_clp
from backend.schemas.quote import (
    OrderCalculationInput,
    ItemCalculationInput,
    HardwareCalculationInput,
    CotizacionCreate,
    CotizacionItemCreate,
    CotizacionHardwareCreate
)
from backend.schemas.parameters import GeneralRatesUpdate, MaterialCreate
from backend.logger import logger

web_router = APIRouter(include_in_schema=False)

templates_path = Path(__file__).resolve().parent.parent.parent / "templates"
templates = Jinja2Templates(directory=str(templates_path))

# Registrar filtro personalizado de formateo de moneda CLP y utilidades en Jinja2
templates.env.filters["format_clp"] = format_clp
templates.env.globals["timedelta"] = timedelta


def parse_hardware_from_form_data(form_dict: Dict[str, Any], form_multi: Any) -> List[HardwareCalculationInput]:
    """
    Parsea la lista de componentes de hardware / insumos desde los datos enviados por el navegador.
    Soporta JSON serializado (`hardware_json`) o arreglos de inputs paralelos.
    """
    hw_list: List[HardwareCalculationInput] = []

    raw_json = form_dict.get("hardware_json")
    if raw_json and isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, list):
                for h in parsed:
                    desc = str(h.get("nombre_insumo") or "").strip()
                    if desc:
                        hw_list.append(HardwareCalculationInput(
                            nombre_insumo=desc,
                            cantidad=max(1, int(h.get("cantidad") or 1)),
                            costo_unitario_clp=max(0, int(round(float(h.get("costo_unitario_clp") or 0)))),
                            aplicar_margen=bool(h.get("aplicar_margen", True))
                        ))
        except Exception as exc:
            logger.warning("Error al deserializar hardware_json: %s", exc)

    if not hw_list and hasattr(form_multi, "getlist"):
        nombres = form_multi.getlist("hw_nombre")
        cantidades = form_multi.getlist("hw_cantidad")
        costos = form_multi.getlist("hw_costo")
        margenes = form_multi.getlist("hw_margen")

        if nombres:
            for i in range(len(nombres)):
                desc = nombres[i].strip() if i < len(nombres) else ""
                if desc:
                    cant = int(cantidades[i]) if i < len(cantidades) and cantidades[i] else 1
                    cost = int(float(costos[i])) if i < len(costos) and costos[i] else 0
                    mrg = (margenes[i].lower() in ("true", "1", "on", "yes")) if i < len(margenes) else True
                    hw_list.append(HardwareCalculationInput(
                        nombre_insumo=desc,
                        cantidad=max(1, cant),
                        costo_unitario_clp=max(0, cost),
                        aplicar_margen=mrg
                    ))

    return hw_list


def parse_items_from_form_data(form_dict: Dict[str, Any], form_multi: Any) -> List[ItemCalculationInput]:
    """
    Parsea la lista de piezas técnicas desde los datos enviados por el navegador.
    Soporta JSON serializado (`items_json`), arreglos de inputs paralelos (`item_nombre`, etc.)
    y campos individuales heredados.
    """
    items_list: List[ItemCalculationInput] = []

    # 1. Intentar leer desde items_json
    raw_json = form_dict.get("items_json")
    if raw_json and isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, list):
                for p in parsed:
                    items_list.append(ItemCalculationInput(
                        nombre_pieza=str(p.get("nombre_pieza") or "Pieza"),
                        material=str(p.get("material") or "PLA+"),
                        gramos_por_pieza=float(p.get("gramos_por_pieza") or 0.0),
                        horas_impresion_por_pieza=float(p.get("horas_impresion_por_pieza") or 0.0),
                        cantidad=int(p.get("cantidad") or 1),
                        post_proceso=str(p.get("post_proceso") or "Ninguno")
                    ))
        except Exception as exc:
            logger.warning("Error al deserializar items_json: %s", exc)

    # 2. Si no se obtuvo de items_json, intentar leer arreglos paralelos
    if not items_list and hasattr(form_multi, "getlist"):
        nombres = form_multi.getlist("item_nombre")
        materiales = form_multi.getlist("item_material")
        gramos = form_multi.getlist("item_gramos")
        horas = form_multi.getlist("item_horas")
        cantidades = form_multi.getlist("item_cantidad")
        posts = form_multi.getlist("item_post_proceso")

        if nombres:
            length = len(nombres)
            for i in range(length):
                items_list.append(ItemCalculationInput(
                    nombre_pieza=nombres[i] if i < len(nombres) and nombres[i] else f"Pieza {i+1}",
                    material=materiales[i] if i < len(materiales) else "PLA+",
                    gramos_por_pieza=float(gramos[i]) if i < len(gramos) and gramos[i] else 0.0,
                    horas_impresion_por_pieza=float(horas[i]) if i < len(horas) and horas[i] else 0.0,
                    cantidad=int(cantidades[i]) if i < len(cantidades) and cantidades[i] else 1,
                    post_proceso=posts[i] if i < len(posts) else "Ninguno"
                ))

    # 3. Fallback: Campos individuales
    if not items_list:
        nombre = form_dict.get("part_description") or form_dict.get("nombre_pieza") or "Prototipo 3D"
        material = form_dict.get("material_name") or form_dict.get("material") or "PLA+"
        try:
            gramos = float(form_dict.get("grams_per_piece") or form_dict.get("gramos_por_pieza") or 50.0)
        except ValueError:
            gramos = 50.0
        try:
            horas = float(form_dict.get("print_hours_per_piece") or form_dict.get("horas_impresion_por_pieza") or 2.5)
        except ValueError:
            horas = 2.5
        try:
            cantidad = int(form_dict.get("quantity") or form_dict.get("cantidad") or 1)
        except ValueError:
            cantidad = 1
        post = form_dict.get("post_process_name") or form_dict.get("post_proceso") or "Ninguno"

        items_list.append(ItemCalculationInput(
            nombre_pieza=nombre,
            material=material,
            gramos_por_pieza=gramos,
            horas_impresion_por_pieza=horas,
            cantidad=cantidad,
            post_proceso=post
        ))

    return items_list


# ==================== PESTAÑA 1: COTIZADOR ====================

@web_router.get("/", response_class=HTMLResponse)
@web_router.get("/cotizador", response_class=HTMLResponse)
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


@web_router.post("/partials/calculate", response_class=HTMLResponse)
async def partial_calculate(
    request: Request,
    db: Session = Depends(get_db)
):
    """Endpoint reactivo HTMX para recálculo dinámico en tiempo real de órdenes multi-pieza."""
    form = await request.form()
    form_dict = dict(form)

    servicio_tipo = str(form_dict.get("servicio_tipo") or form_dict.get("service_type_name") or "Solo impresión 3D")
    horas_cad = float(form_dict.get("horas_diseno_cad") or form_dict.get("cad_design_hours") or 0.0)
    urgencia = str(form_dict.get("urgencia") or form_dict.get("urgency_name") or "Normal")
    metodo_entrega = str(form_dict.get("metodo_entrega") or form_dict.get("delivery_method_name") or "Retiro en taller (Buin)")
    ajuste_manual = float(form_dict.get("ajuste_manual") or form_dict.get("manual_adjustment") or 0.0)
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


@web_router.post("/cotizaciones/guardar")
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
        horas_cad = float(form_dict.get("horas_diseno_cad") or form_dict.get("cad_design_hours") or 0.0)
    except ValueError:
        horas_cad = 0.0

    urgencia = str(form_dict.get("urgencia") or form_dict.get("urgency_name") or "Normal")
    metodo_entrega = str(form_dict.get("metodo_entrega") or form_dict.get("delivery_method_name") or "Retiro en taller (Buin)")

    try:
        ajuste_manual = float(form_dict.get("ajuste_manual") or form_dict.get("manual_adjustment") or 0.0)
    except ValueError:
        ajuste_manual = 0.0

    aplica_iva = str(form_dict.get("aplica_iva") or form_dict.get("iva_option") or "Sin IVA")
    action = str(form_dict.get("action") or "emitir")
    estado = "Borrador" if action == "borrador" else "Emitida"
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
        return RedirectResponse(
            url=f"/cotizacion/{updated.id}?success=1&updated=1",
            status_code=status.HTTP_303_SEE_OTHER
        )

    created = QuoteService.create_quote(db, quote_in)

    return RedirectResponse(
        url=f"/cotizacion/{created.id}?success=1",
        status_code=status.HTTP_303_SEE_OTHER
    )


# ==================== PESTAÑA 2: COTIZACIÓN (VISTA CLIENTE) ====================

@web_router.get("/cotizacion", response_class=HTMLResponse)
def cotizacion_latest(db: Session = Depends(get_db)):
    """Si no se especifica ID, muestra la cotización más reciente o redirige al Cotizador."""
    latest = db.query(Cotizacion).order_by(Cotizacion.id.desc()).first()
    if latest:
        return RedirectResponse(url=f"/cotizacion/{latest.id}", status_code=status.HTTP_303_SEE_OTHER)
    return RedirectResponse(url="/cotizador", status_code=status.HTTP_303_SEE_OTHER)


@web_router.get("/cotizacion/{quote_id}", response_class=HTMLResponse)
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


# ==================== PESTAÑA 3: HISTORIAL / REGISTRO ====================

@web_router.get("/historial", response_class=HTMLResponse)
def historial_view(
    request: Request,
    search: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Pestaña 3: Registro y base de datos con filtros combinados, métricas de embudo y gastos."""
    quotes = QuoteService.list_quotes(
        db,
        search=search,
        status=status,
        date_from=date_from,
        date_to=date_to,
        limit=200
    )

    metrics = QuoteService.get_pipeline_metrics(db)
    statuses = ["Borrador", "Emitida", "Aprobada", "Rechazada", "Entregada"]

    return templates.TemplateResponse(
        request=request,
        name="historial.html",
        context={
            "quotes": quotes,
            "metrics": metrics,
            "search": search or "",
            "status_filter": status or "",
            "date_from": date_from or "",
            "date_to": date_to or "",
            "statuses": statuses,
            "active_tab": "historial",
            "page_title": "Historial y Registro - matriz3dlab"
        }
    )


@web_router.post("/historial/{quote_id}/estado")
@web_router.post("/cotizaciones/{quote_id}/estado")
@web_router.patch("/cotizaciones/{quote_id}/estado")
async def update_quote_status_web(
    request: Request,
    quote_id: int,
    db: Session = Depends(get_db)
):
    """Actualiza el estado de una cotización desde la interfaz web con manejo robusto de excepciones y soporte dual Form/JSON."""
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


@web_router.post("/historial/{quote_id}/eliminar")
def delete_quote_web(
    quote_id: int,
    db: Session = Depends(get_db)
):
    """Elimina una cotización y sus piezas asociadas."""
    QuoteService.delete_quote(db, quote_id)
    return RedirectResponse(url="/historial", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/historial/{quote_id}/gastos")
def add_quote_expense_web(
    quote_id: int,
    categoria: str = Form("Otros"),
    descripcion: str = Form(...),
    monto: int = Form(...),
    db: Session = Depends(get_db)
):
    """Registra un gasto real post-entrega imputado a una cotización."""
    try:
        QuoteService.add_gasto(db, quote_id, categoria, descripcion, monto)
        return RedirectResponse(url=f"/historial?gasto_guardado=1#quote-{quote_id}", status_code=status.HTTP_303_SEE_OTHER)
    except Exception as exc:
        logger.error("Error al registrar gasto en cotización #%d: %s", quote_id, exc, exc_info=True)
        return RedirectResponse(url="/historial?error=gasto_fallido", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/historial/{quote_id}/gastos/{gasto_id}/eliminar")
def delete_quote_expense_web(
    quote_id: int,
    gasto_id: int,
    db: Session = Depends(get_db)
):
    """Elimina un gasto imputado a una cotización."""
    QuoteService.delete_gasto(db, quote_id, gasto_id)
    return RedirectResponse(url=f"/historial?gasto_eliminado=1#quote-{quote_id}", status_code=status.HTTP_303_SEE_OTHER)


# ==================== PESTAÑA 4: PARÁMETROS ====================

@web_router.get("/parametros", response_class=HTMLResponse)
def parametros_view(
    request: Request,
    saved: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Pestaña 4: Configuración de variables del taller y catálogos."""
    rates = ParameterService.get_or_create_general_rates(db)
    materials = ParameterService.list_materials(db, active_only=False)
    services = ParameterService.list_service_types(db)
    post_procs = ParameterService.list_post_processes(db)
    urgencies = ParameterService.list_urgency_options(db)
    deliveries = ParameterService.list_delivery_methods(db)
    discounts = ParameterService.list_quantity_discounts(db)

    return templates.TemplateResponse(
        request=request,
        name="parametros.html",
        context={
            "rates": rates,
            "materials": materials,
            "services": services,
            "post_procs": post_procs,
            "urgencies": urgencies,
            "deliveries": deliveries,
            "discounts": discounts,
            "saved": saved == "1",
            "active_tab": "parametros",
            "page_title": "Parámetros del Sistema - matriz3dlab"
        }
    )


@web_router.post("/parametros/guardar")
def save_parameters_form(
    tarifa_hora_maquina: float = Form(...),
    tarifa_hora_cad: float = Form(...),
    margen_produccion: float = Form(...),
    merma_material: float = Form(...),
    costo_fijo_pedido: float = Form(0.0),
    margen_minimo_aceptable: float = Form(15.0),
    tasa_iva: float = Form(19.0),
    dias_validez_cotizacion: int = Form(7),
    nombre_taller: Optional[str] = Form(None),
    ubicacion_taller: Optional[str] = Form(None),
    rut_empresa: Optional[str] = Form(None),
    correo_contacto: Optional[str] = Form(None),
    telefono_whatsapp: Optional[str] = Form(None),
    banco: Optional[str] = Form("Banco de Chile"),
    tipo_cuenta: Optional[str] = Form("Cuenta Corriente"),
    numero_cuenta: Optional[str] = Form("123-45678-00"),
    titular_cuenta: Optional[str] = Form("matriz3dlab SpA"),
    rut_titular: Optional[str] = Form("76.987.654-3"),
    correo_pagos: Optional[str] = Form("pagos@matriz3dlab.cl"),
    datos_transferencia: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """Persiste cambios en las constantes operacionales y datos bancarios del taller."""
    rates_update = GeneralRatesUpdate(
        tarifa_hora_maquina=tarifa_hora_maquina,
        tarifa_hora_cad=tarifa_hora_cad,
        margen_produccion=margen_produccion,
        merma_material=merma_material,
        costo_fijo_pedido=costo_fijo_pedido,
        margen_minimo_aceptable=margen_minimo_aceptable,
        tasa_iva=tasa_iva,
        dias_validez_cotizacion=dias_validez_cotizacion,
        nombre_taller=nombre_taller or "matriz3dlab",
        ubicacion_taller=ubicacion_taller or "Buin, Región Metropolitana, Chile",
        rut_empresa=rut_empresa or "76.987.654-3",
        correo_contacto=correo_contacto or "contacto@matriz3dlab.cl",
        telefono_whatsapp=telefono_whatsapp or "+56 9 9876 5432",
        banco=banco or "Banco de Chile",
        tipo_cuenta=tipo_cuenta or "Cuenta Corriente",
        numero_cuenta=numero_cuenta or "123-45678-00",
        titular_cuenta=titular_cuenta or "matriz3dlab SpA",
        rut_titular=rut_titular or "76.987.654-3",
        correo_pagos=correo_pagos or "pagos@matriz3dlab.cl",
        datos_transferencia=datos_transferencia
    )
    ParameterService.update_general_rates(db, rates_update)
    return RedirectResponse(url="/parametros?saved=1", status_code=status.HTTP_303_SEE_OTHER)


# ==================== CRUD WEB DE CATÁLOGOS ====================

@web_router.post("/parametros/materiales/guardar")
def save_material_web(
    material_id: Optional[int] = Form(None),
    name: str = Form(...),
    cost_per_kg: float = Form(...),
    difficulty_factor: float = Form(1.0),
    is_active: bool = Form(True),
    db: Session = Depends(get_db)
):
    ParameterService.save_material(db, material_id, name, cost_per_kg, difficulty_factor, is_active)
    return RedirectResponse(url="/parametros?saved=1#materiales", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/materiales/{material_id}/eliminar")
def delete_material_web(material_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_material(db, material_id)
    return RedirectResponse(url="/parametros?saved=1#materiales", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/servicios/guardar")
def save_service_web(
    service_id: Optional[int] = Form(None),
    name: str = Form(...),
    includes_printing: bool = Form(False),
    includes_design: bool = Form(False),
    is_active: bool = Form(True),
    db: Session = Depends(get_db)
):
    ParameterService.save_service_type(db, service_id, name, includes_printing, includes_design, is_active)
    return RedirectResponse(url="/parametros?saved=1#servicios", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/servicios/{service_id}/eliminar")
def delete_service_web(service_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_service_type(db, service_id)
    return RedirectResponse(url="/parametros?saved=1#servicios", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/post-procesos/guardar")
def save_post_process_web(
    post_id: Optional[int] = Form(None),
    name: str = Form(...),
    cost_per_piece: float = Form(...),
    is_active: bool = Form(True),
    db: Session = Depends(get_db)
):
    ParameterService.save_post_process(db, post_id, name, cost_per_piece, is_active)
    return RedirectResponse(url="/parametros?saved=1#post-procesos", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/post-procesos/{post_id}/eliminar")
def delete_post_process_web(post_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_post_process(db, post_id)
    return RedirectResponse(url="/parametros?saved=1#post-procesos", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/urgencias/guardar")
def save_urgency_web(
    urgency_id: Optional[int] = Form(None),
    name: str = Form(...),
    surcharge_percent: float = Form(...),
    estimated_turnaround: str = Form(...),
    is_active: bool = Form(True),
    db: Session = Depends(get_db)
):
    ParameterService.save_urgency_option(db, urgency_id, name, surcharge_percent, estimated_turnaround, is_active)
    return RedirectResponse(url="/parametros?saved=1#urgencias", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/urgencias/{urgency_id}/eliminar")
def delete_urgency_web(urgency_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_urgency_option(db, urgency_id)
    return RedirectResponse(url="/parametros?saved=1#urgencias", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/entregas/guardar")
def save_delivery_web(
    delivery_id: Optional[int] = Form(None),
    name: str = Form(...),
    packaging_cost: float = Form(...),
    is_active: bool = Form(True),
    db: Session = Depends(get_db)
):
    ParameterService.save_delivery_method(db, delivery_id, name, packaging_cost, is_active)
    return RedirectResponse(url="/parametros?saved=1#entregas", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/entregas/{delivery_id}/eliminar")
def delete_delivery_web(delivery_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_delivery_method(db, delivery_id)
    return RedirectResponse(url="/parametros?saved=1#entregas", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/descuentos/guardar")
def save_discount_web(
    discount_id: Optional[int] = Form(None),
    min_units: int = Form(...),
    max_units: Optional[int] = Form(None),
    discount_percent: float = Form(...),
    is_active: bool = Form(True),
    db: Session = Depends(get_db)
):
    ParameterService.save_quantity_discount(db, discount_id, min_units, max_units, discount_percent, is_active)
    return RedirectResponse(url="/parametros?saved=1#descuentos", status_code=status.HTTP_303_SEE_OTHER)


@web_router.post("/parametros/descuentos/{discount_id}/eliminar")
def delete_discount_web(discount_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_quantity_discount(db, discount_id)
    return RedirectResponse(url="/parametros?saved=1#descuentos", status_code=status.HTTP_303_SEE_OTHER)
