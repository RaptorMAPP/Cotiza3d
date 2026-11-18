"""
Esquemas Pydantic para la gestión de Tarifas Generales y Catálogos en matriz3dlab.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


# ==================== Tarifas Generales ====================

class GeneralRatesBase(BaseModel):
    tarifa_hora_maquina: float = Field(default=1000.0, ge=0.0, description="Tarifa hora máquina en CLP/h")
    tarifa_hora_cad: float = Field(default=6000.0, ge=0.0, description="Tarifa hora diseño CAD en CLP/h")
    margen_produccion: float = Field(default=30.0, ge=0.0, le=500.0, description="Margen sobre costo de producción (%)")
    merma_material: float = Field(default=10.0, ge=0.0, le=100.0, description="Merma de material (%)")
    costo_fijo_pedido: float = Field(default=0.0, ge=0.0, description="Costo fijo por pedido en CLP")
    margen_minimo_aceptable: float = Field(default=15.0, ge=0.0, le=100.0, description="Margen mínimo aceptable (%)")
    tasa_iva: float = Field(default=19.0, ge=0.0, le=100.0, description="Tasa de IVA (%)")
    dias_validez_cotizacion: int = Field(default=7, ge=1, le=90, description="Días de validez de la oferta")
    folio_actual: int = Field(default=1001, ge=1, description="Folio correlativo actual")

    nombre_taller: str = Field(default="matriz3dlab", max_length=150)
    ubicacion_taller: str = Field(default="Buin, Región Metropolitana, Chile", max_length=200)
    rut_empresa: Optional[str] = Field(default="76.987.654-3", max_length=30)
    correo_contacto: Optional[str] = Field(default="contacto@matriz3dlab.cl", max_length=150)
    telefono_whatsapp: Optional[str] = Field(default="+56 9 9876 5432", max_length=50)

    # Datos Bancarios de Transferencia
    banco: str = Field(default="Banco de Chile", max_length=100)
    tipo_cuenta: str = Field(default="Cuenta Corriente", max_length=100)
    numero_cuenta: str = Field(default="123-45678-00", max_length=100)
    titular_cuenta: str = Field(default="matriz3dlab SpA", max_length=150)
    rut_titular: str = Field(default="76.987.654-3", max_length=30)
    correo_pagos: str = Field(default="pagos@matriz3dlab.cl", max_length=150)
    datos_transferencia: Optional[str] = Field(default=None)


class GeneralRatesUpdate(GeneralRatesBase):
    pass


class GeneralRatesResponse(GeneralRatesBase):
    id: int
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ==================== Materiales ====================

class MaterialBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    cost_per_kg: float = Field(..., ge=0.0, description="Precio en CLP por kilo")
    difficulty_factor: float = Field(default=1.00, ge=0.5, le=5.0, description="Factor dificultad (ej. 1.0, 1.2, 1.3)")
    is_active: bool = Field(default=True)


class MaterialCreate(MaterialBase):
    pass


class MaterialUpdate(BaseModel):
    name: Optional[str] = None
    cost_per_kg: Optional[float] = None
    difficulty_factor: Optional[float] = None
    is_active: Optional[bool] = None


class MaterialResponse(MaterialBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ==================== Tipos de Servicio ====================

class ServiceTypeResponse(BaseModel):
    id: int
    name: str
    includes_printing: bool
    includes_design: bool
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


# ==================== Post-Proceso ====================

class PostProcessBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    cost_per_piece: float = Field(..., ge=0.0, description="Costo en CLP por pieza")
    is_active: bool = Field(default=True)


class PostProcessCreate(PostProcessBase):
    pass


class PostProcessResponse(PostProcessBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


# ==================== Urgencia ====================

class UrgencyOptionBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    surcharge_percent: float = Field(..., ge=0.0, le=200.0, description="Recargo en %")
    estimated_turnaround: str = Field(..., max_length=150, description="Plazo de entrega")
    is_active: bool = Field(default=True)


class UrgencyOptionResponse(UrgencyOptionBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


# ==================== Métodos de Entrega ====================

class DeliveryMethodBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    packaging_cost: float = Field(default=0.0, ge=0.0, description="Costo de embalaje en CLP")
    is_active: bool = Field(default=True)


class DeliveryMethodCreate(DeliveryMethodBase):
    pass


class DeliveryMethodResponse(DeliveryMethodBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


# ==================== Escala de Descuentos ====================

class QuantityDiscountResponse(BaseModel):
    id: int
    min_units: int
    max_units: Optional[int] = None
    discount_percent: float
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

