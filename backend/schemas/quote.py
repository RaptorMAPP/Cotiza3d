"""
Esquemas Pydantic para el Motor de Cotización Multi-Pieza (Parent-Child) y Registro Histórico.
Modela entradas técnicas de ítems, cálculo analítico en CLP y contratos REST para matriz3dlab.
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict, computed_field, field_validator


def _coerce_float(v) -> float:
    """Coerce de forma segura enteros, flotantes y cadenas numéricas con coma o punto a float."""
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        v = v.strip().replace(",", ".")
        try:
            return float(v)
        except ValueError:
            return 0.0
    try:
        return float(v)
    except (ValueError, TypeError):
        return 0.0


def _coerce_int_qty(v) -> int:
    """Coerce de forma segura valores de cantidad a enteros positivos mínimos 1."""
    if v is None or v == "":
        return 1
    if isinstance(v, (int, float)):
        return max(1, int(v))
    if isinstance(v, str):
        v = v.strip().replace(",", ".")
        try:
            return max(1, int(float(v)))
        except ValueError:
            return 1
    try:
        return max(1, int(v))
    except (ValueError, TypeError):
        return 1


# ==================== ÍTEM / PIEZA INDIVIDUAL ====================

class ItemCalculationInput(BaseModel):
    """Parámetros de entrada para una pieza técnica individual."""
    nombre_pieza: str = Field(default="Pieza 1", min_length=1, max_length=200, description="Nombre o descripción de la pieza")
    material: str = Field(default="PLA+", description="Nombre del material en catálogo")
    gramos_por_pieza: float = Field(default=50.0, ge=0.0, description="Peso estimado en gramos por unidad")
    horas_impresion_por_pieza: float = Field(default=2.5, ge=0.0, description="Tiempo de impresión en horas por unidad")
    cantidad: int = Field(default=1, ge=1, description="Cantidad de unidades a fabricar")
    post_proceso: str = Field(default="Ninguno", description="Opción de acabado o post-procesado")

    @field_validator("gramos_por_pieza", "horas_impresion_por_pieza", mode="before")
    @classmethod
    def validate_item_floats(cls, v):
        return _coerce_float(v)

    @field_validator("cantidad", mode="before")
    @classmethod
    def validate_item_cantidad(cls, v):
        return _coerce_int_qty(v)


class ItemCalculationBreakdown(BaseModel):
    """Desglose pormenorizado de una pieza individual en CLP."""
    nombre_pieza: str
    material: str
    material_cost_per_kg: float
    material_difficulty_factor: float
    gramos_por_pieza: float
    horas_impresion_por_pieza: float
    cantidad: int
    post_proceso: str
    tarifa_post_proceso: float

    # Costos calculados unitarios
    costo_material_unitario: int
    costo_maquina_unitario: int
    costo_produccion_unitario: int
    precio_impresion_unitario_base: int

    # Descuento por escala de volumen de la pieza
    descuento_porcentaje: float
    descuento_monto: int
    precio_impresion_neto_total: int

    # Post-proceso y subtotal
    costo_post_proceso_total: int
    subtotal_pieza_neto: int

    # Totales acumulados de la pieza
    peso_subtotal_gramos: float
    tiempo_subtotal_horas: float

    model_config = ConfigDict(from_attributes=True)


# ==================== HARDWARE E INSUMOS ADICIONALES ====================

class HardwareCalculationInput(BaseModel):
    """Parámetros de entrada para un componente o insumo adicional de ferretería / ensamble."""
    nombre_insumo: str = Field(..., min_length=1, max_length=200, description="Descripción del insumo o hardware")
    cantidad: int = Field(default=1, ge=1, description="Cantidad de unidades")
    costo_unitario_clp: float = Field(default=0.0, ge=0.0, description="Costo unitario en CLP")
    aplicar_margen: bool = Field(default=True, description="Si es True, aplica margen de taller; si es False, pasa a costo directo")

    @field_validator("costo_unitario_clp", mode="before")
    @classmethod
    def validate_hw_costo(cls, v):
        return _coerce_float(v)

    @field_validator("cantidad", mode="before")
    @classmethod
    def validate_hw_cantidad(cls, v):
        return _coerce_int_qty(v)


class HardwareCalculationBreakdown(BaseModel):
    """Desglose pormenorizado de un insumo de hardware en CLP."""
    nombre_insumo: str
    cantidad: int
    costo_unitario_clp: int
    aplicar_margen: bool
    precio_unitario_venta_clp: int
    subtotal_neto_clp: int

    model_config = ConfigDict(from_attributes=True)


# ==================== ORDEN / COTIZACIÓN PADRE ====================

class OrderCalculationInput(BaseModel):
    """Parámetros de entrada para el cálculo global de una cotización con múltiples piezas y hardware."""
    cliente_nombre: Optional[str] = Field(default="", max_length=150)
    cliente_contacto: Optional[str] = Field(default="", max_length=100)
    cliente_email: Optional[str] = Field(default="", max_length=150)
    cliente_ciudad: Optional[str] = Field(default="Buin", max_length=100)

    servicio_tipo: str = Field(default="Solo impresión 3D", description="Tipo de servicio")
    horas_diseno_cad: float = Field(default=0.0, ge=0.0, description="Horas globales de modelado o ingeniería CAD")
    urgencia: str = Field(default="Normal", description="Opción de urgencia y plazo")
    metodo_entrega: str = Field(default="Retiro en taller (Buin)", description="Método de entrega o despacho")
    ajuste_manual: float = Field(default=0.0, description="Ajuste manual (+/- CLP)")
    aplica_iva: str = Field(default="Sin IVA", description="'Con IVA' o 'Sin IVA'")

    items: List[ItemCalculationInput] = Field(default_factory=list, description="Listado de piezas 3D a cotizar")
    hardware_items: List[HardwareCalculationInput] = Field(default_factory=list, description="Listado de hardware e insumos adicionales")

    @field_validator("horas_diseno_cad", "ajuste_manual", mode="before")
    @classmethod
    def validate_order_floats(cls, v):
        return _coerce_float(v)


class OrderCalculationBreakdown(BaseModel):
    """Desglose financiero consolidado del pedido completo en CLP."""
    items: List[ItemCalculationBreakdown] = Field(default_factory=list)
    hardware_items: List[HardwareCalculationBreakdown] = Field(default_factory=list)

    # Métricas agregadas de producción 3D
    total_piezas_unidades: int
    peso_total_gramos: float
    tiempo_total_horas: float

    # Desglose financiero
    subtotal_piezas_neto: int
    subtotal_cad_neto: int
    subtotal_hardware_neto: int = 0
    subtotal_operacional: int

    urgencia_surcharge_percent: float
    recargo_urgencia_clp: int
    embalaje_clp: int
    ajuste_manual: int

    total_neto: int
    tasa_iva_percent: float
    iva_clp: int
    total_final: int
    aplica_iva: str
    plazo_entrega_estimado: str

    @computed_field
    @property
    def net_total(self) -> int:
        return self.total_neto

    @computed_field
    @property
    def final_total(self) -> int:
        return self.total_final

    model_config = ConfigDict(from_attributes=True)


# ==================== CONTRATOS REST Y PERSISTENCIA ====================

class CotizacionItemCreate(ItemCalculationInput):
    """Esquema de creación de un ítem dentro de la orden."""
    pass


class CotizacionHardwareCreate(HardwareCalculationInput):
    """Esquema de creación de un componente o hardware adicional dentro de la orden."""
    pass


class CotizacionCreate(BaseModel):
    """Datos para emitir y almacenar una cotización formal multi-pieza."""
    cliente_nombre: str = Field(..., min_length=2, max_length=150, description="Nombre del cliente")
    cliente_contacto: Optional[str] = Field(default=None, max_length=100, description="Instagram o WhatsApp")
    cliente_email: Optional[str] = Field(default=None, max_length=150, description="Correo electrónico")
    cliente_ciudad: Optional[str] = Field(default="Buin", max_length=100, description="Ciudad o Comuna")

    servicio_tipo: str = Field(default="Solo impresión 3D")
    horas_diseno_cad: float = Field(default=0.0, ge=0.0)
    urgencia: str = Field(default="Normal")
    metodo_entrega: str = Field(default="Retiro en taller (Buin)")
    ajuste_manual: float = Field(default=0.0)
    aplica_iva: str = Field(default="Sin IVA")
    estado: str = Field(default="Emitida", description="Borrador, Emitida, Aprobada, Rechazada, Entregada")
    notas: Optional[str] = None

    items: List[CotizacionItemCreate] = Field(..., min_length=1, description="Debe contener al menos una pieza 3D")
    hardware_items: List[CotizacionHardwareCreate] = Field(default_factory=list, description="Listado de componentes o hardware adicional")

    @field_validator("horas_diseno_cad", "ajuste_manual", mode="before")
    @classmethod
    def validate_create_floats(cls, v):
        return _coerce_float(v)


class CotizacionStatusUpdate(BaseModel):
    """Esquema para actualizar el estado del pedido."""
    estado: str = Field(..., description="Nuevo estado: Borrador, Emitida, Aprobada, Rechazada, Entregada")


# Re-exportar esquemas de gastos y rentabilidad desde módulo modular
from backend.schemas.expense import (
    GastoCotizacionCreate,
    GastoCotizacionResponse,
    RentabilidadResponse
)



class CotizacionItemResponse(ItemCalculationBreakdown):
    """Respuesta para una pieza persistida en base de datos."""
    id: int
    cotizacion_id: int


class CotizacionHardwareResponse(HardwareCalculationBreakdown):
    """Respuesta para un ítem de hardware persistido en base de datos."""
    id: int
    cotizacion_id: int


class CotizacionResponse(BaseModel):
    """Representación completa de la cotización persistida devuelta por la API."""
    id: int
    correlativo: str
    estado: str
    cliente_nombre: str
    cliente_contacto: Optional[str]
    cliente_email: Optional[str]
    cliente_ciudad: Optional[str]

    servicio_tipo: str
    includes_printing: bool
    includes_design: bool
    horas_diseno_cad: float
    urgencia: str
    recargo_urgencia_percent: float
    plazo_entrega_estimado: str
    metodo_entrega: str
    embalaje_clp: float
    ajuste_manual: float
    aplica_iva: str
    notas: Optional[str]

    total_piezas_unidades: int
    peso_total_gramos: float
    tiempo_total_horas: float

    subtotal_piezas_neto: float
    subtotal_cad_neto: float
    subtotal_hardware_neto: float = 0.0
    subtotal_operacional: float
    recargo_urgencia_clp: float
    total_neto: float
    iva_clp: float
    total_final: float

    dias_validez: int
    created_at: datetime
    updated_at: datetime

    items: List[CotizacionItemResponse] = Field(default_factory=list)
    hardware_items: List[CotizacionHardwareResponse] = Field(default_factory=list)
    gastos: List[GastoCotizacionResponse] = Field(default_factory=list)

    @computed_field
    @property
    def correlative(self) -> str:
        return self.correlativo

    @computed_field
    @property
    def status(self) -> str:
        return self.estado

    @computed_field
    @property
    def client_name(self) -> str:
        return self.cliente_nombre

    @computed_field
    @property
    def final_total(self) -> float:
        return self.total_final

    model_config = ConfigDict(from_attributes=True)


class CotizacionSummaryItem(BaseModel):
    """Resumen ligero para la tabla del Historial / Registro."""
    id: int
    correlativo: str
    created_at: datetime
    cliente_nombre: str
    cliente_contacto: Optional[str]
    servicio_tipo: str
    total_piezas_unidades: int
    peso_total_gramos: float
    tiempo_total_horas: float
    total_final: int
    estado: str
    piezas_resumen: str

    @computed_field
    @property
    def correlative(self) -> str:
        return self.correlativo

    @computed_field
    @property
    def status(self) -> str:
        return self.estado

    @computed_field
    @property
    def client_name(self) -> str:
        return self.cliente_nombre

    @computed_field
    @property
    def final_total(self) -> int:
        return self.total_final

    model_config = ConfigDict(from_attributes=True)


# --- Alias de compatibilidad hacia atrás ---
QuoteCalculationInput = OrderCalculationInput
QuoteCalculationBreakdown = OrderCalculationBreakdown
QuoteCreate = CotizacionCreate
QuoteStatusUpdate = CotizacionStatusUpdate
QuoteResponse = CotizacionResponse
QuoteSummaryItem = CotizacionSummaryItem
