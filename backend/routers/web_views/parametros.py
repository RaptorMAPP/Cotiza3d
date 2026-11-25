"""
Pestaña 4: Controlador Web para la Gestión de Parámetros, Tarifas y Catálogos de Taller.
"""

from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.services.parameter_service import ParameterService
from backend.schemas.parameters import GeneralRatesUpdate
from backend.routers.web_views.templates import templates

parametros_router = APIRouter()


@parametros_router.get("/parametros", response_class=HTMLResponse)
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


@parametros_router.post("/parametros/guardar")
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


@parametros_router.post("/parametros/materiales/guardar")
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


@parametros_router.post("/parametros/materiales/{material_id}/eliminar")
def delete_material_web(material_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_material(db, material_id)
    return RedirectResponse(url="/parametros?saved=1#materiales", status_code=status.HTTP_303_SEE_OTHER)


@parametros_router.post("/parametros/servicios/guardar")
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


@parametros_router.post("/parametros/servicios/{service_id}/eliminar")
def delete_service_web(service_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_service_type(db, service_id)
    return RedirectResponse(url="/parametros?saved=1#servicios", status_code=status.HTTP_303_SEE_OTHER)


@parametros_router.post("/parametros/post-procesos/guardar")
def save_post_process_web(
    post_id: Optional[int] = Form(None),
    name: str = Form(...),
    cost_per_piece: float = Form(...),
    is_active: bool = Form(True),
    db: Session = Depends(get_db)
):
    ParameterService.save_post_process(db, post_id, name, cost_per_piece, is_active)
    return RedirectResponse(url="/parametros?saved=1#post-procesos", status_code=status.HTTP_303_SEE_OTHER)


@parametros_router.post("/parametros/post-procesos/{post_id}/eliminar")
def delete_post_process_web(post_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_post_process(db, post_id)
    return RedirectResponse(url="/parametros?saved=1#post-procesos", status_code=status.HTTP_303_SEE_OTHER)


@parametros_router.post("/parametros/urgencias/guardar")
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


@parametros_router.post("/parametros/urgencias/{urgency_id}/eliminar")
def delete_urgency_web(urgency_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_urgency_option(db, urgency_id)
    return RedirectResponse(url="/parametros?saved=1#urgencias", status_code=status.HTTP_303_SEE_OTHER)


@parametros_router.post("/parametros/entregas/guardar")
def save_delivery_web(
    delivery_id: Optional[int] = Form(None),
    name: str = Form(...),
    packaging_cost: float = Form(...),
    is_active: bool = Form(True),
    db: Session = Depends(get_db)
):
    ParameterService.save_delivery_method(db, delivery_id, name, packaging_cost, is_active)
    return RedirectResponse(url="/parametros?saved=1#entregas", status_code=status.HTTP_303_SEE_OTHER)


@parametros_router.post("/parametros/entregas/{delivery_id}/eliminar")
def delete_delivery_web(delivery_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_delivery_method(db, delivery_id)
    return RedirectResponse(url="/parametros?saved=1#entregas", status_code=status.HTTP_303_SEE_OTHER)


@parametros_router.post("/parametros/descuentos/guardar")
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


@parametros_router.post("/parametros/descuentos/{discount_id}/eliminar")
def delete_discount_web(discount_id: int, db: Session = Depends(get_db)):
    ParameterService.delete_quantity_discount(db, discount_id)
    return RedirectResponse(url="/parametros?saved=1#descuentos", status_code=status.HTTP_303_SEE_OTHER)
