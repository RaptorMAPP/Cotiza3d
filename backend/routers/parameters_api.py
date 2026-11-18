"""
Enrutador REST API para la gestión de Tarifas Generales y Catálogos en matriz3dlab.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.parameters import (
    GeneralRatesResponse,
    GeneralRatesUpdate,
    MaterialResponse,
    MaterialCreate,
    MaterialUpdate,
    ServiceTypeResponse,
    PostProcessResponse,
    UrgencyOptionResponse,
    DeliveryMethodResponse,
    QuantityDiscountResponse
)
from backend.services.parameter_service import ParameterService

parameters_api = APIRouter(prefix="/api/parameters", tags=["Parámetros y Catálogos"])


@parameters_api.get("", response_model=GeneralRatesResponse, summary="Obtener tarifas generales del taller")
def get_general_rates(db: Session = Depends(get_db)) -> GeneralRatesResponse:
    return ParameterService.get_or_create_general_rates(db)


@parameters_api.put("", response_model=GeneralRatesResponse, summary="Actualizar tarifas generales del taller")
def update_general_rates(payload: GeneralRatesUpdate, db: Session = Depends(get_db)) -> GeneralRatesResponse:
    return ParameterService.update_general_rates(db, payload)


@parameters_api.get("/materials", response_model=List[MaterialResponse], summary="Listar catálogo de materiales")
def list_materials(db: Session = Depends(get_db)) -> List[MaterialResponse]:
    return ParameterService.list_materials(db, active_only=True)


@parameters_api.post("/materials", response_model=MaterialResponse, status_code=status.HTTP_201_CREATED, summary="Crear nuevo material en catálogo")
def create_material(payload: MaterialCreate, db: Session = Depends(get_db)) -> MaterialResponse:
    return ParameterService.save_material(db, None, payload.name, payload.cost_per_kg, payload.difficulty_factor, payload.is_active)


@parameters_api.put("/materials/{material_id}", response_model=MaterialResponse, summary="Actualizar material en catálogo")
def update_material(material_id: int, payload: MaterialCreate, db: Session = Depends(get_db)) -> MaterialResponse:
    return ParameterService.save_material(db, material_id, payload.name, payload.cost_per_kg, payload.difficulty_factor, payload.is_active)


@parameters_api.delete("/materials/{material_id}", summary="Eliminar material del catálogo")
def delete_material(material_id: int, db: Session = Depends(get_db)):
    deleted = ParameterService.delete_material(db, material_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Material no encontrado")
    return {"success": True, "message": f"Material #{material_id} eliminado exitosamente."}


@parameters_api.get("/services", response_model=List[ServiceTypeResponse], summary="Listar tipos de servicio")
def list_service_types(db: Session = Depends(get_db)) -> List[ServiceTypeResponse]:
    return ParameterService.list_service_types(db)


@parameters_api.get("/post-processes", response_model=List[PostProcessResponse], summary="Listar opciones de post-proceso")
def list_post_processes(db: Session = Depends(get_db)) -> List[PostProcessResponse]:
    return ParameterService.list_post_processes(db)


@parameters_api.get("/urgencies", response_model=List[UrgencyOptionResponse], summary="Listar opciones de urgencia y plazos")
def list_urgencies(db: Session = Depends(get_db)) -> List[UrgencyOptionResponse]:
    return ParameterService.list_urgency_options(db)


@parameters_api.get("/deliveries", response_model=List[DeliveryMethodResponse], summary="Listar métodos de entrega")
def list_deliveries(db: Session = Depends(get_db)) -> List[DeliveryMethodResponse]:
    return ParameterService.list_delivery_methods(db)


@parameters_api.get("/discounts", response_model=List[QuantityDiscountResponse], summary="Listar escala de descuentos")
def list_discounts(db: Session = Depends(get_db)) -> List[QuantityDiscountResponse]:
    return ParameterService.list_quantity_discounts(db)

